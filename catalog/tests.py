from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import Permission
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from documents.models import Document, Version
from reading.models import SavedWork
from .models import Author, Collection, Copy, Edition, Identifier, Location, Work
from .views import WorkForm


class CatalogueTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = cls.create_student("0042")
        cls.editor = User.objects.create_user(username="editor", state=User.State.ACTIVE)
        cls.editor.user_permissions.add(Permission.objects.get(codename="manage_collection"))
        cls.work = Work.objects.create(
            title="Ecologia & conservação", language="Português", state=Work.State.PUBLISHED,
        )
        cls.edition = Edition.objects.create(work=cls.work, label="2.ª edição", publisher="UniRovuma", year=2025)
        cls.location = Location.objects.create(name="Sala de leitura")
        cls.copy = Copy.objects.create(edition=cls.edition, location=cls.location, inventory="R-42")

    @classmethod
    def create_student(cls, number):
        return User.objects.create_user(
            username=number, institutional_number=number, state=User.State.ACTIVE,
            credential_until=timezone.localdate() + timedelta(days=1),
        )

    def test_collection_visibility_and_combined_filter(self):
        self.client.force_login(self.editor)
        self.assertRedirects(self.client.post(reverse("new_collection"), {
            "name": "Biologia", "description": "Leituras do primeiro semestre",
        }), reverse("manage_collections"))
        collection = Collection.objects.get(name="Biologia")
        edit_work = reverse("edit_work", args=[self.work.pk])
        form = self.client.get(edit_work).context["form"]
        self.assertFalse(form.is_bound)
        self.assertEqual(form["title"].value(), self.work.title)
        self.assertRedirects(self.client.post(edit_work, {
            "title": self.work.title, "kind": self.work.kind, "language": self.work.language,
            "collections": [collection.pk],
        }), reverse("manage_work", args=[self.work.pk]))
        draft = Work.objects.create(title="Obra ainda em revisão", language="Português")
        draft.collections.add(collection)
        student = Client()
        student.force_login(self.student)
        catalogue = reverse("catalogue")
        self.assertNotContains(student.get(catalogue), collection.name)
        self.assertEqual(student.get(catalogue, {"coleccao": collection.pk}).status_code, 404)
        edit_collection = reverse("edit_collection", args=[collection.pk])
        self.assertEqual(student.post(edit_collection, {"name": "Outro nome"}).status_code, 403)
        self.assertRedirects(self.client.post(edit_collection, {
            "name": collection.name, "description": collection.description, "published": "on",
        }), reverse("manage_collections"))
        response = student.get(catalogue, {"coleccao": collection.pk, "q": "conservação", "formato": "fisico"})
        self.assertContains(response, collection.description)
        self.assertEqual(list(response.context["page"]), [self.work])
        self.assertContains(student.get(reverse("work", args=[self.work.pk])), f"?coleccao={collection.pk}")

    def test_bibliographic_export_respects_work_and_edition(self):
        self.work.authors.add(Author.objects.create(name="Ana Matola"), Author.objects.create(name="Ivo Dinis"))
        Identifier.objects.create(edition=self.edition, scheme="DOI", value="https://doi.org/10.0000/exemplo")
        Identifier.objects.create(edition=self.edition, scheme="ISBN", value="EXEMPLO")
        bib = reverse("work_bibliography", args=[self.work.pk, self.edition.pk, "bib"])
        ris = reverse("work_bibliography", args=[self.work.pk, self.edition.pk, "ris"])
        self.assertEqual(self.client.get(bib).status_code, 302)
        self.client.force_login(self.student)
        response = self.client.get(bib)
        self.assertIn(f'attachment; filename="rovuma-{self.edition.pk}.bib"', response["Content-Disposition"])
        self.assertIn("private", response["Cache-Control"])
        self.assertContains(response, r"Ecologia \& conservação")
        self.assertContains(response, "Ana Matola and Ivo Dinis")
        self.assertContains(response, "doi = {10.0000/exemplo}")
        response = self.client.get(ris)
        self.assertContains(response, "TI  - Ecologia & conservação\r\n")
        self.assertContains(response, "AU  - Ana Matola\r\n")
        self.assertContains(response, "PY  - 2025\r\n")
        self.assertContains(response, "SN  - EXEMPLO\r\n")
        self.assertTrue(response.content.endswith(b"ER  - \r\n"))
        other = Work.objects.create(title="Outra obra", language="Português", state=Work.State.PUBLISHED)
        self.assertEqual(self.client.get(reverse("work_bibliography", args=[other.pk, self.edition.pk, "bib"])).status_code, 404)
        Work.objects.filter(pk=self.work.pk).update(state=Work.State.ARCHIVED)
        self.assertEqual(self.client.get(ris).status_code, 404)

    def test_saved_works_are_private_idempotent_and_follow_publication(self):
        save = reverse("save_work", args=[self.work.pk])
        detail = reverse("work", args=[self.work.pk])
        library = reverse("library")
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(save).status_code, 405)
        for _ in range(2):
            self.assertRedirects(self.client.post(save, {"action": "save"}), detail)
        self.assertEqual(SavedWork.objects.filter(work=self.work).count(), 1)
        self.assertContains(self.client.get(library), detail)
        other = Client()
        other.force_login(self.create_student("0043"))
        self.assertNotContains(other.get(library), detail)
        self.assertRedirects(other.post(save, {"action": "remove", "source": "library"}), library)
        self.assertTrue(SavedWork.objects.filter(user=self.student, work=self.work).exists())
        Work.objects.filter(pk=self.work.pk).update(state=Work.State.ARCHIVED)
        self.assertNotContains(self.client.get(library), detail)
        self.assertEqual(self.client.post(save, {"action": "save"}).status_code, 404)
        Work.objects.filter(pk=self.work.pk).update(state=Work.State.PUBLISHED)
        self.assertRedirects(self.client.post(save, {"action": "remove", "source": "library"}), library)
        self.assertFalse(SavedWork.objects.filter(user=self.student, work=self.work).exists())

    def test_last_local_copy_unpublishes_work_without_digital_edition(self):
        self.client.force_login(self.editor)
        edit = reverse("edit_related", args=["exemplar", self.edition.pk, self.copy.pk])
        data = {"inventory": self.copy.inventory, "location": self.location.pk, "state": Copy.State.MAINTENANCE}
        document = Document.objects.create(edition=self.edition)
        version = Version.objects.create(document=document, state=Version.State.PUBLISHED, pages=1,
                                         authorization="Licença de teste", sha256="a" * 64)
        self.assertRedirects(self.client.post(edit, data), reverse("manage_work", args=[self.work.pk]))
        self.work.refresh_from_db()
        self.assertEqual(self.work.state, Work.State.PUBLISHED)
        Version.objects.filter(pk=version.pk).update(state=Version.State.ARCHIVED)
        self.assertRedirects(self.client.post(edit, data), reverse("manage_work", args=[self.work.pk]))
        self.work.refresh_from_db()
        self.assertEqual(self.work.state, Work.State.DRAFT)
        self.assertEqual(self.client.get(reverse("work", args=[self.work.pk])).status_code, 404)

    def test_metadata_save_preserves_concurrent_publication_change(self):
        self.client.force_login(self.editor)
        edit = reverse("edit_work", args=[self.work.pk])
        save_form = WorkForm.save

        def save_after_withdrawal(form, *args, **kwargs):
            Work.objects.filter(pk=self.work.pk).update(state=Work.State.DRAFT)
            return save_form(form, *args, **kwargs)

        with patch.object(WorkForm, "save", save_after_withdrawal):
            self.assertRedirects(self.client.post(edit, {
                "title": "Ecologia marinha", "kind": self.work.kind, "language": self.work.language,
            }), reverse("manage_work", args=[self.work.pk]))
        self.work.refresh_from_db()
        self.assertEqual(self.work.state, Work.State.DRAFT)
        self.assertEqual(self.work.title, "Ecologia marinha")

    def test_import_preview_duplicates_and_permissions(self):
        url = reverse('import_collection')
        content = 'titulo,idioma,edicao,ano,editora,autores,inventario,localizacao\nBotânica,Português,1,2025,Editora,Ana Matola,R-43,Sala de leitura\n'
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(url, {'csv': content, 'action': 'confirm'}).status_code, 403)
        self.client.force_login(self.editor)
        self.assertContains(self.client.post(url, {'csv': content, 'action': 'preview'}), 'Botânica')
        self.assertFalse(Copy.objects.filter(inventory='R-43').exists())
        self.assertRedirects(self.client.post(url, {'csv': content, 'action': 'confirm'}), reverse('collection'))
        self.assertEqual(Copy.objects.get(inventory='R-43').edition.work.state, Work.State.DRAFT)
        self.assertContains(self.client.post(url, {'csv': content, 'action': 'confirm'}), 'duplicado')

    def test_local_consultation_and_return(self):
        from .models import LocalConsultation
        self.client.force_login(self.editor)
        url = reverse('consultations')
        payload = {'inventory': self.copy.inventory, 'number': self.student.institutional_number}
        self.assertRedirects(self.client.post(url, payload), url)
        self.assertContains(self.client.post(url, payload), 'já em consulta')
        entry = LocalConsultation.objects.get()
        self.assertRedirects(self.client.post(reverse('return_copy', args=[entry.pk])), url)
        entry.refresh_from_db()
        self.assertIsNotNone(entry.closed)
        self.assertRedirects(self.client.post(url, payload), url)

    def test_academic_visibility(self):
        from .models import AcademicUnit
        unit = AcademicUnit.objects.create(name='Biologia', level=AcademicUnit.Level.DEGREE)
        unit.works.add(self.work, Work.objects.create(title='Obra reservada', language='Português'))
        self.client.force_login(self.student)
        response = self.client.get(reverse('academic_portal'))
        self.assertContains(response, "Ecologia &amp; conservação")
        self.assertNotContains(response, 'Obra reservada')
        self.assertEqual(self.client.get(reverse('academic_manage')).status_code, 403)
        self.client.force_login(self.editor)
        self.assertContains(self.client.post(reverse('academic_edit', args=[unit.pk]), {'name': 'Biologia', 'level': 'degree', 'parent': unit.pk}), 'Hierarquia circular')

    def test_apa_export(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('work_bibliography', args=[self.work.pk, self.edition.pk, 'apa']))
        self.assertContains(response, 'Ecologia & conservação. (2025). UniRovuma.')
        self.assertIn('.txt', response['Content-Disposition'])

    def test_scoped_academic_membership(self):
        from .models import AcademicUnit, AcademicMembership
        one = AcademicUnit.objects.create(name='Departamento A', level='department')
        other = AcademicUnit.objects.create(name='Departamento B', level='department')
        child = AcademicUnit.objects.create(name='Curso A', level='degree', parent=one)
        child.works.add(self.work)
        AcademicMembership.objects.create(user=self.student, unit=one, role='coordinator')
        self.client.force_login(self.student)
        response = self.client.get(reverse('my_academic'))
        self.assertContains(response, 'Curso A')
        self.assertNotContains(response, 'Departamento B')
        self.assertEqual(self.client.get(reverse('academic_memberships')).status_code, 403)

    def test_academic_filters_combine_and_preserve_student_scope(self):
        from .models import AcademicUnit, AcademicMembership

        course = AcademicUnit.objects.create(name='Biologia', level=AcademicUnit.Level.DEGREE)
        year = AcademicUnit.objects.create(name='1.º ano', level=AcademicUnit.Level.YEAR, parent=course)
        subject = AcademicUnit.objects.create(name='Ecologia', level=AcademicUnit.Level.SUBJECT, parent=year)
        other = AcademicUnit.objects.create(name='Geologia', level=AcademicUnit.Level.SUBJECT)
        self.work.kind = Work.Kind.MANUAL
        self.work.save(update_fields=['kind'])
        subject.works.add(
            self.work,
            Work.objects.create(title='Obra em rascunho', language='Português', kind=Work.Kind.MANUAL),
        )
        other.works.add(self.work)
        AcademicMembership.objects.create(user=self.student, unit=subject, role=AcademicMembership.Role.STUDENT)
        self.client.force_login(self.student)

        query = {'tipo': 'manual', 'idioma': self.work.language, 'formato': 'fisico', 'ano': str(self.edition.year)}
        result = self.client.get(reverse('academic_portal'), query)
        self.assertContains(result, 'Ecologia &amp; conservação', count=2)
        self.assertNotContains(result, 'Obra em rascunho')
        self.assertNotContains(self.client.get(reverse('academic_portal'), {**query, 'formato': 'digital'}),
                               'Ecologia &amp; conservação')
        scoped = self.client.get(reverse('my_academic'), {**query, 'ano': f'curricular-{year.pk}'})
        self.assertContains(scoped, 'Ecologia &amp; conservação', count=1)
        self.assertNotContains(scoped, 'Geologia')
        self.assertContains(scoped, f'value="curricular-{year.pk}" selected')

    def test_apa_article_and_structured_author(self):
        self.work.kind = Work.Kind.ARTICLE; self.work.save()
        self.work.authors.add(Author.objects.create(name='Ana Matola', apa_name='Matola, A.'))
        self.edition.journal = 'Revista de teste'; self.edition.volume = '4'; self.edition.issue = '2'; self.edition.pages = '10–12'; self.edition.save()
        self.client.force_login(self.student)
        response = self.client.get(reverse('work_bibliography', args=[self.work.pk, self.edition.pk, 'apa']))
        self.assertContains(response, 'Matola, A. (2025). Ecologia & conservação. Revista de teste, 4(2), 10–12.')

    def test_export_metadata_only_editor_and_published(self):
        Work.objects.create(title='Não publicada', language='Português')
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse('export_metadata')).status_code, 403)
        self.client.force_login(self.editor)
        response = self.client.get(reverse('export_metadata'))
        self.assertEqual(response.json()['records'][0]['dc:title'], self.work.title)

    def test_coordinator_can_only_manage_assigned_units(self):
        from .models import AcademicUnit, AcademicMembership
        own = AcademicUnit.objects.create(name='Curso atribuído', level='degree')
        other = AcademicUnit.objects.create(name='Curso alheio', level='degree')
        AcademicMembership.objects.create(user=self.student, unit=own, role='coordinator')
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse('academic_works', args=[other.pk])).status_code, 403)
        self.assertRedirects(self.client.post(reverse('academic_works', args=[own.pk]), {'works': [self.work.pk]}), reverse('my_academic'))
        self.assertTrue(own.works.filter(pk=self.work.pk).exists())

