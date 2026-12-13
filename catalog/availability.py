from django.db.models import Exists, OuterRef, Q

from audit.models import record
from circulation.models import PhysicalLoan, Reservation
from documents.models import Version

from .models import Copy, LocalConsultation, Work


def copies_with_availability():
    """Occupancy is temporary and never changes the cataloguing state."""
    ongoing = LocalConsultation.objects.filter(copy_id=OuterRef("pk"), closed__isnull=True)
    loans = PhysicalLoan.objects.filter(copy_id=OuterRef("pk"), returned_at__isnull=True)
    holds = Reservation.objects.filter(copy_id=OuterRef("pk"), state=Reservation.State.READY)
    return Copy.objects.annotate(in_consultation=Exists(ongoing), on_loan=Exists(loans), reserved=Exists(holds)).annotate(
        free_now=Q(state=Copy.State.LOCAL, in_consultation=False, on_loan=False, reserved=False),
    )


def has_consultable_format(work):
    return (
        Copy.objects.filter(edition__work=work, state=Copy.State.LOCAL).exists()
        or Version.objects.filter(document__edition__work=work, state=Version.State.PUBLISHED).exists()
    )


def unpublish_if_unavailable(work, user):
    # Callers hold the work's row lock while changing its availability.
    if work.state == Work.State.PUBLISHED and not has_consultable_format(work):
        work.state = Work.State.DRAFT
        work.save(update_fields=["state", "modified"])
        record(user, "collection", "Retirou obra sem formato consultável", work.pk, state=work.state)
        return True
    return False
