from datetime import timedelta
from django import forms
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.access import EDITOR, permission, require, student
from audit.models import record
from .models import DigitalLoan, LoanPolicy, Version


def active_loans(policy):
    return policy.loans.filter(expires__gt=timezone.now(), returned__isnull=True)


def enforce_loan(user, version):
    policy = LoanPolicy.objects.filter(version=version).first()
    if policy and not active_loans(policy).filter(reader=user).exists():
        raise PermissionDenied('É necessário um empréstimo digital activo.')


class PolicyForm(forms.ModelForm):
    class Meta:
        model = LoanPolicy
        fields = ('seats', 'days', 'authorization')
        labels = {'seats': 'Lugares simultâneos', 'days': 'Prazo (dias)', 'authorization': 'Autorização para empréstimo digital'}


@permission(EDITOR)
def configure(request, pk):
    version = get_object_or_404(Version, pk=pk, state=Version.State.PUBLISHED, access_mode=Version.Mode.READ)
    existing = LoanPolicy.objects.filter(version=version).first()
    form = PolicyForm(request.POST or None, instance=existing)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            get_object_or_404(Version.objects.select_for_update(), pk=pk, state=Version.State.PUBLISHED, access_mode=Version.Mode.READ)
            current = LoanPolicy.objects.select_for_update().filter(version=version).first()
            if current and active_loans(current).count() > form.cleaned_data["seats"]:
                form.add_error("seats", "Não pode reduzir o limite abaixo dos empréstimos activos.")
                return render(request, "management/loan_policy.html", {"form": form, "version": version})
            policy, _ = LoanPolicy.objects.update_or_create(version=version, defaults=form.cleaned_data)
            record(request.user, 'collection', 'Configurou empréstimo digital', version.pk)
        return redirect('loan_configure', pk=pk)
    return render(request, 'management/loan_policy.html', {'form': form, 'version': version})


@require(student)
def loan_page(request, pk):
    policy = get_object_or_404(LoanPolicy.objects.select_related('version__document__edition__work'), version_id=pk, version__state=Version.State.PUBLISHED, version__access_mode=Version.Mode.READ, version__document__edition__work__state='published')
    return render(request, 'loan.html', {'policy': policy, 'active': active_loans(policy).filter(reader=request.user).first(), 'available': max(0, policy.seats - active_loans(policy).count())})


@require(student)
@require_POST
def borrow(request, pk):
    with transaction.atomic():
        policy = get_object_or_404(LoanPolicy.objects.select_for_update(), version_id=pk, version__state=Version.State.PUBLISHED, version__access_mode=Version.Mode.READ, version__document__edition__work__state='published')
        active = active_loans(policy)
        if not active.filter(reader=request.user).exists():
            if active.count() >= policy.seats:
                messages.error(request, 'Não há lugares disponíveis.')
            else:
                loan = DigitalLoan.objects.create(policy=policy, reader=request.user, expires=timezone.now()+timedelta(days=policy.days))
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
