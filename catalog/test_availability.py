from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth.models import Permission
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from audit.models import Event
from .models import AcademicUnit, Copy, Edition, LocalConsultation, Location, Work


def reader(number):
    return User.objects.create_user(
        username=number, institutional_number=number, state=User.State.ACTIVE,
        credential_until=timezone.localdate() + timedelta(days=1),
    )


def editor(name):
    user = User.objects.create_user(username=name, state=User.State.ACTIVE)
    user.user_permissions.add(Permission.objects.get(codename="manage_collection"))
    return user


def make_copy():
    work = Work.objects.create(title="Atlas", language="Português", state=Work.State.PUBLISHED)
    edition = Edition.objects.create(work=work, label="Primeira", year=2024)
    return Copy.objects.create(edition=edition, location=Location.objects.create(name="Sala A"), inventory="INV-1")


class AvailabilityTests(TestCase):
    def setUp(self):
        self.copy = make_copy()
        self.work = self.copy.edition.work
        self.staff = editor("editor")
        self.client.force_login(self.staff)
        self.public = Client()
        self.public.force_login(reader("observador"))
        self.student = reader("privado-123")
        self.payload = {"inventory": self.copy.inventory, "number": self.student.institutional_number}
        self.detail = reverse("work", args=[self.work.pk])

    def test_last_copy_remains_published_without_disclosing_the_reader(self):
        unit = AcademicUnit.objects.create(name="Ciências", level=AcademicUnit.Level.AREA)
        unit.works.add(self.work)
        catalogue = reverse("catalogue")
        self.assertContains(self.public.get(catalogue, {"formato": "livre"}), "Atlas")
        self.assertEqual(self.client.post(reverse("consultations"), self.payload).status_code, 302)
        for url in (self.detail, catalogue, reverse("academic_portal"), reverse("portal")):
            with self.subTest(url=url):
                response = self.public.get(url)
                self.assertContains(response, "Em consulta")
                self.assertNotContains(response, self.student.institutional_number)
        self.assertContains(self.public.get(self.detail), "Sem exemplares livres neste momento")
        self.assertNotContains(self.public.get(catalogue, {"formato": "livre"}), "Atlas")
        self.assertContains(self.public.get(catalogue, {"formato": "fisico"}), "Atlas")
        self.assertEqual(self.client.get(reverse("management")).context["free_copies"], 0)
        self.assertContains(self.client.get(reverse("manage_work", args=[self.work.pk])), "Em consulta")
        entry = LocalConsultation.objects.get()
        self.assertEqual(self.client.post(reverse("return_copy", args=[entry.pk])).status_code, 302)
        self.assertContains(self.public.get(self.detail), "Livre agora")
        self.assertEqual(self.client.get(reverse("management")).context["free_copies"], 1)
        self.assertContains(self.public.get(catalogue, {"formato": "livre"}), "Atlas")

    def test_mixed_editions_filters_and_non_local_states(self):
        LocalConsultation.objects.create(copy=self.copy, reader=self.student)
        edition = Edition.objects.create(work=self.work, label="Segunda", year=2025)
        Copy.objects.create(edition=edition, location=self.copy.location, inventory="INV-2")
        for state in (Copy.State.REMOVED, Copy.State.UNAVAILABLE, Copy.State.MAINTENANCE):
            Copy.objects.create(edition=edition, location=self.copy.location, inventory=state, state=state)
            response = self.client.post(reverse("consultations"), {**self.payload, "inventory": state})
            self.assertContains(response, "Exemplar indisponível")
        response = self.public.get(self.detail)
        self.assertContains(response, "Livres agora · 1 de 2")
        self.assertEqual([copy.inventory for copy in response.context["copies"]], ["INV-2", "INV-1"])
        for year, expected in ((2024, []), (2025, [self.work])):
            page = self.public.get(reverse("catalogue"), {"formato": "livre", "ano": year}).context["page"]
            self.assertEqual(list(page), expected)
        for state, expected in (("livre", ["INV-2"]), ("ocupado", ["INV-1"]), ("local", ["INV-1", "INV-2"])):
            page = self.client.get(reverse("inventory"), {"estado": state, "q": "Atlas"}).context["page"]
            self.assertEqual([copy.inventory for copy in page], expected)

    def test_block_reassignment_during_consultation_but_allow_condition_notes(self):
        LocalConsultation.objects.create(copy=self.copy, reader=self.student)
        route = reverse("edit_related", args=["exemplar", self.copy.edition_id, self.copy.pk])
        data = {"location": self.copy.location_id, "inventory": self.copy.inventory, "state": Copy.State.LOCAL}
        for change in ({"state": Copy.State.MAINTENANCE}, {"inventory": "INV-X"},
                       {"location": Location.objects.create(name="Sala B").pk}):
            self.assertContains(self.client.post(route, {**data, **change}), "Registe a devolução")
        self.assertEqual(self.client.post(route, {**data, "condition": "Bom"}).status_code, 302)
        self.work.refresh_from_db()
        self.copy.refresh_from_db()
        self.assertEqual(self.work.state, Work.State.PUBLISHED)
        self.assertEqual(self.copy.state, Copy.State.LOCAL)
        self.assertEqual(self.copy.condition, "Bom")

    def test_only_staff_can_change_occupancy_and_credentials_must_be_valid(self):
        url = reverse("consultations")
        self.assertEqual(self.public.post(url, self.payload).status_code, 403)
        self.assertEqual(self.public.get(reverse("inventory")).status_code, 403)
        self.student.credential_until = timezone.localdate() - timedelta(days=1)
        self.student.save(update_fields=["credential_until"])
        self.assertContains(self.client.post(url, self.payload), "credencial inválida")
        self.assertFalse(LocalConsultation.objects.exists())


@skipUnless(connection.vendor == "postgresql", "Requer bloqueios de linha PostgreSQL")
class ConcurrentConsultationTests(TransactionTestCase):
    def test_two_desks_request_the_last_copy(self):
        copy = make_copy()
        barrier = Barrier(2, timeout=10)
        pairs = [(editor(f"balcao{i}"), reader(f"aluno{i}")) for i in range(2)]

        def request_copy(pair):
            staff, student = pair
            try:
                client = Client()
                client.force_login(staff)
                barrier.wait()
                response = client.post(reverse("consultations"), {
                    "inventory": copy.inventory, "number": student.institutional_number,
                })
                if response.status_code == 200:
                    self.assertContains(response, "já em consulta")
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(request_copy, pairs), [302, 200])
        self.assertEqual(LocalConsultation.objects.filter(copy=copy, closed__isnull=True).count(), 1)
        self.assertEqual(Event.objects.filter(action="Iniciou consulta local").count(), 1)
        self.assertEqual(Work.objects.get().state, Work.State.PUBLISHED)
