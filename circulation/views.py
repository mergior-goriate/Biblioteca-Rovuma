from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from accounts.access import require, student
from . import services
from .models import PhysicalLoan


class IssueForm(forms.Form):
    inventory = forms.CharField(label="Número de inventário", max_length=100)
    number = forms.CharField(label="Número institucional", max_length=64)


class RenewalForm(forms.Form):
    due = forms.DateField(input_formats=["%Y-%m-%d"])


def desk_page(request, form):
    loans = services.desk_loans(request.user).select_related("reader").prefetch_related("renewals")
    state = request.GET.get("estado", "abertos")
    if state == "devolvidos":
        loans = loans.filter(returned_at__isnull=False).order_by("-returned_at", "-pk")
    else:
        loans = loans.filter(returned_at__isnull=True).order_by("due", "pk")
        if state == "atrasados":
            loans = loans.filter(due__lt=timezone.localdate())
        else:
            state = "abertos"
    query = request.GET.get("q", "").strip()[:100]
    if query:
        loans = loans.filter(Q(inventory__icontains=query) | Q(title__icontains=query))
    page = Paginator(loans, 20).get_page(request.GET.get("page"))
    return render(request, "circulation/desk.html", {
        "form": form, "enabled": services.operational(), "page": page, "state": state, "q": query,
    })


@require(services.is_operator, login_url="management_login")
@never_cache
@require_GET
def desk(request):
    return desk_page(request, IssueForm())


@require(services.is_operator, login_url="management_login")
@never_cache
@require_POST
def issue(request):
    services.require_desk(request.user)
    form = IssueForm(request.POST)
    if form.is_valid():
        try:
            loan = services.issue(request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"Entrega registada. Devolução até {loan.due:%d/%m/%Y}.")
            return redirect("physical_desk")
    return desk_page(request, form)


@require(services.is_operator, login_url="management_login")
@never_cache
@require_POST
def renew(request, pk):
    services.require_desk(request.user)
    form = RenewalForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Data inválida. Actualize a lista de empréstimos.")
    else:
        try:
            loan = services.renew(request.user, pk, form.cleaned_data["due"])
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
        else:
            messages.success(request, f"Renovação registada. Novo prazo até {loan.due:%d/%m/%Y}.")
    return redirect("physical_desk")


@require(services.is_operator, login_url="management_login")
@never_cache
@require_POST
def receive(request, pk):
    if services.receive(request.user, pk):
        messages.success(request, "Devolução registada.")
    else:
        messages.info(request, "A devolução já tinha sido registada.")
    return redirect("physical_desk")


@require(student)
@never_cache
@require_GET
def history(request):
    loans = PhysicalLoan.objects.filter(reader=request.user).prefetch_related("renewals").order_by("-issued_at", "-pk")
    return render(request, "circulation/history.html", {"page": Paginator(loans, 20).get_page(request.GET.get("page"))})
