from hashlib import sha256
from io import StringIO
from unittest.mock import patch
from urllib.parse import urlsplit

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from audit.models import Event


@override_settings(ALLOWED_HOSTS=["biblioteca.example.invalid", "testserver"],
                   PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class StaffInvitationTests(TestCase):
    def invite(self, username="bibliotecario.ensaio", **options):
        stdout = StringIO()
        defaults = {"url_base": "https://biblioteca.example.invalid", "responsavel": "Operador de ensaio",
                    "referencia": "Registo fictício de validação"}
        call_command("invite_staff", username, "bibliotecario", stdout=stdout, **(defaults | options))
        return urlsplit(stdout.getvalue().strip()).path

    def test_individual_invitation_activates_and_grants_only_library_role(self):
        link = self.invite()
        account = User.objects.get(username="bibliotecario.ensaio")
        self.assertFalse(account.is_active)
        self.assertFalse(account.has_usable_password())
        self.assertFalse(account.is_superuser)
        self.assertFalse(account.is_staff)
        self.assertIsNone(account.institutional_number)
        token = link.strip("/").rsplit("/", 1)[-1]
        self.assertEqual(account.activation_token_hash, sha256(token.encode()).hexdigest())
        self.assertNotIn(token, str(Event.objects.get(reference=str(account.pk)).details))
        self.assertContains(self.client.post(link, {"new_password1": "curta", "new_password2": "curta"}),
                            "8 car", html=False)
        password = "Frase de ensaio comprida e individual 154!"
        self.assertRedirects(self.client.post(link, {"new_password1": password, "new_password2": password}), reverse("management_login"))
        self.assertEqual(self.client.get(link).status_code, 404)
        credentials = {"username": account.username, "password": password}
        self.assertEqual(self.client.post(reverse("login"), credentials).status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("management_login"), credentials),
                             reverse("management"), fetch_redirect_response=False)
        self.assertContains(self.client.get(reverse("management")), "Painel administrativo")
        self.assertEqual(self.client.get(reverse("management")).status_code, 200)

    def test_reissue_invalidates_old_link_and_preserves_account(self):
        first = self.invite()
        latest = self.invite(reemitir=True)
        self.assertNotEqual(first, latest)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(self.client.get(first).status_code, 404)
        self.assertContains(self.client.get(latest), "Activar conta")

    def test_cannot_invite_existing_account_or_use_an_unconfigured_host(self):
        User.objects.create_user(username="existente")
        with self.assertRaises(CommandError):
            self.invite(username="existente")
        with self.assertRaises(CommandError):
            self.invite(username="existente", reemitir=True)
        with self.assertRaises(CommandError):
            self.invite(url_base="https://outra-biblioteca.example.invalid")
        self.assertFalse(User.objects.get(username="existente").groups.exists())


    @override_settings(SECURE_REFERRER_POLICY="strict-origin", CSRF_COOKIE_SECURE=True)
    def test_invitation_form_accepts_https_same_origin_referer_without_token_path(self):
        link = self.invite()
        client = Client(enforce_csrf_checks=True)
        response = client.get(link, secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Referrer-Policy"], "strict-origin")
        self.assertTrue(response.cookies["csrftoken"]["secure"])
        password = "Frase de activação apenas de ensaio 154!"
        values = {"new_password1": password, "new_password2": password}
        failure = client.post(link, values, secure=True, HTTP_REFERER="https://testserver/")
        self.assertContains(failure, "Reabrir o formulário", status_code=403)
        values["csrfmiddlewaretoken"] = response.cookies["csrftoken"].value
        self.assertEqual(client.post(link, values, secure=True, HTTP_ORIGIN="https://outro.example.invalid").status_code, 403)
        self.assertRedirects(client.post(link, values, secure=True, HTTP_REFERER="https://testserver/"),
                             reverse("management_login"), fetch_redirect_response=False)
        self.assertEqual(client.get(link, secure=True).status_code, 404)


class CredentialRenewalTests(TestCase):
    def setUp(self):
        from datetime import timedelta
        from django.contrib.auth.models import Permission
        from django.utils import timezone
        self.today = timezone.localdate()
        self.expiry = self.today + timedelta(days=90)
        self.student = User.objects.create_user(username="000125", institutional_number="000125",
            credential_until=self.today - timedelta(days=1))
        self.staff = User.objects.create_user(username="bibliotecario-renovacao")
        self.staff.user_permissions.add(Permission.objects.get(
            content_type__app_label="accounts", codename="manage_credential"))
        self.url = reverse("credential", args=[self.student.pk])
        self.values = {"action": "renew", "validity": self.expiry.isoformat(), "reason": "Confirmação fictícia da Universidade", "confirmed": "on"}

    def test_authorized_renewal_restores_access_and_audits(self):
        student_client = Client()
        student_client.force_login(self.student)
        self.assertContains(student_client.get(reverse("portal")), "O credenciamento terminou")
        self.assertEqual(student_client.get(reverse("catalogue")).status_code, 403)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(self.url), "Renovar credenciamento")
        self.assertRedirects(self.client.post(self.url, self.values), self.url)
        self.student.refresh_from_db()
        self.assertEqual(self.student.credential_until, self.expiry)
        self.assertEqual(self.student.state, User.State.ACTIVE)
        self.assertTrue(self.student.is_active)
        self.assertFalse(self.student.user_permissions.exists())
        self.assertFalse(self.student.groups.exists())
        event = Event.objects.get(action="Renovou credenciamento", reference=str(self.student.pk))
        self.assertEqual(event.actor, self.staff)
        self.assertEqual(event.details["new_validity"], self.expiry.isoformat())
        self.assertEqual(student_client.get(reverse("catalogue")).status_code, 200)

    def test_student_cannot_renew_own_credential(self):
        original = self.student.credential_until
        self.client.force_login(self.student)
        self.assertEqual(self.client.post(self.url, self.values).status_code, 403)
        self.student.refresh_from_db()
        self.assertEqual(self.student.credential_until, original)

    def test_requires_confirmation_reason_and_valid_future_date(self):
        self.client.force_login(self.staff)
        original = self.student.credential_until
        for overrides in ({"confirmed": ""}, {"reason": ""}, {"validity": original.isoformat()}, {"validity": "invalid"}):
            with self.subTest(overrides=overrides):
                response = self.client.post(self.url, self.values | overrides)
                self.assertEqual(response.status_code, 200)
                self.student.refresh_from_db()
                self.assertEqual(self.student.credential_until, original)
        self.assertFalse(Event.objects.filter(action="Renovou credenciamento").exists())

    def test_renewal_does_not_reactivate_suspended_or_pending_accounts(self):
        self.client.force_login(self.staff)
        original = self.student.credential_until
        for state, active in ((User.State.SUSPENDED, True), (User.State.PENDING, False)):
            self.student.state = state
            self.student.is_active = active
            self.student.save(update_fields=["state", "is_active"])
            self.assertEqual(self.client.post(self.url, self.values).status_code, 200)
            self.student.refresh_from_db()
            self.assertEqual(self.student.credential_until, original)
            self.assertEqual(self.student.state, state)
            self.assertEqual(self.student.is_active, active)

    def test_missing_validity_is_explained(self):
        self.student.credential_until = None
        self.student.save(update_fields=["credential_until"])
        self.client.force_login(self.student)
        self.assertContains(self.client.get(reverse("portal")), "ainda não foi definida")


