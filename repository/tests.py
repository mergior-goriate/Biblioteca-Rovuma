from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from accounts.roles import ensure_role
from catalog.models import AcademicUnit, Author
from catalog.test_availability import editor, reader
from .models import Revision
from .metadata import OAI


class Deposits(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.settings_context = self.settings(PRIVATE_ROOT=Path(temp.name))
        self.settings_context.enable()
        self.addCleanup(self.settings_context.disable)
        self.author = reader("123456")
        self.staff = editor("biblioteca")
        self.staff.groups.add(ensure_role("revisor"))
        self.unit = AcademicUnit.objects.create(name="Biologia", level="department")
        self.owner, self.desk = Client(), Client()
        self.owner.force_login(self.author)
        self.desk.force_login(self.staff)

    def deposit(self, previous=None, **overrides):
        url = reverse("new_revision", args=[previous.deposit_id]) if previous else reverse("submit_deposit")
        data = dict(kind="Tese", title="Estudo de campo", authors="Ana\nCarlos", faculty="Ciências",
                    department=self.unit.pk, year=2024, language="Português", abstract="Análise",
                    keywords="dados, ambiente", licence="CC BY 4.0", access="public", consent="on",
                    pdf=SimpleUploadedFile("tese.pdf", Path("docs/documento-demonstracao.pdf").read_bytes()))
        data.update(overrides)
        response = self.owner.post(url, data)
        self.assertEqual(response.status_code, 302, response.context["form"].errors if response.context else "")
        return Revision.objects.latest("pk")

    def action(self, row, decision, note=""):
        return self.desk.post(reverse("decide", args=[row.pk]), {"decision": decision, "note": note})

    def publish(self, row):
        with patch("repository.management.commands.check_deposits.scan") as scan:
            call_command("check_deposits")
            self.assertTrue(scan.called)
        for choice in ("approve", "publish"):
            self.assertEqual(self.action(row, choice).status_code, 302)
        row.refresh_from_db()
        self.assertEqual(row.state, "live")

    def download(self, client, url):
        response = client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF-"))

    def test_decision_notices(self):
        with self.settings(CIRCULATION_NOTICES_ENABLED=True):
            row = self.deposit()
            with patch("repository.management.commands.check_deposits.scan"):
                call_command("check_deposits")
            self.assertEqual(self.action(row, "approve").status_code, 302)
            self.assertEqual(self.action(row, "reject").status_code, 400)
            self.assertEqual(self.action(row, "reject", "Direitos por confirmar").status_code, 302)
            self.assertEqual(self.action(row, "publish").status_code, 400)
            notices = self.author.circulation_notices
            for state in ("approved", "rejected"):
                self.assertEqual(notices.filter(event_key=f"revision:{row.pk}:{state}").count(), 1)
            self.assertEqual(self.owner.get(reverse("original_pdf", args=[row.pk])).status_code, 404)

    def test_workflow_and_preservation(self):
        row = self.deposit()
        url = reverse("original_pdf", args=[row.pk])
        self.assertEqual(self.owner.get(url).status_code, 404)
        self.assertEqual(self.client.get(reverse("revision", args=[row.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("repository")), row.title)
        self.assertEqual(self.action(row, "publish").status_code, 400)
        self.assertEqual(self.action(row, "approve").status_code, 400)
        self.assertEqual(self.owner.post(reverse("decide", args=[row.pk])).status_code, 403)
        self.assertContains(self.desk.get(reverse("repository"), {"area": "revisao"}), row.title)
        self.publish(row)
        self.assertContains(self.client.get(reverse("repository"), {"q": "Carlos"}), row.title)
        self.download(self.client, url)
        newer = self.deposit(row, title="Nova versão", access="closed")
        self.download(self.client, url)
        self.publish(newer)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.download(self.owner, url)
        self.assertEqual(self.client.get(reverse("original_pdf", args=[newer.pk])).status_code, 404)
        self.assertContains(self.client.get(reverse("deposit", args=[row.deposit_id]), follow=True), "Nova versão")
        call_command("check_deposits", verify=True)
        newer.path.write_bytes(b"alterado")
        with self.assertRaises(CommandError):
            call_command("check_deposits", verify=True)

    def test_embargo_and_exports(self):
        row = self.deposit(release=timezone.localdate() + timedelta(days=1))
        self.publish(row)
        pdf = reverse("original_pdf", args=[row.pk])
        self.assertEqual(self.client.get(pdf).status_code, 404)
        self.download(self.owner, pdf)
        with patch("django.utils.timezone.localdate", return_value=row.release):
            self.download(self.client, pdf)
        dc = self.client.get(reverse("export_dc", args=[row.deposit_id, "json"])).json()
        self.assertEqual(dc["creator"], ["Ana", "Carlos"])
        self.assertNotIn(row.digest, str(dc))
        xml = self.client.get(reverse("export_dc", args=[row.deposit_id, "xml"]))
        self.assertTrue(ET.fromstring(xml.content).tag.endswith("}dc"))

    def test_invalid_upload_review_and_feedback(self):
        self.assertEqual(self.client.get(reverse("submit_deposit")).status_code, 302)
        self.assertEqual(self.owner.get(reverse("repository"), {"area": "revisao"}).status_code, 403)
        self.assertEqual(self.owner.post(reverse("submit_deposit"), {"title": "Erro"}).status_code, 200)
        self.assertFalse(Revision.objects.exists())
        row = self.deposit()
        self.assertEqual(self.action(row, "return").status_code, 400)
        self.assertEqual(self.action(row, "return", "Corrija a autoria").status_code, 302)
        self.assertContains(self.owner.get(reverse("revision", args=[row.pk])), "Corrija a autoria")
        self.assertEqual(self.deposit(row).number, 2)

    def test_roles_and_no_self_approval(self):
        for role in ("docente", "investigador"):
            person = editor(role)
            self.owner.force_login(person)
            self.assertEqual(self.owner.get(reverse("submit_deposit")).status_code, 403)
            person.groups.add(ensure_role(role), ensure_role("revisor"))
            row = self.deposit()
            self.assertEqual(self.owner.post(reverse("decide", args=[row.pk]),
                                             {"decision": "return", "note": "x"}).status_code, 403)

    def test_quarantine_and_campus(self):
        from documents.worker import Rejected
        row = self.deposit(access="campus")
        with patch("repository.management.commands.check_deposits.scan", side_effect=Rejected("teste")):
            call_command("check_deposits")
        row.refresh_from_db()
        self.assertEqual(row.state, "pending")
        self.publish(row)
        url = reverse("original_pdf", args=[row.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(reader("3280"))
        self.download(self.client, url)

    def test_author_and_faculty(self):
        author = Author.objects.create(name="Ana", orcid="0000-0002-1825-0097")
        row = self.deposit(orcids=author.orcid)
        self.assertEqual(row.catalog_authors.get(), author)
        self.assertNotContains(self.client.get(reverse("repository"), {"orcid": author.orcid}), row.title)
        self.publish(row)
        self.assertContains(self.client.get(reverse("repository"), {"orcid": author.orcid}), row.title)
        self.assertNotContains(self.client.get(reverse("repository"), {"faculdade": "Outra"}), row.title)

    def test_oai(self):
        row = self.deposit()

        def call(verb, **args):
            response = Client(enforce_csrf_checks=True).post(reverse("oai"), {"verb": verb, **args})
            root = ET.fromstring(response.content)
            self.assertEqual(root.tag, "{" + OAI + "}OAI-PMH")
            return root[-1]

        self.assertEqual(call("ListRecords", metadataPrefix="oai_dc").get("code"), "noRecordsMatch")
        self.publish(row)
        self.assertTrue(call("Identify").tag.endswith("Identify"))
        self.assertTrue(call("ListMetadataFormats").tag.endswith("ListMetadataFormats"))
        self.assertEqual(call("ListSets").get("code"), "noSetHierarchy")
        self.assertEqual(call("GetRecord", metadataPrefix="oai_dc", identifier="invalid").get("code"), "idDoesNotExist")
        self.assertEqual(call("ListRecords", metadataPrefix="wrong").get("code"), "cannotDisseminateFormat")
        self.assertEqual(call("ListRecords", metadataPrefix="oai_dc", until="x").get("code"), "badArgument")
        self.assertEqual(call("ListIdentifiers", resumptionToken="bad").get("code"), "badResumptionToken")
        self.assertIn(row.title, list(call("GetRecord", metadataPrefix="oai_dc", identifier=row.identifier).itertext()))
        self.publish(self.deposit(title="Segundo depósito"))
        with patch("repository.metadata.LIMIT", 1):
            first = call("ListIdentifiers", metadataPrefix="oai_dc")
            second = call("ListIdentifiers", resumptionToken=first[-1].text)
            self.assertNotEqual(first[0][0].text, second[0][0].text)
            self.assertIsNone(second[-1].text)
