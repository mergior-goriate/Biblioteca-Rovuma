from django.conf import settings
from django.db import models
from django.db.models import Q


class Source(models.Model):
    version = models.OneToOneField("documents.Version", on_delete=models.CASCADE, null=True)
    revision = models.OneToOneField("repository.Revision", on_delete=models.CASCADE, null=True)
    reference = models.CharField(max_length=240)
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    indexed = models.DateTimeField()
    active = models.BooleanField(default=True)
    changed = models.DateTimeField(auto_now=True)

    class Meta:
        permissions = [("authorize_source", "Autorizar fontes para análise local")]
        constraints = [models.CheckConstraint(
            condition=Q(version=None, revision__isnull=False) | Q(version__isnull=False, revision=None),
            name="assist_single_original")]


class Usage(models.Model):
    created = models.DateTimeField(auto_now_add=True)
    mode = models.CharField(max_length=20)
    sources = models.PositiveSmallIntegerField()
    results = models.PositiveSmallIntegerField()
    external_cost_usd = models.DecimalField(max_digits=10, decimal_places=6, default=0)
