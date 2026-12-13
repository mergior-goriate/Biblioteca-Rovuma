from datetime import timedelta

from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from audit.models import Event
from documents.models import Document, Version, LoanPolicy, DigitalLoan
from .importing import preview
from .metadata import normalize_identifier
from .models import Author, Copy, Edition, Identifier, Location, Work


class MetadataTests(TestCase):
    def setUp(self):
        self.editor = User.objects.create_user(username="editor", state=User.State.ACTIVE)
        self.editor.user_permissions.add(Permission.objects.get(codename="manage_collection"))
        self.client.force_login(self.editor)
        self.reader = User.objects.create_user(
            username="student", institutional_number="0199", state=User.State.ACTIVE,
            credential_until=timezone.localdate() + timedelta(days=1),
        )
        self.portal = Client()
        self.portal.force_login(self.reader)
        self.work = Work.objects.create(title="Fauna", language="Português", kind="masters", state="published")
        self.edition = Edition.objects.create(work=self.work, label="Original", year=2025)
        self.edit = reverse("edit_work", args=[self.work.pk])

    def test_kinds_and_classification(self):
        self.assertTrue({"book", "manual", "article", "other", "thesis", "manuscript"} <= set(Work.Kind.values))
        for code, label in Work.Kind.choices:
            with self.subTest(kind=code):
                work = Work.objects.create(title=label, language="PT", kind=code, state="published")
                results = self.portal.get(reverse("catalogue"), {"tipo": code}).context["page"]
                self.assertIn(work, results)
                self.assertTrue(all(item.kind == code for item in results))
        data = {"title": "Fauna", "kind": "masters", "language": "PT", "classification": "CDU"}
        self.assertContains(self.client.post(self.edit, data), "em conjunto")
        self.assertEqual(self.client.post(self.edit, {**data, "class_code": "59(679)"}).status_code, 302)
        self.assertContains(self.portal.get(reverse("catalogue"), {"q": "59(679)"}), "Fauna")
        self.assertContains(self.portal.get(reverse("work", args=[self.work.pk])), "59(679)")
        self.assertIn("class_code", Event.objects.get(action="Guardou obra").details["fields"])

    def test_author_directory_and_orcid(self):
        route = reverse("new_location", args=["autor"])
        data = {"name": "Autora de teste", "orcid": "https://orcid.org/0000-0002-1825-0097",
                "affiliation": "Instituto de teste"}
        self.assertEqual(self.portal.post(route, data).status_code, 403)
        self.assertEqual(self.client.post(route, data).status_code, 302)
        author = Author.objects.get()
        self.assertEqual(author.orcid, "0000-0002-1825-0097")
        self.work.authors.add(author)
        self.assertContains(self.client.get(reverse("locations"), {"autor": "Instituto"}), "1 obra")
        self.assertContains(self.portal.get(reverse("catalogue"), {"q": "0000000218250097"}), "Fauna")
        self.assertEqual(self.client.post(route, {**data, "name": "Outra"}).status_code, 200)
        self.assertContains(self.client.post(route, {"name": "Teste", "orcid": "0000000218250098"}), "ORCID inválido")
        self.assertEqual(Author.objects.count(), 1)
        for name in ("Entidade A", "Entidade B"):
            self.assertEqual(self.client.post(route, {"name": name}).status_code, 302)
        self.assertEqual(Author.objects.filter(orcid__isnull=True).count(), 2)

    def test_identifier_rules_and_editor(self):
        for scheme, value, result in (
            ("ISBN", "978-0-306-40615-7", "9780306406157"), ("ISBN", "0-306-40615-2", "0306406152"),
            ("ISSN", "03178471", "0317-8471"), ("DOI", "https://doi.org/10.1234/ABC", "10.1234/abc"),
            ("Handle", "https://hdl.handle.net/123/4", "123/4"), ("URI", "urn:example:1", "urn:example:1"),
            ("Local", "C-123", "C-123"),
        ):
            self.assertEqual(normalize_identifier(scheme, value), (scheme, result))
        for scheme, value in (("ISBN", "9780306406150"), ("ISSN", "03178470"), ("DOI", "incompleto"),
                              ("Handle", "/teste"), ("URI", "sem esquema")):
            with self.assertRaises(ValidationError):
                normalize_identifier(scheme, value)
        url = reverse("new_related", args=["identificador", self.edition.pk])
        self.assertEqual(self.client.post(url, {"scheme": "isbn", "value": "978-0-306-40615-7"}).status_code, 302)
        self.assertContains(self.client.post(url, {"scheme": "ISBN", "value": "9780306406157"}), "já está registado")
        self.assertContains(self.portal.get(reverse("catalogue"), {"q": "978-0-306-40615-7"}), "Fauna")
        old = Identifier.objects.create(edition=self.edition, scheme="ISBN", value="LEGADO")
        edit = reverse("edit_related", args=["identificador", self.edition.pk, old.pk])
        self.assertEqual(self.client.post(edit, {"scheme": "ISBN", "value": "LEGADO"}).status_code, 302)

    def test_edition_fields_and_protected_exports(self):
        route = reverse("edit_related", args=["edicao", self.work.pk, self.edition.pk])
        self.assertContains(self.client.get(route), "Formação académica")
        data = {"label": "Original", "year": "2025", "programme": "Biologia", "advisor": "Docente de teste",
                "institution": "Faculdade de teste", "series": "Fundo A"}
        self.assertContains(self.client.post(route, {**data, "duration": "-00:01:00"}), "positiva")
        self.assertEqual(self.client.post(route, data).status_code, 302)
        self.assertContains(self.portal.get(reverse("catalogue"), {"q": "Faculdade de teste"}), "Fauna")
        self.assertContains(self.portal.get(reverse("work", args=[self.work.pk])), "Docente de teste")

        def export(fmt):
            return reverse("work_bibliography", args=[self.work.pk, self.edition.pk, fmt])

        url = export("json")
        self.assertEqual(Client().get(url).status_code, 302)
        data = self.portal.get(url).json()
        self.assertEqual(data["edition"]["programme"], "Biologia")
        self.assertEqual(data["authors"], [])
        self.assertNotIn("copies", data)
        self.assertContains(self.portal.get(export("apa")), "Dissertação de mestrado, Faculdade de teste")
        self.assertContains(self.portal.get(export("bib")), "@mastersthesis")
        self.assertContains(self.portal.get(export("ris")), "TY  - THES")
        Work.objects.filter(pk=self.work.pk).update(state="draft")
        self.assertEqual(self.portal.get(url).status_code, 404)

    def test_csv_extended_preview_and_conflict_rollback(self):
        Location.objects.create(name="Sala")
        header = ("titulo,idioma,edicao,ano,editora,autores,inventario,localizacao,"
                  "tipo,sistema,classificacao,instituicao,esquema,identificador\n")
        row = "Flora,PT,1,2024,E,Ana,F-1,Sala,doctorate,CDD,580,Universidade,ISSN,03178471\n"
        url = reverse("import_collection")
        for bad in (row.replace("doctorate", "falso"), row.replace("CDD", ""), row.replace("8471", "8472")):
            self.assertTrue(preview(header + bad)[1])
        csv = header + row + row.replace("F-1", "F-2")
        self.assertContains(self.client.post(url, {"csv": csv, "action": "preview"}), "0317-8471")
        self.assertEqual(self.client.post(url, {"csv": csv, "action": "confirm"}).status_code, 302)
        work = Work.objects.get(title="Flora")
        self.assertEqual((work.kind, work.class_code, work.state), ("doctorate", "580", "draft"))
        self.assertEqual(work.editions.get().institution, "Universidade")
        self.assertEqual(Identifier.objects.count(), 1)
        self.assertEqual(Copy.objects.count(), 2)
        another = row.replace("ISSN,03178471", ",").replace("F-1", "F-3")
        conflict = header + another + another.replace("F-3", "F-4").replace("580", "100")
        self.client.post(url, {"csv": conflict, "action": "preview"})
        self.assertContains(self.client.post(url, {"csv": conflict, "action": "confirm"}), "conflito")
        self.assertEqual(Copy.objects.count(), 2)

    def test_ebook_cannot_bypass_exclusive_loan(self):
        self.work.kind = Work.Kind.EBOOK
        self.work.save()
        version = Version.objects.create(document=Document.objects.create(edition=self.edition),
                                         pages=1, state="published", access_mode="read",
                                         authorization="Teste", sha256="a" * 64)
        policy = LoanPolicy.objects.create(version=version, seats=3, days=1, authorization="Teste")
        DigitalLoan.objects.create(policy=policy, reader=self.editor, expires=timezone.now() + timedelta(days=1))
        self.portal.post(reverse("loan_borrow", args=[version.pk]))
        self.assertEqual(DigitalLoan.objects.count(), 1)
        response = self.client.post(self.edit, {"kind": "article", "title": "Fauna", "language": "PT"})
        self.assertContains(response, "fim dos empréstimos")
        self.work.refresh_from_db()
        self.assertEqual(self.work.kind, "ebook")
