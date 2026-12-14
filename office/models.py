from django.conf import settings
from django.db import models
from django.utils import timezone


class Operation(models.Model):
    kind = models.CharField("Operação", max_length=14, choices=[
        ("purchase", "Aquisição"), ("gift", "Doação"), ("inventory", "Inventário"),
        ("care", "Conservação")])
    title = models.CharField("Designação ou referência", max_length=180)
    unit = models.ForeignKey("catalog.AcademicUnit", on_delete=models.PROTECT, verbose_name="Unidade")
    copy = models.ForeignKey("catalog.Copy", on_delete=models.PROTECT, null=True, blank=True)
    amount = models.DecimalField("Custo em MZN", max_digits=12, decimal_places=2, default=0)
    notes = models.TextField("Observações", max_length=600, blank=True)
    state = models.CharField(max_length=10, default="open", db_index=True, choices=[
        ("open", "Pendente"), ("done", "Concluída"), ("cancel", "Cancelada")])
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    closed = models.DateTimeField(null=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(amount__gte=0), name="operation_nonnegative")]


class Activity(models.Model):
    day = models.DateField(default=timezone.localdate, db_index=True)
    version = models.ForeignKey("documents.Version", on_delete=models.CASCADE)
    visitor = models.CharField(max_length=64)
    opens = models.PositiveIntegerField(default=0)
    requests = models.PositiveIntegerField(default=0)
    downloads = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["day","version","visitor"], name="daily_document_visitor")]


def track(user, version, field):
    from django.utils.crypto import salted_hmac
    visitor = salted_hmac("office.activity", str(user.pk), algorithm="sha256").hexdigest()
    row, _ = Activity.objects.get_or_create(day=timezone.localdate(), visitor=visitor, version=version)
    Activity.objects.filter(pk=row.pk).update(**{field: models.F(field)+1})
