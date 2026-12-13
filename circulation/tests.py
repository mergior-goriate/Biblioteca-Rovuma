from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.roles import ensure_role
from audit.models import Event
from catalog.availability import copies_with_availability
from catalog.models import Copy, LocalConsultation, Work
from catalog.test_availability import editor, make_copy, reader
from .models import LendingRule, PhysicalLoan, Renewal
from .services import issue, receive, renew


class Fixtures:
    def setUp(self):
        super().setUp()
        self.copy = make_copy()
        self.work = self.copy.edition.work
        self.reader = reader("LEITOR-290")
        self.staff = editor("operador")
        self.rule = LendingRule.objects.create(
            reference="Apenas teste", location=self.copy.location, kind=self.work.kind,
            readers=Group.objects.create(name="Leitores de teste"),
            operators=Group.objects.create(name="Balcão de teste"),
            enabled=True, days=7, max_open=1, max_renewals=2,
        )
        self.rule.copies.add(self.copy)
        self.staff.groups.add(ensure_role("circulacao"), self.rule.operators)
        self.reader.groups.add(self.rule.readers)
        self.payload = {"inventory": self.copy.inventory, "number": self.reader.institutional_number}
        self.client.force_login(self.staff)
        self.portal = Client()
        self.portal.force_login(self.reader)

    def lend(self):
        return issue(self.staff, **self.payload)


