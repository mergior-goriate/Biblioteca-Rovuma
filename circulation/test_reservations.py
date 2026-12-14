from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import connection, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from audit.models import Event
from catalog.availability import copies_with_availability
from catalog.models import Copy, LocalConsultation, Location
from catalog.test_availability import reader
from documents.models import Document, DigitalLoan, LoanPolicy, Version
from . import queue, services
from .models import LendingRule, Notice, Reservation
from .tests import Fixtures


ACTIVE = dict(PHYSICAL_LOANS_ENABLED=True, PHYSICAL_RESERVATIONS_ENABLED=True, CIRCULATION_NOTICES_ENABLED=True)


class QueueFixtures(Fixtures):
    def setUp(self):
        super().setUp()
        self.rule.pickup_hours = 24
        self.rule.reminder_days = 7
        self.rule.save()
        self.other = reader("LEITOR-302")
        self.other.groups.add(self.rule.readers)
        self.args = [self.copy.edition_id, self.copy.location_id]
        self.url = reverse("reserve_edition", args=self.args)
        self.history = reverse("physical_history")
        self.detail = reverse("work", args=[self.work.pk])

    def book(self, person):
        return queue.reserve(person, *self.args)


class ClosedQueueTests(QueueFixtures, TestCase):
    def test_disabled_even_with_matching_groups(self):
        self.assertNotContains(self.portal.get(self.detail), self.url)
        self.assertEqual(self.portal.post(self.url).status_code, 403)
        with override_settings(PHYSICAL_LOANS_ENABLED=True):
            self.assertEqual(self.portal.post(self.url).status_code, 403)
            self.lend()
        queue.process()
        self.assertFalse(Notice.objects.exists())
        self.assertFalse(Reservation.objects.exists())