class SeparateLoginTests(TestCase):
    def test_student_login_omits_administration_link(self):
        response = self.client.get(reverse("login"))
        self.assertNotContains(response, reverse("management_login"))
        self.assertContains(self.client.get(reverse("management_login")), "Acesso administrativo")

    def test_access_headers_and_recovery_links(self):
        from catalog.test_availability import reader
        self.client.force_login(reader("AC401"))
        page = self.client.get(reverse("management_login"))
        self.assertNotContains(page, reverse("catalogue"))
        self.assertNotContains(page, reverse("library"))
        self.assertContains(page, reverse("password_reset") + "?area=gestao")
        reset = self.client.get(reverse("password_reset"), {"area": "gestao"})
        self.assertContains(reset, reverse("management_login"))
        self.assertNotContains(self.client.get(reverse("password_reset")), reverse("management_login"))

    def test_student_credentials_cannot_open_administrative_session(self):
        from django.utils import timezone

        account = User.objects.create_user(
            username="000405", password="palavra-passe de ensaio",
            institutional_number="000405", credential_until=timezone.localdate(),
        )
        response = self.client.post(reverse("management_login"), {
            "username": account.username, "password": "palavra-passe de ensaio",
        })
        self.assertContains(response, "Acesso administrativo")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_authenticated_portal_response_is_private_and_not_stored(self):
        account = User.objects.create_user(username="000406")
        self.client.force_login(account)
        response = self.client.get(reverse("portal"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("private", response.headers["Cache-Control"])
        self.assertIn("no-store", response.headers["Cache-Control"])

    def test_management_logout_returns_to_management_login(self):
        from django.contrib.auth.models import Permission

        account = User.objects.create_user(username="staff-logout")
        account.user_permissions.add(Permission.objects.get(codename="manage_credential"))
        self.client.force_login(account)
        target = reverse("management_logout")
        self.assertContains(self.client.get(reverse("management")), f'action="{target}"')
        self.assertEqual(self.client.get(target).status_code, 405)
        self.assertRedirects(self.client.post(target), reverse("management_login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_portal_logout_returns_to_student_login(self):
        account = User.objects.create_user(username="student-logout")
        self.client.force_login(account)
        target = reverse("logout")
        self.assertContains(self.client.get(reverse("portal")), f'action="{target}"')
        self.assertRedirects(self.client.post(target), reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)


class StudentRegistrationTests(TestCase):
    def test_self_registration_requires_institutional_approval(self):
        from django.contrib.auth.models import Permission
        from django.utils import timezone

        route = reverse("register_student")
        self.assertContains(self.client.get(reverse("login")), route)
        self.assertNotContains(self.client.get(reverse("management_login")), route)
        self.assertEqual(self.client.post(route, {"number": "000412"}).status_code, 200)
        self.assertFalse(User.objects.filter(institutional_number="000412").exists())
        for email in ("estudante@example.test", "outro@example.test"):
            self.assertRedirects(self.client.post(route, {"number": "000412", "email": email}), reverse("login"))
        account = User.objects.get(institutional_number="000412")
        self.assertEqual(account.email, "estudante@example.test")
        self.assertEqual(account.verified_email, "")
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(account.is_active)
        self.assertFalse(account.has_usable_password())
        self.assertIsNone(account.credential_until)
        self.assertFalse(account.user_permissions.exists())
        staff = User.objects.create_user(username="registration-review")
        staff.user_permissions.add(Permission.objects.get(codename="manage_credential"))
        reviewer = Client()
        reviewer.force_login(staff)
        credential = reverse("credential", args=[account.pk])
        self.assertContains(reviewer.get(credential), account.email)
        self.assertContains(reviewer.post(credential, {"action": "activate", "reason": "Matrícula verificada"}), "Este campo")
        account.refresh_from_db()
        self.assertFalse(account.activation_token_hash)
        approval = {
            "action": "activate", "reason": "Matrícula verificada",
            "confirmed": "on", "validity": timezone.localdate().isoformat(),
        }
        with patch("accounts.views.send_mail", side_effect=OSError), self.captureOnCommitCallbacks(execute=True):
            response = reviewer.post(credential, approval)
        self.assertRedirects(response, credential)
        self.assertEqual(len(mail.outbox), 0)
        with self.captureOnCommitCallbacks(execute=True):
            response = reviewer.post(credential, approval)
        self.assertRedirects(response, credential)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["estudante@example.test"])
        activation = urlsplit(mail.outbox[0].body.splitlines()[2]).path
        password = "Palavra-passe de teste individual 158!"
        self.assertRedirects(self.client.post(activation, {
            "new_password1": password, "new_password2": password,
        }), reverse("login"))
        self.assertRedirects(self.client.post(reverse("login"), {
            "username": account.username, "password": password,
        }), reverse("portal"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("management")).status_code, 403)
