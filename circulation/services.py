from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.access import EDITOR, has, student
from accounts.models import User
from audit.models import record
from catalog.availability import copies_with_availability
from catalog.models import Copy, Work
from . import queue
from .models import LendingRule, PhysicalLoan, Renewal, Reservation


def is_operator(user):
    return has(user, EDITOR) and has(user, "circulation.manage_physical_loans")


def operational():
    return settings.PHYSICAL_LOANS_ENABLED is True


def require_desk(actor, *, returning=False):
    if not is_operator(actor) or (not returning and not operational()):
        raise PermissionDenied


def desk_loans(actor):
    if not is_operator(actor):
        raise PermissionDenied
    return PhysicalLoan.objects.filter(rule__operators__user=actor)


def locked_copy(**lookup):
    # Same order as catalogue edits: work, then copy. Read occupancy after waiting.
    work = Work.objects.select_for_update(of=("self",)).filter(editions__copies__in=Copy.objects.filter(**lookup)).first()
    if not work or work.state != Work.State.PUBLISHED:
        raise ValidationError("Não foi encontrado um exemplar de uma obra publicada.")
    copy = Copy.objects.select_for_update().filter(edition__work=work, **lookup).first()
    if not copy or copy.state != Copy.State.LOCAL:
        raise ValidationError("Exemplar indisponível.")
    return work, copy


def eligible_reader(actor, **lookup):
    user = User.objects.select_for_update().filter(**lookup).first()
    if not user or not student(user) or user.pk == actor.pk:
        raise ValidationError("Confirme a credencial do leitor e a identidade do operador.")
    return user


def applicable_rule(actor, reader, work, copy):
    rules = LendingRule.objects.select_for_update(of=("self",)).filter(
        enabled=True, readers__user=reader, copies=copy, kind=work.kind, location_id=copy.location_id,
    ).order_by("pk")
    matches = list(rules[:2])
    if len(matches) != 1 or not matches[0].reference.strip():
        raise ValidationError("É necessária uma única regra aprovada para este leitor e exemplar.")
    rule = matches[0]
    if not actor.groups.filter(pk=rule.operators_id).exists():
        raise PermissionDenied
    return rule


@transaction.atomic
def issue(actor, inventory, number):
    require_desk(actor)
    work, copy = locked_copy(inventory=inventory)
    queue.reconcile(copy.edition_id)
    availability = copies_with_availability().get(pk=copy.pk)
    if availability.in_consultation or availability.on_loan:
        raise ValidationError("O exemplar já está em consulta ou emprestado.")
    reader = eligible_reader(actor, institutional_number=number)
    rule = applicable_rule(actor, reader, work, copy)
    ticket = Reservation.objects.filter(
        edition_id=copy.edition_id, reader=reader, closed__isnull=True,
    ).first()
    if availability.reserved or ticket:
        if (not queue.enabled() or not ticket or ticket.copy_id != copy.pk or ticket.rule_id != rule.pk
                or ticket.state != Reservation.State.READY or ticket.expires <= timezone.now()):
            raise ValidationError("Verifique a reserva e o exemplar atribuído antes da entrega.")
    if PhysicalLoan.objects.filter(reader=reader, returned_at__isnull=True).count() >= rule.max_open:
        raise ValidationError("O leitor atingiu o limite de empréstimos em curso.")
    due = timezone.localdate() + timedelta(days=rule.days)
    loan = PhysicalLoan.objects.create(
        reader=reader, copy=copy, issued_by=actor, rule=rule, inventory=copy.inventory, title=work.title,
        reference=rule.reference, days=rule.days, max_renewals=rule.max_renewals, initial_due=due, due=due,
    )
    from .queue import notify
    notify(loan.reader_id, f"loan:{loan.pk}:opened", f"Empréstimo registado. Devolva até {due:%d/%m/%Y}.")
    record(actor, "collection", "Registou empréstimo físico", loan.pk, due=due.isoformat())
    if ticket:
        queue.close(ticket, Reservation.State.COLLECTED, actor, loan.issued_at, loan=loan)
    return loan


def loan_copy_id(actor, pk):
    copy_id = desk_loans(actor).filter(pk=pk).values_list("copy_id", flat=True).first()
    if copy_id is None:
        raise PermissionDenied
    return copy_id


@transaction.atomic
def renew(actor, pk, expected_due):
    require_desk(actor)
    work, copy = locked_copy(pk=loan_copy_id(actor, pk))
    loan = PhysicalLoan.objects.select_for_update().get(pk=pk, copy=copy)
    if loan.returned_at or loan.due != expected_due:
        raise ValidationError("O empréstimo foi alterado. Actualize a lista antes de renovar.")
    if loan.overdue or loan.renewals.count() >= loan.max_renewals:
        raise ValidationError("Prazo ultrapassado ou limite de renovações atingido.")
    if Reservation.objects.filter(edition_id=copy.edition_id, state=Reservation.State.WAITING,
                                  location_id=copy.location_id, rule__copies=copy).exists():
        raise ValidationError("Não pode renovar enquanto houver leitores na fila deste exemplar.")
    reader = eligible_reader(actor, pk=loan.reader_id)
    rule = applicable_rule(actor, reader, work, copy)
    if (rule.pk, rule.reference, rule.days, rule.max_renewals) != (
        loan.rule_id, loan.reference, loan.days, loan.max_renewals,
    ):
        raise ValidationError("A regra original mudou. Encaminhe o pedido para revisão.")
    previous = loan.due
    loan.due += timedelta(days=loan.days)
    loan.save(update_fields=["due"])
    Renewal.objects.create(loan=loan, operator=actor, previous_due=previous, new_due=loan.due)
    record(actor, "collection", "Renovou empréstimo físico", loan.pk,
           previous_due=previous.isoformat(), due=loan.due.isoformat())
    return loan


@transaction.atomic
def receive(actor, pk):
    # A suspension must never prevent a legitimate return.
    require_desk(actor, returning=True)
    copy_id = loan_copy_id(actor, pk)
    edition_id = Copy.objects.values_list("edition_id", flat=True).get(pk=copy_id)
    queue.lock_work(edition_id)
    Copy.objects.select_for_update().get(pk=copy_id)
    loan = PhysicalLoan.objects.select_for_update().get(pk=pk, copy_id=copy_id)
    if loan.returned_at is not None:
        return False
    loan.returned_at = timezone.now()
    loan.returned_by = actor
    loan.save(update_fields=["returned_at", "returned_by"])
    record(actor, "collection", "Registou devolução física", loan.pk)
    queue.reconcile(edition_id)
    return True
