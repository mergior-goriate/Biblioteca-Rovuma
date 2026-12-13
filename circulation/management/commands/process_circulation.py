from django.core.management.base import BaseCommand

from circulation.queue import process


class Command(BaseCommand):
    help = "Actualiza filas e prazos no portal, sem enviar mensagens externas."

    def handle(self, *args, **options):
        process()
        self.stdout.write("Processamento da circulação concluído.")
