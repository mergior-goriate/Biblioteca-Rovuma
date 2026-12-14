from django.core.management.base import BaseCommand

from time import sleep

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import CommandError

from circulation.inbox import eligible
from circulation.queue import process
from circulation.models import Notice


def deliver():
    if not (settings.CIRCULATION_NOTICES_ENABLED and settings.CIRCULATION_EMAIL_ENABLED):
        return
    for item in Notice.objects.filter(mail_state="pending").select_related("recipient").iterator():
        row = Notice.objects.filter(pk=item.pk)
        if not row.filter(mail_state="pending").update(mail_state="sending"):
            continue
        prefs = getattr(item.recipient, "preferences", None)
        if (not eligible(item.recipient) or not item.recipient.verified_email or item.read_at
                or not prefs or not prefs.mail
                or (item.event_key.startswith(("course:", "publication:")) and not prefs.news)):
            row.update(mail_state="skipped")
            continue
        try:
            sent = send_mail("Biblioteca Rovuma FC · Novo aviso",
                             "Abra o sino de notificações na sua área da Biblioteca Rovuma FC.",
                             None, [item.recipient.verified_email])
        except Exception:
            row.update(mail_state="failed")
            continue
        row.update(mail_state="sent" if sent else "failed")


class Command(BaseCommand):
    help = "Actualiza filas e prazos no portal, com envio opcional."

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=int, default=0)

    def handle(self, *args, **options):
        interval = options["interval"]
        if interval and interval < 60:
            raise CommandError("Intervalo mínimo de 60 segundos.")
        while True:
            process()
            from office.news import dispatch
            dispatch()
            deliver()
            if not interval:
                return
            sleep(interval)
