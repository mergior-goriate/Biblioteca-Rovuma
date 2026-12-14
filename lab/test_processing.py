from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace

from django.test import SimpleTestCase
from pypdf import PdfWriter
from documents.management.commands.index_document import extract
from lab.management.commands.process_lab import keywords


class Processing(SimpleTestCase):
    def test_keywords(self):
        self.assertEqual(keywords("Flora flora para Moçambique")[0], "flora")

    @patch("documents.management.commands.index_document.shutil.which", return_value="test")
    @patch("documents.management.commands.index_document.subprocess.run")
    def test_ocr(self, run, which):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=540, height=720)
            writer.write(path)
            run.return_value = SimpleNamespace(stdout=b"Biblioteca Rovuma FC")
            self.assertEqual(extract(path, True), "Biblioteca Rovuma FC")
            self.assertEqual(run.call_count, 2)
            self.assertIn("por+eng", run.call_args.args[0])
