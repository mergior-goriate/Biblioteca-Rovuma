from unittest.mock import patch
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from catalog.test_availability import make_copy, reader
from catalog.models import Identifier
from .providers import fetch, normalize
from .views import combine, Search


class DiscoveryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.url = reverse("discover")
        self.reader = reader("DIS-01")

    def test_search_pages_without_technical_notes(self):
        self.client.force_login(self.reader)
        search = self.client.get(self.url)
        self.assertContains(search, "Filtros avançados e texto integral")
        self.assertNotContains(search, "Por omissão, a pesquisa é local.")
        sources = self.client.get(reverse("research"))
        self.assertContains(sources, "Abrir sítio oficial")
        self.assertNotContains(sources, "SciELO disponibiliza a API ArticleMeta")

    def test_local(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.client.force_login(self.reader)
        copy = make_copy()
        Identifier.objects.create(edition=copy.edition, scheme="ISBN", value="9781234567890")
        with patch("discovery.views.fetch") as call:
            self.assertContains(self.client.get(self.url, {"isbn": "978-1234567890"}), "Atlas")
            self.assertContains(self.client.get(self.url, {"q": "Atlas"}), "Atlas")
            self.assertContains(self.client.get(self.url, {"q": "Atlas", "inside": 1}), "0 resultados")
            call.assert_not_called()

    def test_dedup(self):
        data = Search({"q": "abc"})
        self.assertTrue(data.is_valid())
        raw = {"title": "abc", "doi": "10.2222/a"}
        result = combine([normalize(raw, "crossref"), normalize(dict(raw, citations=12), "semantic")], data.cleaned_data)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["citations"], 12)
        self.assertEqual(len(result[0]["also"]), 1)
        self.assertIsNone(normalize({"title":"X", "url":"javascript:alert(1)"}, "base"))

    @patch("catalog.research.get_json")
    def test_sources(self, get):
        get.return_value = {"results":[{"mainTitle":"Estudo", "id":"abc", "authors":[{"fullName":"A"}]}]}
        self.assertEqual(fetch("openaire", "a")[0][0]["authors"], "A")
        fetch("openaire", "a")
        self.assertEqual(get.call_count, 1)
        get.return_value = {"data":[{"title":"Paper", "externalIds":{"DOI":"10.3333/p"}, "citationCount":3}]}
        self.assertEqual(fetch("semantic","abc")[0][0]["citations"], 3)
        with patch.dict("os.environ", {"BASE_API_KEY":"test"}):
            get.return_value = {"response":{"docs":[{"dctitle":"Paper", "dclink":"https://example.org"}]}}
            self.assertEqual(fetch("base", "b")[0][0]["title"], "Paper")
        get.side_effect = TimeoutError()
        with self.assertLogs("discovery.providers"):
            self.assertTrue(fetch("crossref", "test")[1])

    def test_text_permissions(self):
        from documents.models import Document, Version, SearchText, LoanPolicy
        self.client.force_login(self.reader)
        copy = make_copy()
        doc = Document.objects.create(edition=copy.edition)
        version = Version.objects.create(document=doc, state="published", pages=1, sha256="a"*64, authorization="Teste")
        SearchText.objects.create(version=version, authorization="Teste", text="endemismo",
                                  indexed=version.created)
        query = {"q": "endemismo", "inside": "on"}
        self.assertContains(self.client.get(self.url, query), "Atlas")
        LoanPolicy.objects.create(version=version, authorization="Restrito")
        self.assertNotContains(self.client.get(self.url, query), "Atlas")

    def test_repository_embargo(self):
        from django.utils import timezone
        from datetime import timedelta
        from repository.models import Deposit, Revision
        from catalog.models import AcademicUnit
        from .models import RepositoryText
        self.client.force_login(self.reader)
        row = Revision.objects.create(deposit=Deposit.objects.create(owner=self.reader), number=1,
            state="live", published=timezone.now(), pages=1, year=2025, access="public",
            title="Estudo de campo", department=AcademicUnit.objects.create(name="D", level="department"))
        RepositoryText.objects.create(revision=row, text="endemismo", authorization="Teste")
        query = {"q":"endemismo", "inside":"on"}
        self.assertContains(self.client.get(self.url, query), row.title)
        row.release = timezone.localdate() + timedelta(days=1)
        row.save()
        self.assertNotContains(self.client.get(self.url, query), row.title)

    @patch("discovery.views.fetch", return_value=([], ""))
    def test_external_limit(self, fetch_api):
        self.client.force_login(self.reader)
        sources = ["catalog", "repo", "pubmed", "semantic", "europepmc", "crossref", "openaire"]
        response = self.client.get(self.url, {"q": "Atlas", "sources": sources})
        self.assertContains(response, "Seleccione até 5 APIs externas por pesquisa")
        self.assertCountEqual([call.args[0] for call in fetch_api.call_args_list], sources[2:])
        fetch_api.reset_mock()
        response = self.client.get(self.url, {"q": "Atlas", "sources": sources + ["base"]})
        self.assertContains(response, "Seleccione até 5 APIs externas por consulta.")
        fetch_api.assert_not_called()

    def test_constraints(self):
        self.assertFalse(Search({"q":"a","sources":["untrusted"]}).is_valid())
