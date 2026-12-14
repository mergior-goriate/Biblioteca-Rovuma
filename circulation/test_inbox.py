from unittest.mock import patch

from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .management.commands.process_circulation import deliver
from .models import Notice
from .queue import notice_created, notify
from .tests import Fixtures


@override_settings(CIRCULATION_NOTICES_ENABLED=True, CIRCULATION_EMAIL_ENABLED=True)
class InboxTests(Fixtures, TestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("inbox")
        self.desk = reverse("management_inbox")
        notify(self.reader.pk, "loan:1:opened", "Aviso individual")
        notify(self.staff.pk, "invite:1", "Convite reservado")

    def test_scope(self):
        self.assertEqual(Client().get(self.url).status_code, 302)
        self.assertTrue(Client().get(self.desk).url.startswith(reverse("management_login")))
        self.assertEqual(self.portal.get(self.desk).status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertContains(self.client.get(self.desk), "Convite reservado")
        self.assertNotContains(self.portal.get(self.url), "Convite reservado")
        other = Notice.objects.get(recipient=self.staff)
        self.assertEqual(self.portal.post(self.url, {"action": "read", "notice": other.pk}).status_code, 404)
        self.portal.post(self.url, {"action": "all"})
        self.assertEqual(Notice.objects.filter(read_at=None).get(), other)

    def test_read_and_deduplicate(self):
        row = Notice.objects.get(recipient=self.reader)
        self.assertContains(self.portal.get(self.url), "Avisos por ler · 1")
        self.portal.post(self.url, {"action": "read", "notice": row.pk})
        notify(self.reader.pk, row.event_key, row.text)
        self.assertNotContains(self.portal.get(self.url, {"filter": "unread"}), row.text)
        self.assertContains(self.portal.get(self.url), row.text, count=1)

    def test_consent_and_delivery(self):
        self.reader.verified_email = "reader@example.invalid"
        self.reader.save()
        deliver()
        self.assertFalse(mail.outbox)
        self.portal.post(self.url, {"action": "preferences", "news": "on", "mail": "on"})
        self.assertTrue(self.reader.preferences.news)
        notify(self.reader.pk, "credential:1", "Privado")
        deliver()
        deliver()
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("Privado", mail.outbox[0].body)
        notify(self.reader.pk, "credential:2", "Privado")
        self.portal.post(self.url, {"action": "preferences"})
        deliver()
        self.assertEqual(len(mail.outbox), 1)

    def test_extension_after_commit(self):
        with patch.object(notice_created, "send_robust") as send:
            with self.captureOnCommitCallbacks(execute=True):
                for _ in range(2):
                    notify(self.reader.pk, "account:2", "Alteração")
                send.assert_not_called()
            send.assert_called_once()

    def test_disabled(self):
        with self.settings(CIRCULATION_NOTICES_ENABLED=False):
            notify(self.reader.pk, "account:3", "Inactivo")
            self.assertFalse(Notice.objects.filter(event_key="account:3").exists())
