"""Serialise each edition's queue on its work before locking any copy."""
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.dispatch import Signal
from django.utils import timezone

from accounts.access import student
from accounts.models import User
from audit.models import record
from catalog.availability import copies_with_availability
from catalog.models import Copy, Work
from .models import LendingRule, Notice, PhysicalLoan, Reservation


def enabled():
    return settings.PHYSICAL_LOANS_ENABLED is True and settings.PHYSICAL_RESERVATIONS_ENABLED is True


# Optional trusted receivers must be registered explicitly by the installation.
notice_created = Signal()


def notify(reader_id, key, text):
    # An inbox row becomes visible only on commit. No external transport.
    if settings.CIRCULATION_NOTICES_ENABLED is True:
        notice, created = Notice.objects.get_or_create(recipient_id=reader_id, event_key=key, defaults={
            "text": text, "mail_state": "pending" if settings.CIRCULATION_EMAIL_ENABLED else "off",
        })
        if created:
            transaction.on_commit(
                lambda: notice_created.send_robust(sender=Notice, notice_id=notice.pk)
            )


def eligible_copies(reader, copies, kind):
    """Only a single applicable rule may authorise each copy, as at the desk."""
    candidates = {c.pk: c for c in copies if c.state == Copy.State.LOCAL}
    rules = LendingRule.objects.filter(
        enabled=True, kind=kind, readers__user=reader, copies__in=candidates,
    ).annotate(candidate_id=F("copies"))
    by_copy = {}
    for rule in rules:
        pk = rule.candidate_id
        if rule.location_id == candidates[pk].location_id:
            by_copy[pk] = rule if pk not in by_copy else None
    return {pk: rule for pk, rule in by_copy.items() if rule and rule.pickup_hours and rule.reference.strip()}


def options(reader, copies, kind):
    if not enabled() or not student(reader):
        return []
    choices = {}
    allowed = eligible_copies(reader, copies, kind)
    for copy in copies:
        key = (copy.edition_id, copy.location_id)
        if key not in choices and copy.pk in allowed:
            choices[key] = copy
    return list(choices.values())


def lock_work(edition_id):
    return Work.objects.select_for_update(of=("self",)).get(editions__pk=edition_id)


def close(ticket, state, actor, now, loan=None):
    ticket.state, ticket.closed, ticket.loan = state, now, loan
    ticket.save(update_fields=["state", "closed", "loan"])
    record(actor, "collection", f"Reserva física · {ticket.get_state_display()}", ticket.pk)
    if state in (Reservation.State.CANCELLED, Reservation.State.EXPIRED):
        notify(ticket.reader_id, f"reservation:{ticket.pk}:{state}",
               f"{ticket.get_state_display()} · {ticket.edition.work.title}.")


@transaction.atomic
def reconcile(edition_id):
    active = Reservation.objects.filter(edition_id=edition_id, closed__isnull=True)
    if not active.exists():
        return
    work = lock_work(edition_id)
    copies = list(Copy.objects.select_for_update().filter(edition_id=edition_id).order_by("pk"))
    tickets = list(active.select_for_update(of=("self",)).select_related("reader", "rule", "location"))
    now = timezone.now()
    waiting = []
    for ticket in tickets:
        if ticket.expires and ticket.expires <= now:
            close(ticket, Reservation.State.EXPIRED, None, now)
            continue
        if not enabled():
            continue
        allowed = eligible_copies(ticket.reader, copies, work.kind)
        compatible = {pk for pk, rule in allowed.items()
                      if rule == ticket.rule and rule.location_id == ticket.location_id}
        if (work.state != Work.State.PUBLISHED or not student(ticket.reader) or not compatible
                or (ticket.copy_id and ticket.copy_id not in compatible)):
            close(ticket, Reservation.State.CANCELLED, None, now)
        elif ticket.state == Reservation.State.WAITING:
            waiting.append((ticket, compatible))
    if not waiting:
        return
    free = set(copies_with_availability().filter(edition_id=edition_id, free_now=True).values_list("pk", flat=True))
    for ticket, compatible in waiting:
        if not free:
            break
        for copy in copies:
            if copy.pk not in free or copy.pk not in compatible:
                continue
            ticket.state = Reservation.State.READY
            ticket.copy = copy
            ticket.ready_at = now
            ticket.expires = now + timedelta(hours=ticket.rule.pickup_hours)
            ticket.save(update_fields=["state", "copy", "ready_at", "expires"])
            free.remove(copy.pk)
            record(None, "collection", "Reserva física disponível", ticket.pk)
            deadline = timezone.localtime(ticket.expires)
            notify(ticket.reader_id, f"reservation:{ticket.pk}:ready",
                   f"{work.title} · Levante em {ticket.location.name} até {deadline:%d/%m/%Y às %H:%M}.")
            break


