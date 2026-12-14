from datetime import timedelta
from django import forms
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from accounts.access import EDITOR, permission, require, student
from audit.models import record
from catalog.models import Work
from .models import DigitalLoan, LoanPolicy, Version


EXCLUSIVE_KINDS = {Work.Kind.BOOK, Work.Kind.EBOOK, Work.Kind.MANUAL}


def active_loans(policy):
    return policy.loans.filter(expires__gt=timezone.now(), returned__isnull=True)


def work_has_active_loan(work):
    return DigitalLoan.objects.filter(
        policy__version__document__edition__work=work,
        policy__version__state=Version.State.PUBLISHED,
        expires__gt=timezone.now(), returned__isnull=True,
    ).exists()


def has_loan_slot(policy, work):
    if work.kind in EXCLUSIVE_KINDS:
        return not work_has_active_loan(work)
    return active_loans(policy).count() < policy.seats


def enforce_loan(user, version):
    policy = LoanPolicy.objects.filter(version=version).first()
    if policy:
        loan = active_loans(policy).filter(reader=user).first()
        if loan is None:
            raise PermissionDenied('É necessário um empréstimo digital activo.')
        return loan


class PolicyForm(forms.ModelForm):
    class Meta:
        model = LoanPolicy
        fields = ('seats', 'days', 'authorization')
        labels = {'seats': 'Lugares simultâneos', 'days': 'Prazo (dias)', 'authorization': 'Autorização para empréstimo digital'}


@permission(EDITOR)
def configure(request, pk):
    version = get_object_or_404(Version.objects.select_related("document__edition__work"), pk=pk,
                                state=Version.State.PUBLISHED, access_mode=Version.Mode.READ)
    existing = LoanPolicy.objects.filter(version=version).first()
    form = PolicyForm(request.POST or None, instance=existing)
    exclusive = version.document.edition.work.kind in EXCLUSIVE_KINDS
    if exclusive:
        del form.fields["seats"]
    if request.method == 'POST' and form.is_valid():
        limits = {**form.cleaned_data, "seats": 1} if exclusive else form.cleaned_data
        with transaction.atomic():
            get_object_or_404(Version.objects.select_for_update(), pk=pk, state=Version.State.PUBLISHED, access_mode=Version.Mode.READ)
            current = LoanPolicy.objects.select_for_update().filter(version=version).first()
            if not exclusive and current and active_loans(current).count() > limits["seats"]:
                form.add_error("seats", "Não pode reduzir o limite abaixo dos empréstimos activos.")
                return render(request, "management/loan_policy.html", {"form": form, "version": version})
            LoanPolicy.objects.update_or_create(version=version, defaults=limits)
            record(request.user, 'collection', 'Configurou empréstimo digital', version.pk)
        return redirect('loan_configure', pk=pk)
    return render(request, 'management/loan_policy.html', {'form': form, 'version': version, 'exclusive': exclusive})


@require(student)
@never_cache
def loan_page(request, pk):
    policy = get_object_or_404(LoanPolicy.objects.select_related('version__document__edition__work'), version_id=pk, version__state=Version.State.PUBLISHED, version__access_mode=Version.Mode.READ, version__document__edition__work__state='published')
    loans = active_loans(policy)
    return render(request, 'loan.html', {
        'policy': policy, 'active': loans.filter(reader=request.user).first(),
        'available': has_loan_slot(policy, policy.version.document.edition.work),
    })


@require(student)
@require_POST
def borrow(request, pk):
    policies = LoanPolicy.objects.filter(
        version_id=pk, version__state=Version.State.PUBLISHED, version__access_mode=Version.Mode.READ,
        version__document__edition__work__state=Work.State.PUBLISHED,
    )
    with transaction.atomic():
        work = get_object_or_404(
            Work.objects.select_for_update(),
            pk__in=policies.values("version__document__edition__work_id"),
        )
        policy = get_object_or_404(policies.select_for_update(of=("self",)))
        active = active_loans(policy)
        if not active.filter(reader=request.user).exists():
            if not has_loan_slot(policy, work):
                messages.error(request, 'Empréstimo indisponível. Tente novamente após uma devolução ou o fim de um prazo.')
            else:
                loan = DigitalLoan.objects.create(policy=policy, reader=request.user, expires=timezone.now()+timedelta(days=policy.days))
                from circulation.queue import notify
                notify(loan.reader_id, f"digital:{loan.pk}:opened",
                       f"Empréstimo digital registado até {timezone.localdate(loan.expires):%d/%m/%Y}.")
                record(request.user, 'collection', 'Iniciou empréstimo digital', loan.pk)
    return redirect('loan_page', pk=pk)


@require(student)
@require_POST
def give_back(request, pk):
    with transaction.atomic():
        policy = get_object_or_404(LoanPolicy.objects.select_for_update(), version_id=pk)
        if active_loans(policy).filter(reader=request.user).update(returned=timezone.now()):
            record(request.user, "collection", "Devolveu empréstimo digital", policy.pk)
    return redirect('work', pk=policy.version.document.edition.work_id)
