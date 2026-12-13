from hashlib import file_digest
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from documents.management.commands.index_document import extract
from repository.models import Revision
from discovery.models import RepositoryText


class Command(BaseCommand):
    help = "Indexa apenas PDFs públicos do repositório com autorização explícita."

    def add_arguments(self, parser):
        parser.add_argument("revision", type=int)
        parser.add_argument("--authorization", required=True)
        parser.add_argument("--ocr", action="store_true")

    def handle(self, *args, **options):
        ref = options["authorization"].strip()
        row = Revision.objects.filter(pk=options["revision"], state="live", access="public").first()
        if not ref or not row or (row.release and row.release > timezone.localdate()):
            raise CommandError("Exige versão pública, sem embargo activo e autorização.")
        with row.path.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != row.digest:
                raise CommandError("Integridade do original por confirmar.")
        text = extract(row.path, options["ocr"])
        RepositoryText.objects.update_or_create(revision=row, defaults={
            "text": text, "authorization": ref, "ocr": options["ocr"],
        })
