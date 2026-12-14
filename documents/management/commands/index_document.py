import shutil
import subprocess
from tempfile import TemporaryDirectory
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from pypdf import PdfReader


def extract(path, ocr=False):
    if not path.is_file() or path.stat().st_size > 100 * 1024**2:
        raise CommandError('PDF ausente ou superior ao limite de 100 MiB.')
    reader = PdfReader(path)
    if len(reader.pages) > 1000:
        raise CommandError('Limite de 1000 páginas.')
    if ocr and (len(reader.pages) > 50 or not shutil.which('tesseract') or not shutil.which('pdftoppm')):
        raise CommandError('OCR exige tesseract, pdftoppm e até 50 páginas.')
    chunks, size = [], 0
    for number, page in enumerate(reader.pages, 1):
        value = (page.extract_text() or '').replace('\x00', '')
        if not value.strip() and ocr:
            with TemporaryDirectory() as folder:
                prefix = str(Path(folder) / 'page')
                try:
                    subprocess.run(['pdftoppm', '-f', str(number), '-l', str(number), '-scale-to', '1800', '-png', '-singlefile', str(path), prefix], check=True, capture_output=True, timeout=30)
                    result = subprocess.run(['tesseract', prefix+'.png', 'stdout', '-l', 'por+eng'], check=True, capture_output=True, timeout=30)
                except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
                    raise CommandError('OCR local falhou; verifique as dependências e idiomas.') from exc
                value = result.stdout.decode('utf-8', errors='replace').replace('\x00', '')
        size += len(value)
        if size > 2_000_000:
            raise CommandError('Limite de texto excedido.')
        chunks.append(value.replace('\f', ' '))
    text = '\f'.join(chunks).strip(' \r\n\t')
    if not text.strip():
        raise CommandError('Sem texto extraível; requer OCR local autorizado.')
    return text


class Command(BaseCommand):
    help = 'Indexa localmente um PDF publicado com autorização explícita; não envia dados a terceiros.'

    def add_arguments(self, parser):
        parser.add_argument('version')
        parser.add_argument('--authorization', required=True)
        parser.add_argument('--ocr', action='store_true', help='Reconhecimento local para páginas sem texto (até 50 páginas)')

    def handle(self, *args, **options):
        from documents.models import SearchText, Version
        from documents.storage import reading_pdf
        authorization = options['authorization'].strip()
        if not authorization:
            raise CommandError('Indique a autorização para indexação.')
        try:
            version = Version.objects.get(pk=options['version'], state=Version.State.PUBLISHED, document__edition__work__state='published')
        except (Version.DoesNotExist, ValueError):
            raise CommandError('Versão publicada não encontrada.')
        path = reading_pdf(version)
        text = extract(path, options['ocr'])
        SearchText.objects.update_or_create(version=version, defaults={'authorization': authorization, 'text': text, 'indexed': timezone.now()})
        self.stdout.write('Texto indexado.')
