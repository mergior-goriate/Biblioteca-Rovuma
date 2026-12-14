from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import Attempt
from bridge.models import ApiKey
from office.models import Activity


class Command(BaseCommand):
    help = "Simular limpeza ou aplicar a política de retenção aprovada."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        for rows in [ApiKey.objects.filter(expires__lt=timezone.now()),
                     Attempt.objects.filter(updated__lt=timezone.now()-timedelta(days=1)),
                     Activity.objects.filter(day__lt=timezone.localdate()-timedelta(days=366))]:
            self.stdout.write(f"{rows.model.__name__} · {rows.count()}")
            if options["apply"]:
                rows.delete()
