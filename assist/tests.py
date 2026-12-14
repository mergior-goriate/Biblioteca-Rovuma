from datetime import timedelta
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from accounts.roles import ensure_role
from catalog.models import AcademicUnit
from catalog.test_availability import reader, editor, make_copy
from discovery.models import RepositoryText
from documents.models import Document, Version, SearchText
from repository.models import Deposit, Revision
from .models import Source, Usage
from .views import Query


@override_settings(ACADEMIC_ASSISTANT_ENABLED=True)
class AssistantTests(TestCase):
    def setUp(self):
        self.user = reader("A56")
        self.operator = editor("operator")
        self.operator.groups.add(ensure_role("curador_assistente"))
        self.url = reverse("assistant")
        self.version = Version.objects.create(document=Document.objects.create(edition=make_copy().edition),
            pages=2, sha256="a"*64, authorization="teste", state="published", access_mode="download")
        self.index = SearchText.objects.create(version=self.version, indexed=timezone.now(),
            authorization="Teste", text="Introdução.\fA educação é um processo de aprendizagem.")
        self.key = "v"+str(self.version.pk)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.post(self.url, {"grant": self.key, "reference": "FC1"}).status_code, 302)
        self.client.force_login(self.user)

    def test_source_states(self):
        self.assertContains(self.client.get(self.url), "1 fonte autorizada")
        Source.objects.all().delete()
        response = self.client.get(self.url)
        self.assertContains(response, "Abrir pesquisa unificada")
        self.assertNotContains(response, "assistant-question")

    def test_evidence_and_privacy(self):
        response = self.client.post(self.url, {"mode": "ask", "q": "O que é ensino?"})
        self.assertContains(response, "Página 2")
        self.assertContains(response, "A educação é")
        self.assertContains(response, reverse("work", args=[self.version.document.edition.work_id]))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(Usage.objects.get().external_cost_usd, 0)
        for question in ("vulcões", "ensino marciano", "o que é"):
            self.assertContains(self.client.post(self.url, {"mode":"ask", "q":question}), "Sem evidência")

    def test_permissions(self):
        self.assertEqual(self.client.post(self.url, {"grant":self.key, "revoke":1}).status_code, 403)
        self.client.force_login(self.operator)
        self.client.post(self.url, {"grant":self.key, "revoke":1})
        self.assertFalse(Source.objects.get().active)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.post(self.url, {"mode":"summary","sources":[self.key]}), "educação")
        with override_settings(ACADEMIC_ASSISTANT_ENABLED=False):
            self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertFalse(Usage.objects.exists())

    def test_recheck(self):
        for mode, state in [("read","published"), ("download","archived")]:
            Version.objects.update(access_mode=mode, state=state)
            self.assertNotContains(self.client.get(self.url), "Atlas")
        Version.objects.update(state="published")
        SearchText.objects.update(indexed=timezone.now()+timedelta(seconds=1))
        self.assertNotContains(self.client.get(self.url), "Atlas")

    def test_modes_and_embargo(self):
        revision = Revision.objects.create(deposit=Deposit.objects.create(owner=self.operator),
            number=1, title="Investigação escolar", authors="Ana", state="live", published=timezone.now(), pages=1, year=2025, access="public",
            department=AcademicUnit.objects.create(name="Ensino", level="department"))
        index = RepositoryText.objects.create(revision=revision, authorization="Teste", text="Educação em Moçambique.")
        Source.objects.create(revision=revision, operator=self.operator, indexed=index.indexed, reference="FC2")
        for mode, label in Query.base_fields["mode"].choices:
            data = {"mode": mode, "q":"ensino", "sources":[self.key, "r"+str(revision.pk)]}
            response = self.client.post(self.url, data)
            self.assertContains(response, "Educação em Moçambique.")
            self.assertContains(response, "A educação é")
        for access, release in [("closed",None), ("campus",None), ("public",timezone.localdate()+timedelta(days=1))]:
            Revision.objects.update(access=access, release=release)
            self.assertNotContains(self.client.post(self.url, data), "Moçambique.")
