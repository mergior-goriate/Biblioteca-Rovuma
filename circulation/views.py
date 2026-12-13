from django import forms
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from accounts.access import require, student
from catalog.models import Edition, Work
from documents.models import DigitalLoan
from . import queue, services, operations
from .models import Notice, PhysicalLoan, Reservation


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
        "manager": operations.manager(request.user), "form": form, "enabled": services.operational(), "page": page, "state": state, "q": query,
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
    user = request.user
    loans = PhysicalLoan.objects.filter(reader=user)
    digital = DigitalLoan.objects.filter(reader=user)
    reservations = Reservation.objects.filter(reader=user)
    notices = Notice.objects.filter(recipient=user)
    tab = request.GET.get("secao", "fisicos")
    if tab == "reservas":
        rows = reservations.select_related("edition__work", "location", "copy").order_by("-created", "-pk")
    elif tab == "avisos":
        rows = notices
    elif tab == "digitais":
        rows = digital.select_related("policy__version__document__edition__work").order_by("-started", "-pk")
    else:
        tab = "fisicos"
        rows = loans.prefetch_related("renewals").order_by("-issued_at", "-pk")
    page = Paginator(rows, 20).get_page(request.GET.get("page"))
    if tab == "reservas":
        for ticket in page:
            if ticket.state == Reservation.State.WAITING:
                ahead = Q(created__lt=ticket.created) | Q(created=ticket.created, pk__lt=ticket.pk)
                ticket.position = 1 + Reservation.objects.filter(
                    ahead, edition_id=ticket.edition_id, location_id=ticket.location_id, rule_id=ticket.rule_id,
                    state=Reservation.State.WAITING,
                ).count()
    now = timezone.now()
    current = loans.filter(returned_at__isnull=True)
    return render(request, "circulation/history.html", {
        "page": page, "tab": tab, "now": now, "open_count": current.count(),
        "late_count": current.filter(due__lt=timezone.localdate()).count(),
        "digital_count": digital.filter(returned__isnull=True, expires__gt=now).count(),
        "reserved_count": reservations.filter(closed__isnull=True).count(),
        "unread": notices.filter(read_at__isnull=True).count(), "booking": queue.enabled(),
    })


@require(student)
@never_cache
@require_POST
def reserve(request, edition_id, location_id):
    get_object_or_404(Edition, pk=edition_id, work__state=Work.State.PUBLISHED)
    try:
        ticket = queue.reserve(request.user, edition_id, location_id)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        messages.success(request, f"Reserva registada · {ticket.get_state_display()}.")
    return redirect(reverse("physical_history", query={"secao": "reservas"}))


@require(student)
@never_cache
@require_POST
def cancel(request, pk):
    if queue.cancel(request.user, pk):
        messages.success(request, "O pedido de reserva foi encerrado.")
    return redirect(reverse("physical_history", query={"secao": "reservas"}))


@require(student)
@never_cache
@require_POST
def mark_read(request, pk):
    notice = get_object_or_404(Notice, pk=pk, recipient=request.user)
    Notice.objects.filter(pk=notice.pk, read_at__isnull=True).update(read_at=timezone.now())
    return redirect(reverse("physical_history", query={"secao": "avisos"}))


@require(services.is_operator, login_url="management_login")
@never_cache
@require_GET
def pending(request):
    rows = Reservation.objects.filter(
        rule__operators__user=request.user, closed__isnull=True,
    ).select_related("reader", "edition__work", "location", "copy")
    return render(request, "circulation/pending.html", {
        "page": Paginator(rows, 20).get_page(request.GET.get("page")), "enabled": queue.enabled(),
    })