@transaction.atomic
def reserve(reader, edition_id, location_id):
    if not enabled() or not student(reader):
        raise PermissionDenied
    work = lock_work(edition_id)
    if work.state != Work.State.PUBLISHED:
        raise PermissionDenied
    copies = list(Copy.objects.select_for_update().filter(
        edition_id=edition_id, location_id=location_id, state=Copy.State.LOCAL,
    ).order_by("pk"))
    reader = User.objects.select_for_update().get(pk=reader.pk)
    if not student(reader):
        raise PermissionDenied
    reconcile(edition_id)
    if Reservation.objects.filter(reader=reader, edition_id=edition_id, closed__isnull=True).exists():
        raise ValidationError("Já tem uma reserva activa para esta edição.")
    if PhysicalLoan.objects.filter(reader=reader, copy__edition_id=edition_id, returned_at__isnull=True).exists():
        raise ValidationError("Já tem esta edição emprestada.")
    allowed = eligible_copies(reader, copies, work.kind)
    if not allowed:
        raise ValidationError("Não existe uma regra de reserva aplicável a esta edição e local.")
    free = copies_with_availability().filter(pk__in=allowed, free_now=True).order_by("pk").first()
    rule = allowed[free.pk if free else min(allowed)]
    ticket = Reservation.objects.create(reader=reader, edition_id=edition_id, location_id=location_id, rule=rule)
    record(reader, "collection", "Registou reserva física", ticket.pk)
    reconcile(edition_id)
    ticket.refresh_from_db()
    return ticket


@transaction.atomic
def cancel(reader, pk):
    own = Reservation.objects.filter(reader=reader, pk=pk)
    edition_id = own.values_list("edition_id", flat=True).first()
    if not edition_id:
        raise PermissionDenied
    lock_work(edition_id)
    ticket = own.select_for_update().get()
    if ticket.closed:
        return False
    now = timezone.now()
    state = Reservation.State.EXPIRED if ticket.expires and ticket.expires <= now else Reservation.State.CANCELLED
    close(ticket, state, reader, now)
    reconcile(edition_id)
    return True


def process():
    for edition_id in Reservation.objects.filter(closed__isnull=True).order_by().values_list("edition_id", flat=True).distinct():
        reconcile(edition_id)
    if settings.CIRCULATION_NOTICES_ENABLED is not True:
        return
    for pk in PhysicalLoan.objects.filter(returned_at__isnull=True).values_list("pk", flat=True).iterator():
        with transaction.atomic():
            loan = PhysicalLoan.objects.select_for_update(of=("self",)).select_related("rule").filter(
                pk=pk, returned_at__isnull=True,
            ).first()
            if not loan:
                continue
            days_left = (loan.due - timezone.localdate()).days
            if days_left < 0:
                event, label = "late", "Em atraso"
            elif days_left == 0:
                event, label = "due", "Devolução hoje"
            elif loan.rule.reminder_days and days_left <= loan.rule.reminder_days:
                event, label = "soon", "Devolução próxima"
            else:
                continue
            notify(loan.reader_id, f"loan:{pk}:{loan.due.isoformat()}:{event}",
                   f"{label} · {loan.title} · Prazo de {loan.due:%d/%m/%Y}.")
