from hashlib import file_digest
from subprocess import TimeoutExpired

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from documents.worker import scan, pdf_pages, Rejected, PdfReadError
from repository.models import Revision
from audit.models import record


class Command(BaseCommand):
    help = "Analisa originais PDF em quarentena ou verifica integridade com --verify."

    def add_arguments(self, parser):
        parser.add_argument("--verify", action="store_true")

    def handle(self, *args, **options):
        rows = Revision.objects.all()
        if not options["verify"]:
            rows = rows.filter(state="pending")
        for row in rows.iterator():
            with row.path.open("rb") as source:
                if file_digest(source, "sha256").hexdigest() != row.digest:
                    raise CommandError(f"Integridade comprometida na versão {row.pk}")
            if options["verify"]:
                continue
            try:
                scan(row.path, required=True)
                pages = pdf_pages(row.path)
            except (Rejected, PdfReadError, TimeoutExpired, ValueError) as exc:
                self.stderr.write(f"Versão {row.pk} bloqueada · {type(exc).__name__}")
                continue
            with transaction.atomic():
                if Revision.objects.filter(pk=row.pk, state="pending").update(state="review", pages=pages):
                    record(None, "repository", "Análise concluída", row.pk)
