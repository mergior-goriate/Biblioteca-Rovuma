from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from catalog.test_availability import reader, make_copy
from .models import Project, Reference, Annotation, SearchHistory
from .bibliography import STYLES, parse, serialize


class LabTests(TestCase):
    def setUp(self):
        self.owner = reader("LAB-01")
        self.client.force_login(self.owner)
        self.other = Client()
        self.other.force_login(reader("LAB-02"))
        self.project = Project.objects.create(owner=self.owner, title="Ambiente")
        self.url = reverse("project", args=[self.project.pk])
        self.ref = Reference.objects.create(project=self.project, title="Flora", year=2021, kind="book",
                                            authors="Silva, Ana", publisher="Teste", notes="privado", folder="Campo")
        self.detail = reverse("lab_record", args=[self.ref.pk])

    def test_private(self):
        self.assertEqual(Client().get(self.url).status_code, 302)
        self.assertEqual(self.other.get(self.url).status_code, 404)
        self.assertEqual(self.other.get(self.detail).status_code, 404)
        self.assertEqual(self.other.post(reverse("remove_reference", args=[self.ref.pk])).status_code, 404)
        self.assertContains(self.client.get(self.detail), "APA 7")
        self.assertContains(self.client.get(self.url, {"pasta":"Campo"}), "Flora")
        self.assertNotContains(self.client.get(self.url, {"estado":"done"}), "Flora")
        self.assertContains(self.client.get(reverse("lab")), "Ambiente")
        self.assertEqual(self.client.post(reverse("lab"), {"title":"Novo"}).status_code, 302)

    def test_bibliography(self):
        for style in STYLES:
            result = serialize([self.ref], style)
            self.assertIn("Flora", result)
            self.assertIn("Silva", result)
            self.assertIn("2021", result)
        for fmt in ("bib", "ris", "json"):
            data = self.client.get(self.url, {"export":fmt}).content.decode()
            self.assertNotIn("privado", data)
            self.assertEqual(parse(data)[0]["title"], "Flora")
        self.ref.authors = ""
        self.assertEqual(serialize([self.ref], "apa"), "")
        self.assertTrue(self.ref.missing)

    def test_import_and_dedup(self):
        url = reverse("import_refs", args=[self.project.pk])
        self.ref.doi = "10.2222/test"
        data = serialize([self.ref], "ris").encode()
        for _ in range(2):
            self.client.post(url, {"file":SimpleUploadedFile("ref.ris", data)})
        self.assertEqual(self.project.references.count(), 2)
        self.client.post(url, {"file":SimpleUploadedFile("bad.ris", b"TY  - BOOK")})
        self.assertEqual(self.project.references.count(), 2)

    def test_history_and_preparation(self):
        make_copy()
        page = self.client.get(reverse("discover"), {"q":"Atlas", "remember":"on"})
        token = page.context["page"][0]["token"]
        payload = {"token":token, "project":self.project.pk}
        self.assertEqual(self.other.post(reverse("from_search"), payload).status_code, 404)
        self.assertContains(self.client.post(reverse("from_search"), payload), "Atlas")
        self.assertEqual(SearchHistory.objects.get().owner, self.owner)
        self.other.post(reverse("clear_history"))
        self.assertEqual(SearchHistory.objects.count(), 1)
        self.client.post(reverse("clear_history"))
        self.assertFalse(SearchHistory.objects.exists())

    @patch("lab.views.fetch")
    def test_doi_and_edit(self, fetch):
        fetch.return_value = ([{"title":"Estudo", "doi":"10.2000/abc", "year":2021}], "")
        url = reverse("add_reference", args=[self.project.pk])
        self.assertContains(self.client.get(url, {"doi":"10.2000/abc"}), "Estudo")
        data = {"title":"Estudo", "reading":"reading", "kind":"book", "doi":"10.2000/abc"}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertContains(self.client.post(url, data), "DOI já existe")
        self.assertContains(self.client.get(self.url), "Estudo")

    @patch("lab.management.commands.process_lab.scan")
    def test_scanned_document(self, scan):
        from documents.worker import Rejected
        from django.core.management.base import CommandError
        with TemporaryDirectory() as temp, self.settings(PRIVATE_ROOT=Path(temp)):
            scan.side_effect = Rejected("Quarentena")
            self.client.post(self.detail, {"file": SimpleUploadedFile("a.pdf", b"PDF"), "authorization": "Teste"})
            with self.assertRaises(CommandError):
                call_command("process_lab")
            self.assertEqual(self.client.get(reverse("lab_download", args=[self.ref.pk, "txt"])).status_code, 404)

    @patch("lab.management.commands.process_lab.scan")
    def test_document(self, scan):
        with TemporaryDirectory() as temp, self.settings(PRIVATE_ROOT=Path(temp)):
            data = Path("docs/documento-demonstracao.pdf").read_bytes()
            response = self.client.post(self.detail, {"file":SimpleUploadedFile("a.pdf", data), "authorization":"Teste"})
            self.assertEqual(response.status_code, 302)
            url = reverse("lab_download", args=[self.ref.pk, "pdf"])
            self.assertEqual(self.client.get(url).status_code, 404)
            call_command("process_lab")
            scan.assert_called_once()
            self.assertEqual(self.other.get(url).status_code, 404)
            self.assertEqual(b"".join(self.client.get(url).streaming_content), data)
            self.client.post(self.detail, {"page":9999,"text":"inválida"})
            self.assertFalse(Annotation.objects.exists())
            self.client.post(self.detail, {"page":1,"text":"Leitura para amanhã"})
            self.assertContains(self.client.get(self.url, {"q":"amanhã"}), "Flora")
            self.assertContains(self.client.get(self.detail), "Leitura para amanhã")
