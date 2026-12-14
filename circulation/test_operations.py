from io import BytesIO
from zipfile import ZipFile
from django.test import TestCase, override_settings
from django.core import mail
from django.contrib.auth.models import Permission
from django.urls import reverse
from .tests import Fixtures
from .models import LendingRule
from .queue import notify
from .management.commands.process_circulation import deliver


class Operations(Fixtures, TestCase):
    @override_settings(PHYSICAL_LOANS_ENABLED=True)
    def test_files_and_receipt(self):
        loan = self.lend()
        for fmt in ("pdf", "xlsx"):
            response = self.client.get(reverse("circulation_report"), {"formato": fmt})
            self.assertEqual(response.status_code, 200)
            if fmt == "pdf":
                self.assertTrue(response.content.startswith(b"%PDF"))
            else:
                self.assertIn("xl/workbook.xml", ZipFile(BytesIO(response.content)).namelist())
        url = reverse("receipt", args=[loan.pk])
        self.assertEqual(self.portal.get(url).status_code, 403)
        self.assertContains(self.client.get(url), "Comprovativo de empréstimo")
        self.client.post(reverse("physical_return", args=[loan.pk]))
        self.assertContains(self.client.get(url), "Comprovativo de devolução")

    def test_policy_access_and_create(self):
        url = reverse("policies")
        self.assertEqual(self.client.get(url).status_code, 403)
        self.staff.user_permissions.add(*Permission.objects.filter(codename__in=["add_lendingrule", "change_lendingrule"]))
        self.assertEqual(self.client.get(url).status_code, 200)
        data = dict(reference="B", copies=self.copy.pk, kind=self.work.kind, location=self.copy.location_id,
                    readers=self.rule.readers_id, operators=self.rule.operators_id, max_open=2, days=5, max_renewals=1)
        self.assertEqual(self.client.post(url, data).status_code, 302)
        rule = LendingRule.objects.get(reference="B")
        self.client.post(url, {"toggle": rule.pk})
        rule.refresh_from_db()
        self.assertFalse(rule.enabled)

    @override_settings(CIRCULATION_EMAIL_ENABLED=True, CIRCULATION_NOTICES_ENABLED=True)
    def test_private_email_once(self):
        from learning.models import Preferences
        Preferences.objects.create(user=self.reader, mail=True)
        self.reader.verified_email = "reader@example.invalid"
        self.reader.save()
        notify(self.reader.pk, "t", "privado")
        deliver()
        deliver()
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("privado", mail.outbox[0].body)
        self.assertContains(self.portal.get(reverse("library")), "Avisos por ler")