class ClosedTests(Fixtures, TestCase):
    def test_off_by_default_even_with_rule_and_permissions(self):
        desk = self.client.get(reverse("physical_desk"))
        self.assertContains(desk, "Saídas e renovações desactivadas")
        self.assertNotContains(desk, reverse("physical_issue"))
        self.assertEqual(self.client.post(reverse("physical_issue"), self.payload).status_code, 403)
        self.assertEqual(self.client.post(reverse("physical_renew", args=[1])).status_code, 403)
        with self.assertRaises(PermissionDenied):
            self.lend()
        self.assertFalse(PhysicalLoan.objects.exists())
        self.assertEqual(self.client.post(reverse("consultations"), self.payload).status_code, 302)

    def test_suspension_allows_only_returns_even_after_credential_expiry(self):
        with override_settings(PHYSICAL_LOANS_ENABLED=True):
            loan = self.lend()
        self.rule.enabled = False
        self.rule.save()
        self.reader.credential_until = timezone.localdate() - timedelta(days=1)
        self.reader.save()
        self.assertEqual(self.client.post(reverse("physical_renew", args=[loan.pk]),
                                          {"due": loan.due.isoformat()}).status_code, 403)
        url = reverse("physical_return", args=[loan.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 302)
        loan.refresh_from_db()
        self.assertEqual(loan.returned_by, self.staff)
        self.assertEqual(Event.objects.filter(action="Registou devolução física").count(), 1)
        self.assertTrue(copies_with_availability().get().free_now)


@override_settings(PHYSICAL_LOANS_ENABLED=True)
class LifecycleTests(Fixtures, TestCase):
    def test_desk_history_private_and_idempotent(self):
        self.assertEqual(self.client.post(reverse("physical_issue"), self.payload).status_code, 302)
        loan = PhysicalLoan.objects.get()
        due = timezone.localdate() + timedelta(days=7)
        self.assertEqual(loan.initial_due, due)
        self.assertEqual(loan.issued_by, self.staff)
        desk = self.client.get(reverse("physical_desk"))
        self.assertContains(desk, "LEITOR-290")
        self.assertContains(desk, "Renovar por 7 dias")
        self.assertIn("no-store", desk["Cache-Control"])
        self.assertContains(self.portal.get(reverse("library")), reverse("physical_history"))
        url = reverse("physical_renew", args=[loan.pk])
        for _ in range(2):
            self.assertEqual(self.client.post(url, {"due": due.isoformat()}).status_code, 302)
        loan.refresh_from_db()
        self.assertEqual(loan.due, due + timedelta(days=7))
        self.assertEqual(loan.renewals.get().operator, self.staff)
        renew(self.staff, loan.pk, loan.due)
        loan.refresh_from_db()
        with self.assertRaises(ValidationError):
            renew(self.staff, loan.pk, loan.due)
        self.assertEqual(Renewal.objects.count(), 2)
        self.assertTrue(receive(self.staff, loan.pk))
        self.assertFalse(receive(self.staff, loan.pk))
        history = self.portal.get(reverse("physical_history"))
        self.assertContains(history, "Renovado de", count=2)
        self.assertNotContains(history, self.staff.username)
        self.assertNotContains(history, self.rule.reference)
        self.assertContains(history, "Devolvido em")
        self.assertContains(self.client.get(reverse("physical_desk"), {"estado": "devolvidos"}), loan.inventory)
        self.assertEqual(Event.objects.filter(area="collection").count(), 4)
        self.portal.force_login(reader("outra-pessoa"))
        self.assertNotContains(self.portal.get(reverse("physical_history"), {"reader": self.reader.pk}), loan.inventory)

    def test_permissions_scope_csrf_and_post_only(self):
        loan = self.lend()
        self.assertEqual(self.portal.get(reverse("physical_desk")).status_code, 403)
        self.assertEqual(self.portal.post(reverse("physical_return", args=[loan.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("physical_issue")).status_code, 405)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.staff)
        self.assertEqual(csrf.post(reverse("physical_return", args=[loan.pk])).status_code, 403)
        other = editor("outro-balcao")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("physical_desk")).status_code, 403)
        other.groups.add(ensure_role("circulacao"))
        self.assertNotContains(self.client.get(reverse("physical_desk")), loan.inventory)
        self.assertEqual(self.client.post(reverse("physical_return", args=[loan.pk])).status_code, 403)
        self.assertIsNone(PhysicalLoan.objects.get().returned_at)

    def test_rule_and_reader_must_be_unambiguous_and_eligible(self):
        for field, value in (("enabled", False), ("kind", "article"), ("reference", " ")):
            with self.subTest(field=field):
                LendingRule.objects.filter(pk=self.rule.pk).update(**{field: value})
                with self.assertRaises(ValidationError):
                    self.lend()
                self.rule.save()
        self.rule.copies.clear()
        with self.assertRaises(ValidationError):
            self.lend()
        self.rule.copies.add(self.copy)
        self.reader.groups.clear()
        with self.assertRaises(ValidationError):
            self.lend()
        self.reader.groups.add(self.rule.readers)
        self.reader.credential_until = timezone.localdate() - timedelta(days=1)
        self.reader.save()
        with self.assertRaises(ValidationError):
            self.lend()
        self.reader.credential_until = timezone.localdate()
        self.reader.save()
        self.rule.pk = None
        self.rule.reference = "Outra regra"
        self.rule.save()
        self.rule.copies.add(self.copy)
        with self.assertRaises(ValidationError):
            self.lend()
        self.assertFalse(PhysicalLoan.objects.exists())

    def test_physical_and_local_share_availability(self):
        url = reverse("consultations")
        self.client.post(url, self.payload)
        with self.assertRaises(ValidationError):
            self.lend()
        self.client.post(reverse("return_copy", args=[LocalConsultation.objects.get().pk]))
        loan = self.lend()
        self.assertContains(self.client.post(url, self.payload), "indisponível")
        self.assertFalse(LocalConsultation.objects.filter(closed__isnull=True).exists())
        detail = self.portal.get(reverse("work", args=[self.work.pk]))
        self.assertContains(detail, "Emprestado")
        self.assertNotContains(detail, "LEITOR-290")
        self.assertEqual(self.portal.get(reverse("catalogue"), {"formato": "livre"}).context["page"].paginator.count, 0)
        self.assertEqual(self.client.get(reverse("management")).context["free_copies"], 0)
        self.assertContains(self.client.get(reverse("inventory"), {"estado": "emprestado"}), self.copy.inventory)
        edit = reverse("edit_related", args=["exemplar", self.copy.edition_id, self.copy.pk])
        self.assertContains(self.client.post(edit, {"state": "maintenance", "inventory": self.copy.inventory,
                                                   "location": self.copy.location_id}), "Registe a devolução")
        self.work.refresh_from_db()
        self.assertEqual(self.work.state, Work.State.PUBLISHED)
        receive(self.staff, loan.pk)
        self.assertEqual(self.client.post(url, self.payload).status_code, 302)

    def test_overdue_and_changed_rule_preserve_agreed_due_date(self):
        loan = self.lend()
        self.rule.days = 20
        self.rule.save()
        with self.assertRaises(ValidationError):
            renew(self.staff, loan.pk, loan.due)
        self.rule.days = 7
        self.rule.save()
        with patch("django.utils.timezone.localdate", return_value=loan.due + timedelta(days=1)):
            self.assertContains(self.client.get(reverse("physical_desk"), {"estado": "atrasados"}), "Em atraso")
            with self.assertRaises(ValidationError):
                renew(self.staff, loan.pk, loan.due)
        loan.refresh_from_db()
        self.assertEqual(loan.due, loan.initial_due)
        self.assertFalse(loan.renewals.exists())

    def test_database_constraint_and_audit_rollback(self):
        with patch("circulation.services.record", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.lend()
        self.assertFalse(PhysicalLoan.objects.exists())
        loan = self.lend()
        loan.pk = None
        with self.assertRaises(IntegrityError), transaction.atomic():
            loan.save(force_insert=True)


@skipUnless(connection.vendor == "postgresql", "Requer bloqueios de linha PostgreSQL")
@override_settings(PHYSICAL_LOANS_ENABLED=True)
class ConcurrentTests(Fixtures, TransactionTestCase):
    def race(self, requests):
        barrier = Barrier(2, timeout=15)

        def send(item):
            try:
                client = Client()
                client.force_login(self.staff)
                barrier.wait()
                return client.post(reverse(item[0]), item[1]).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(send, requests), [200, 302])

    def test_consultation_and_external_loan_cannot_overlap(self):
        self.race([("consultations", self.payload), ("physical_issue", self.payload)])
        self.assertEqual(LocalConsultation.objects.count() + PhysicalLoan.objects.count(), 1)
        self.assertEqual(Event.objects.filter(area="collection").count(), 1)

    def test_last_place_is_locked_across_different_works(self):
        work = Work.objects.create(title="Outra obra", language="PT", state="published")
        copy = Copy.objects.create(edition=work.editions.create(label="A"), location=self.copy.location, inventory="C-2")
        self.rule.copies.add(copy)
        self.race([("physical_issue", self.payload), ("physical_issue", {**self.payload, "inventory": "C-2"})])
        self.assertEqual(PhysicalLoan.objects.count(), 1)
