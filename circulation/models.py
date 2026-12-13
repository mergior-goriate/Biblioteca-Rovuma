from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


class LendingRule(models.Model):
    """No default rule. Eligibility must be explicit for each approved copy."""
    reference = models.CharField(max_length=160, unique=True)
    enabled = models.BooleanField(default=False)
    location = models.ForeignKey("catalog.Location", on_delete=models.PROTECT)
    kind = models.CharField(max_length=20)
    copies = models.ManyToManyField("catalog.Copy", blank=True)
    readers = models.ForeignKey("auth.Group", on_delete=models.PROTECT, related_name="reader_rules")
    operators = models.ForeignKey("auth.Group", on_delete=models.PROTECT, related_name="desk_rules")
    max_open = models.PositiveSmallIntegerField()
    days = models.PositiveSmallIntegerField()
    max_renewals = models.PositiveSmallIntegerField()
    pickup_hours = models.PositiveSmallIntegerField(null=True, blank=True)
    reminder_days = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(days__gt=0, max_open__gt=0), name="valid_physical_limits"),
        ]


class PhysicalLoan(models.Model):
    copy = models.ForeignKey("catalog.Copy", on_delete=models.PROTECT, related_name="physical_loans")
    reader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="physical_loans")
    rule = models.ForeignKey(LendingRule, on_delete=models.PROTECT)
    reference = models.CharField(max_length=160)
    inventory = models.CharField(max_length=100)
    title = models.CharField(max_length=300)
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    issued_at = models.DateTimeField(default=timezone.now)
    days = models.PositiveSmallIntegerField()
    max_renewals = models.PositiveSmallIntegerField()
    initial_due = models.DateField()
    due = models.DateField()
    returned_at = models.DateTimeField(null=True, blank=True)
    returned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                    on_delete=models.PROTECT, related_name="+")

    class Meta:
        permissions = (("manage_physical_loans", "Registar empréstimos e devoluções físicas"),)
        constraints = [
            models.UniqueConstraint(fields=["copy"], condition=Q(returned_at__isnull=True),
                                    name="one_open_physical_loan"),
            models.CheckConstraint(condition=Q(days__gt=0, due__gte=F("initial_due")), name="physical_due_order"),
            models.CheckConstraint(
                condition=(Q(returned_at__isnull=True, returned_by__isnull=True)
                           | Q(returned_at__gte=F("issued_at"), returned_at__isnull=False, returned_by__isnull=False)),
                name="consistent_physical_return",
            ),
        ]
        indexes = [
            models.Index(fields=["reader", "returned_at"], name="physical_reader_open"),
            models.Index(fields=["due"], condition=Q(returned_at__isnull=True), name="physical_open_due"),
        ]

    @property
    def overdue(self):
        return self.returned_at is None and self.due < timezone.localdate()


class Renewal(models.Model):
    loan = models.ForeignKey(PhysicalLoan, related_name="renewals", on_delete=models.PROTECT)
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    recorded_at = models.DateTimeField(auto_now_add=True)
    previous_due = models.DateField()
    new_due = models.DateField()

    class Meta:
        ordering = ("recorded_at", "pk")
        constraints = [
            models.CheckConstraint(condition=Q(new_due__gt=F("previous_due")), name="physical_renewal_extends"),
            models.UniqueConstraint(fields=["loan", "previous_due"], name="single_physical_renewal_per_due"),
        ]


class Reservation(models.Model):
    class State(models.TextChoices):
        WAITING = "waiting", "Em fila"
        READY = "ready", "Para levantamento"
        CANCELLED = "cancelled", "Cancelada"
        EXPIRED = "expired", "Expirada"
        COLLECTED = "collected", "Levantada"

    reader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    edition = models.ForeignKey("catalog.Edition", on_delete=models.PROTECT)
    location = models.ForeignKey("catalog.Location", on_delete=models.PROTECT)
    rule = models.ForeignKey(LendingRule, on_delete=models.PROTECT)
    copy = models.ForeignKey("catalog.Copy", on_delete=models.PROTECT, null=True, blank=True)
    loan = models.OneToOneField(PhysicalLoan, on_delete=models.PROTECT, null=True, blank=True)
    created = models.DateTimeField(default=timezone.now)
    ready_at = models.DateTimeField(null=True, blank=True)
    expires = models.DateTimeField(null=True, blank=True)
    closed = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.WAITING)

    class Meta:
        ordering = ("created", "pk")
        indexes = [models.Index(fields=["edition", "state", "created"], name="physical_queue")]
        constraints = [
            models.UniqueConstraint(fields=["reader", "edition"], condition=Q(closed__isnull=True),
                                    name="one_active_request_per_edition"),
            models.UniqueConstraint(fields=["copy"], condition=Q(state="ready"), name="one_pickup_per_copy"),
            models.CheckConstraint(
                condition=(Q(state="waiting", closed__isnull=True, copy__isnull=True, ready_at__isnull=True,
                             expires__isnull=True, loan__isnull=True)
                           | Q(state="ready", closed__isnull=True, copy__isnull=False, ready_at__isnull=False,
                               expires__isnull=False, expires__gt=F("ready_at"), loan__isnull=True)
                           | Q(state__in=["expired", "cancelled"], closed__isnull=False, loan__isnull=True)
                           | Q(state="collected", closed__isnull=False, loan__isnull=False, copy__isnull=False)),
                name="valid_physical_reservation",
            ),
        ]


class Notice(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="circulation_notices")
    event_key = models.CharField(max_length=120)
    mail_state = models.CharField(max_length=10, default="off")
    text = models.TextField()
    created = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created", "-pk")
        constraints = [
            models.UniqueConstraint(fields=["recipient", "event_key"], name="unique_inbox_event"),
        ]
