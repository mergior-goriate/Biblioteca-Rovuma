from django.core.management.base import BaseCommand

from time import sleep

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import CommandError

from accounts.access import student
from circulation.queue import process
from circulation.models import Notice


def deliver():
    if not (settings.CIRCULATION_NOTICES_ENABLED and settings.CIRCULATION_EMAIL_ENABLED):
        return
    for item in Notice.objects.filter(mail_state="pending").select_related("recipient").iterator():
        row = Notice.objects.filter(pk=item.pk)
        if not row.filter(mail_state="pending").update(mail_state="sending"):
            continue
        if (not student(item.recipient) or not item.recipient.verified_email or item.read_at
                or not getattr(getattr(item.recipient, "preferences", None), "mail", False)):
            row.update(mail_state="skipped")
            continue
        try:
            sent = send_mail("Biblioteca Rovuma FC · Novo aviso",
                             "Consulte Minhas leituras → Empréstimos e reservas → Avisos no portal.",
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
