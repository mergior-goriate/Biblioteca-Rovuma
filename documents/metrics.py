from django.db.models import F
from django.utils import timezone
from .models import UsageCount


def count_access(version, field):
    if field not in ('readers', 'downloads'):
        raise ValueError('Invalid metric')
    counter, _ = UsageCount.objects.get_or_create(version=version, day=timezone.localdate())
    UsageCount.objects.filter(pk=counter.pk).update(**{field: F(field) + 1})