class ResearchTest(TestCase):
    def setUp(self):
        self.student = CatalogueTest.create_student("research1")
        self.client.force_login(self.student)

    def test_directory_and_external_links(self):
        response = self.client.get(reverse("research"), {"q": "water quality"})
        for name in ("Scopus", "Web of Science", "Google Académico", "OpenAlex",
                     "Cochrane Library", "LILACS", "Embase", "CAPES", "BDTD", "ResearchGate", "PsycInfo", "JSTOR", "ROAD", "Latindex", "OpenDOAR", "CORE", "AfricArXiv", "Trove", "Informit", "Research Data Australia", "arXiv"):
            self.assertContains(response, name)
        self.assertContains(response, "https://scholar.google.com/scholar?q=water+quality")
        self.assertContains(response, "https://arxiv.org/search/?query=water+quality")
        self.assertContains(response, "https://bdtd.ibict.br/vufind/Search/Results?lookfor=water+quality")

    @patch("catalog.research.get_json")
    def test_pubmed_search(self, fetch):
        from django.core.cache import cache
        cache.clear()
        fetch.side_effect = [
            {"esearchresult": {"idlist": ["1234"]}},
            {"result": {"1234": {"title": "Example article", "pubdate": "2025", "authors": [{"name": "A Matola"}]}}},
        ]
        response = self.client.get(reverse("research"), {"fonte": "pubmed", "q": "water quality"})
        self.assertContains(response, "Example article")
        self.assertContains(response, "https://pubmed.ncbi.nlm.nih.gov/1234/")

    @patch("catalog.research.get_json")
    def test_external_provider_does_not_scrape(self, fetch):
        response = self.client.get(reverse("research"), {"fonte": "scholar", "q": "water"})
        self.assertEqual(response.status_code, 200)
        fetch.assert_not_called()

    def test_requires_authentication(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("research")).status_code, 302)

    @patch("catalog.research.urlopen")
    def test_internet_archive_search_displays_texts_and_original_records(self, fetch):
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        fetch.return_value.__enter__.return_value.read.return_value = b"""
            {"response":{"numFound":9,"docs":[
                {"identifier":"manual-rovuma","title":"Manual de botanica",
                 "creator":["A. Matola","B. Langa"],"year":"1923"},
                {"identifier":"../bad","title":"Registo inesperado"}
            ]}}
        """
        response = self.client.get(reverse("research"), {"fonte": "internet_archive", "q": "botanica"})
        self.assertContains(response, "Resultados do Internet Archive")
        self.assertContains(response, "Manual de botanica")
        self.assertContains(response, "A. Matola, B. Langa")
        self.assertContains(response, reverse("archive_reader", args=["manual-rovuma"]))
        self.assertContains(response, "https://archive.org/services/img/manual-rovuma")
        self.assertContains(response, "pagina=2")
        self.assertNotContains(response, "Registo inesperado")
        requested_url = fetch.call_args.args[0].full_url
        self.assertTrue(requested_url.startswith("https://archive.org/advancedsearch.php?"))
        self.assertIn("mediatype%3Atexts", requested_url)
        self.assertIn("fl%5B%5D=identifier&fl%5B%5D=title", requested_url)
        second = self.client.get(reverse("research"), {"fonte": "internet_archive", "q": "botanica", "pagina": "2"})
        self.assertContains(second, "Página 2")
        self.assertContains(second, "pagina=1")
        self.assertIn("page=2", fetch.call_args.args[0].full_url)

        fetch.side_effect = OSError
        fallback = self.client.get(reverse("research"), {"fonte": "internet_archive", "q": "manual indisponível"})
        self.assertContains(fallback, "Pesquisar no sítio oficial")
        self.assertContains(fallback, "https://archive.org/search?query=")

    @patch("catalog.research.get_json")
    def test_internet_archive_reader_opens_only_public_full_text(self, fetch):
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        metadata = {"mediatype": "texts", "title": "Manual de botânica"}
        public_pdf = {"name": "manual.pdf", "format": "Text PDF"}
        fetch.return_value = {"metadata": metadata, "files": [public_pdf]}
        reader = self.client.get(reverse("archive_reader", args=["manual-publico"]), {
            "q": "botânica", "pagina": "2",
        })
        self.assertTemplateUsed(reader, "reader.html")
        self.assertContains(reader, f'data-pdf="{reverse("archive_pdf", args=["manual-publico"])}"')
        self.assertContains(reader, 'https://archive.org/details/manual-publico')
        self.assertContains(reader, "pagina=2")

        for identifier, record in [
            ("emprestimo", {"metadata": {**metadata, "access-restricted-item": "true"}, "files": [public_pdf]}),
            ("livro-privado", {"metadata": metadata, "files": [{**public_pdf, "private": "true"}]}),
            ("amostra", {"metadata": metadata, "files": [{**public_pdf, "name": "manual_preview.pdf"}]}),
        ]:
            with self.subTest(identifier=identifier):
                fetch.return_value = record
                response = self.client.get(reverse("archive_reader", args=[identifier]))
                self.assertRedirects(response, f"https://archive.org/details/{identifier}",
                                     fetch_redirect_response=False)
                self.assertNotContains(response, "<iframe", status_code=302)
                self.assertEqual(self.client.get(reverse("archive_pdf", args=[identifier])).status_code, 404)

        fetch.side_effect = OSError
        unavailable = self.client.get(reverse("archive_reader", args=["fora-de-servico"]))
        self.assertRedirects(unavailable, "https://archive.org/details/fora-de-servico", fetch_redirect_response=False)

    @patch("catalog.research.archive_download.open")
    @patch("catalog.research.get_json")
    def test_internet_archive_pdf_streams_public_byte_ranges(self, metadata, fetch):
        from email.message import Message
        from io import BytesIO
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        metadata.return_value = {
            "metadata": {"mediatype": "texts", "title": "Manual"},
            "files": [{"name": "Manual de teste.pdf", "format": "Text PDF"}],
        }
        content = BytesIO(b"%PDF")
        content.status = 206
        content.headers = Message()
        content.headers["Content-Type"] = "application/pdf"
        content.headers["Content-Length"] = "4"
        content.headers["Accept-Ranges"] = "bytes"
        content.headers["Content-Range"] = "bytes 0-3/99"
        fetch.return_value = content
        url = reverse("archive_pdf", args=["teste-publico"])
        response = self.client.get(url, HTTP_RANGE="bytes=0-3")
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response["Content-Range"], "bytes 0-3/99")
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content), b"%PDF")
        # Django's test client closes the response when the stream is exhausted.
        self.assertTrue(response.closed)
        self.assertTrue(content.closed)
        request = fetch.call_args.args[0]
        self.assertEqual(request.full_url, "https://archive.org/download/teste-publico/Manual%20de%20teste.pdf")
        self.assertEqual(request.headers["Range"], "bytes=0-3")
        self.assertEqual(self.client.get(url, HTTP_RANGE="bytes=0-3,7-8").status_code, 416)

    @patch("catalog.research.urlopen")
    def test_arxiv_search_renders_preprints_in_the_portal(self, fetch):
        from django.core.cache import cache
        cache.clear()
        self.addCleanup(cache.clear)
        fetch.return_value.__enter__.return_value.read.return_value = b"""
            <feed xmlns="http://www.w3.org/2005/Atom">
              <entry>
                <id>http://arxiv.org/abs/2301.12345v2</id>
                <title>  Example preprint  </title>
                <author><name>A Matola</name></author>
                <published>2023-01-20T00:00:00Z</published>
              </entry>
            </feed>
        """
        response = self.client.get(reverse("research"), {"fonte": "arxiv", "q": "quantum"})
        self.assertContains(response, "Example preprint")
        self.assertContains(response, "A Matola")
        self.assertContains(response, "https://arxiv.org/abs/2301.12345v2")
        self.assertIn("search_query=all%3Aquantum", fetch.call_args.args[0].full_url)
