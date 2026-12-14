from datetime import timedelta
from django.conf import settings
from django.utils import timezone
from accounts.models import User
from circulation.queue import notify
from learning.models import Course
from repository.models import Revision


def dispatch():
    if not settings.CIRCULATION_NOTICES_ENABLED:
        return
    today = timezone.localdate()
    users = User.objects.filter(state="active", is_active=True, institutional_number__isnull=False,
                                credential_until__gte=today)
    for pk, expiry in users.filter(credential_until__lte=today+timedelta(days=7)).values_list("pk","credential_until"):
        notify(pk, f"credential:{expiry}", f"O seu credenciamento termina em {expiry:%d/%m/%Y}.")
    cutoff = timezone.now()-timedelta(days=7)
    from audit.models import Event
    published = [int(key) for key in Event.objects.filter(area="learning",action="Alterou publicação",created__gte=cutoff,details__published=True).values_list("reference",flat=True) if key.isdecimal()]
    events = [(f"course:{pk}", "Novo curso disponível na área de aprendizagem.")
              for pk in Course.objects.filter(published=True,pk__in=published).values_list("pk",flat=True)]
    events += [(f"publication:{pk}", "Nova publicação no repositório.")
               for pk in Revision.objects.filter(state="live",published__gte=cutoff).values_list("pk",flat=True)]
    for pk in users.filter(preferences__news=True).values_list("pk",flat=True).iterator():
        for key, message in events:
            notify(pk,key,message)