@override_settings(**ACTIVE)
class QueueTests(QueueFixtures, TestCase):
    def test_access_and_explicit_rule(self):
        self.assertEqual(Client().post(self.url).status_code, 302)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertEqual(self.portal.get(self.url).status_code, 405)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.reader)
        self.assertEqual(csrf.post(self.url).status_code, 403)
        self.assertContains(self.portal.get(self.detail), self.url)
        self.rule.pickup_hours = None
        self.rule.save()
        with self.assertRaises(ValidationError):
            self.book(self.reader)
        self.rule.pickup_hours = 12
        self.rule.save()
        self.reader.groups.remove(self.rule.readers)
        self.assertNotContains(self.portal.get(self.detail), self.url)
        with self.assertRaises(ValidationError):
            self.book(self.reader)

    def test_cancel_then_collect_specific_copy(self):
        self.assertContains(self.portal.post(self.url, follow=True), "Para levantamento")
        ready = Reservation.objects.get()
        with self.assertRaises(ValidationError):
            self.book(self.reader)
        second = self.book(self.other)
        self.assertEqual(second.state, "waiting")
        self.assertFalse(copies_with_availability().get(pk=self.copy.pk).free_now)
        self.assertContains(self.portal.get(self.detail), "Reservado")
        self.assertNotContains(self.portal.get(self.detail), self.other.institutional_number)
        self.client.post(reverse("consultations"), self.payload)
        self.assertFalse(LocalConsultation.objects.exists())
        with self.assertRaises(ValidationError):
            services.issue(self.staff, self.copy.inventory, self.other.institutional_number)
        self.assertEqual(self.portal.post(reverse("cancel_reservation", args=[second.pk])).status_code, 403)
        self.assertTrue(queue.cancel(self.reader, ready.pk))
        self.assertFalse(queue.cancel(self.reader, ready.pk))
        second.refresh_from_db()
        self.assertEqual(second.state, "ready")
        loan = services.issue(self.staff, self.copy.inventory, self.other.institutional_number)
        second.refresh_from_db()
        self.assertEqual((second.state, second.loan_id), ("collected", loan.pk))
        self.assertFalse(copies_with_availability().get(pk=self.copy.pk).free_now)

    def test_expiry_releases_to_earliest_compatible_request(self):
        first = self.book(self.reader)
        next_ticket = self.book(self.other)
        third = reader("LEITOR-304")
        third.groups.add(self.rule.readers)
        last = self.book(third)
        self.assertEqual(self.book_position(third), 2)
        with patch("django.utils.timezone.now", return_value=first.expires):
            call_command("process_circulation", verbosity=0)
            queue.process()
        first.refresh_from_db()
        next_ticket.refresh_from_db()
        last.refresh_from_db()
        self.assertEqual([first.state, next_ticket.state, last.state], ["expired", "ready", "waiting"])
        self.assertEqual(Notice.objects.filter(recipient=self.other,event_key__startswith="reservation:").count(), 1)

    def book_position(self, person):
        client = Client()
        client.force_login(person)
        return client.get(self.history, {"secao": "reservas"}).context["page"][0].position

    def test_return_promotes_and_waiter_prevents_renewal(self):
        loan = self.lend()
        with self.assertRaises(ValidationError):
            self.book(self.reader)
        ticket = self.book(self.other)
        with self.assertRaises(ValidationError):
            services.renew(self.staff, loan.pk, loan.due)
        services.receive(self.staff, loan.pk)
        ticket.refresh_from_db()
        self.assertEqual(ticket.copy, self.copy)
        self.other.groups.remove(self.rule.readers)
        queue.process()
        ticket.refresh_from_db()
        self.assertEqual(ticket.state, "cancelled")
        self.assertTrue(copies_with_availability().get(pk=self.copy.pk).free_now)

    def test_local_return_and_suspension(self):
        entry = LocalConsultation.objects.create(reader=self.other, copy=self.copy)
        ticket = self.book(self.reader)
        self.assertEqual(ticket.state, "waiting")
        self.client.post(reverse("return_copy", args=[entry.pk]))
        ticket.refresh_from_db()
        self.assertEqual(ticket.state, "ready")
        with override_settings(PHYSICAL_RESERVATIONS_ENABLED=False):
            with self.assertRaises(ValidationError):
                self.lend()
            self.assertEqual(self.portal.post(reverse("cancel_reservation", args=[ticket.pk])).status_code, 302)
            self.assertTrue(copies_with_availability().get(pk=self.copy.pk).free_now)

    def test_other_eligible_rule_with_free_copy(self):
        LocalConsultation.objects.create(reader=self.other, copy=self.copy)
        another = Copy.objects.create(edition=self.copy.edition, location=self.copy.location, inventory="INV-2")
        rule = LendingRule.objects.get(pk=self.rule.pk)
        rule.pk, rule.reference = None, "Segunda regra"
        rule.save()
        rule.copies.add(another)
        self.assertEqual(self.book(self.reader).copy_id, another.pk)

    def test_private_inbox_and_deadlines_once_per_event(self):
        loan = self.lend()
        for day in (loan.due - timedelta(days=1), loan.due, loan.due + timedelta(days=1)):
            with patch("django.utils.timezone.localdate", return_value=day):
                queue.process()
                queue.process()
        self.assertEqual(Notice.objects.count(), 4)
        self.assertEqual(Notice.objects.filter(event_key=f"loan:{loan.pk}:opened").count(), 1)
        notice = Notice.objects.first()
        url = reverse("read_notice", args=[notice.pk])
        other = Client()
        other.force_login(self.other)
        self.assertNotContains(other.get(self.history, {"secao": "avisos"}), loan.title)
        self.assertEqual(other.post(url).status_code, 404)
        self.assertContains(self.portal.get(self.history, {"secao": "avisos"}), "Em atraso")
        self.assertEqual(self.portal.get(url).status_code, 405)
        self.assertEqual(self.portal.post(url).status_code, 302)
        notice.refresh_from_db()
        self.assertIsNotNone(notice.read_at)

    def test_digital_history_only_for_owner(self):
        version = Version.objects.create(document=Document.objects.create(edition=self.copy.edition))
        policy = LoanPolicy.objects.create(version=version, authorization="Teste")
        DigitalLoan.objects.create(reader=self.other, policy=policy, expires=timezone.now() + timedelta(hours=2))
        self.assertNotContains(self.portal.get(self.history, {"secao": "digitais"}), "Atlas")
        DigitalLoan.objects.create(reader=self.reader, policy=policy, expires=timezone.now() - timedelta(hours=1))
        page = self.portal.get(self.history, {"secao": "digitais"})
        self.assertContains(page, "Expirou em")
        self.assertEqual(page.context["digital_count"], 0)

    def test_consultations_counted_once_and_dates_do_not_change_snapshot(self):
        url = reverse("circulation_report")
        self.client.post(reverse("consultations"), self.payload)
        self.book(self.other)
        context = self.client.get(url).context
        self.assertEqual(dict(context["activity"])["Consultas locais iniciadas"], 1)
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        previous = self.client.get(url, {"inicio": yesterday, "fim": yesterday}).context
        self.assertEqual(dict(previous["activity"])["Consultas locais iniciadas"], 0)
        self.assertEqual(dict(previous["snapshot"])["Reservas em fila"], 1)
        self.staff.groups.remove(self.rule.operators)
        self.assertNotContains(self.client.get(reverse("desk_reservations")), self.other.institutional_number)
        self.assertEqual(dict(self.client.get(url).context["snapshot"])["Reservas em fila"], 0)

    def test_report_protects_scope_and_exports_only_totals(self):
        report = reverse("circulation_report")
        pending = reverse("desk_reservations")
        self.book(self.reader)
        for url in (report, pending):
            self.assertEqual(Client().get(url).status_code, 302)
            self.assertEqual(self.portal.get(url).status_code, 403)
        self.assertContains(self.client.get(pending), self.reader.institutional_number)
        self.assertEqual(self.client.get(report, {"local": Location.objects.create(name="Fora").pk}).status_code, 400)
        self.assertEqual(self.client.get(report, {"inicio": "2099-01-01", "formato": "csv"}).status_code, 400)
        self.lend()
        report_page = self.client.get(report)
        self.assertEqual(dict(report_page.context["snapshot"])["Empréstimos em curso"], 1)
        result = self.client.get(report, {"formato": "csv", "local": self.copy.location_id})
        self.assertContains(result, "Reservas levantadas,1")
        for value in (self.reader.institutional_number, self.work.title, self.copy.inventory):
            self.assertNotContains(result, value)
        self.assertTrue(Event.objects.filter(action="Exportou relatório de circulação").exists())
        self.staff.groups.remove(self.rule.operators)
        self.assertEqual(dict(self.client.get(report).context["activity"])["Entregas físicas"], 0)
        self.assertEqual(self.client.get(report, {"local": self.copy.location_id}).status_code, 400)


@skipUnless(connection.vendor == "postgresql", "Requer bloqueios de linha")
@override_settings(**ACTIVE)
class RaceTests(QueueFixtures, TransactionTestCase):
    def test_two_readers_and_one_free_copy(self):
        barrier = Barrier(2)

        def compete(person):
            try:
                barrier.wait(timeout=10)
                return self.book(person).state
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(compete, [self.reader, self.other]), ["waiting", "ready"])
        self.assertEqual(Reservation.objects.filter(copy=self.copy).count(), 1)
