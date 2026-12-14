from collections import Counter
from hashlib import file_digest
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from django.core.management.base import BaseCommand, CommandError
from pypdf import PdfReader
from documents.management.commands.index_document import extract
from documents.worker import scan, pdf_pages, convert, validate_docx, validate_odt, validate_text
from lab.models import Attachment


def keywords(text):
    stop = set("para como mais pelo pela seus suas sobre entre este esta esse essa from with that which these their foram também pelas pelos numa muito esse estudo trabalho".split())
    words = re.findall(r"[^\W\d_]{4,45}", text.casefold())
    return [w for w, _ in Counter(w for w in words if w not in stop).most_common(12)]


def process(item):
    with item.path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != item.digest:
            raise CommandError("Falha de integridade.")
    scan(item.path, required=True)
    if item.extension != "pdf":
        checks = {"docx": validate_docx, "odt": validate_odt, "txt": validate_text}
        checks[item.extension](item.path)
        with TemporaryDirectory() as folder:
            convert(item.path, Path(folder), item.pdf, item.extension)
        scan(item.pdf, required=True)
    item.pages = pdf_pages(item.pdf)
    with item.pdf.open("rb") as stream:
        info = PdfReader(stream).metadata or {}
        item.metadata = {k: str(info[k]).replace("\x00", "")[:500] for k in
                         ("/Title", "/Author", "/Subject", "/Keywords", "/CreationDate") if info.get(k)}
    item.text = extract(item.pdf, item.ocr)
    item.keywords = keywords(item.text)
    item.ready = True
    item.save(update_fields=["pages", "metadata", "text", "keywords", "ready"])


class Command(BaseCommand):
    help = "Analisa e converte documentos autorizados do laboratório em ambiente restrito."

    def handle(self, *args, **options):
        failures = 0
        for item in Attachment.objects.filter(ready=False).iterator():
            try:
                process(item)
            except Exception as error:
                self.stderr.write(f"Documento {item.pk} em quarentena · {type(error).__name__}")
                failures += 1
        if failures:
            raise CommandError(f"{failures} documento(s) retido(s) para revisão.")
