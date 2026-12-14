from django.test import TestCase, override_settings
from django.urls import reverse
from accounts.models import User
from accounts.roles import ensure_role


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LoginAreas(TestCase):
    def setUp(self):
        self.data = {"username": "00255", "password": "Exemplo local 582!"}
        self.person = User.objects.create_user(**self.data, institutional_number="00255")

    def test_management_wins_even_with_number(self):
        for role in ("administrador", "bibliotecario", "correccao"):
            self.person.groups.set([ensure_role(role)])
            for route in ("login", "academic_login"):
                response = self.client.post(reverse(route), dict(self.data, next=reverse("management")))
                self.assertTrue(response.context["form"].non_field_errors())
                self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post(reverse("management_login"), dict(self.data,next="/portal/")),
                             reverse("management"), fetch_redirect_response=False)
        page = self.client.get(reverse("login"))
        self.assertNotContains(page,"/gestao-biblioteca/")
        self.assertContains(page,"Terminar sessão")

    def test_staff_flags(self):
        for flag in ("is_staff","is_superuser"):
            User.objects.filter(pk=self.person.pk).update(is_staff=False,is_superuser=False)
            User.objects.filter(pk=self.person.pk).update(**{flag:True})
            self.client.post(reverse("login"), self.data)
            self.assertNotIn("_auth_user_id", self.client.session)

    def test_portal_and_role_change(self):
        page = self.client.get(reverse("login"), {"next":reverse("management")})
        self.assertNotContains(page, "/gestao-biblioteca/")
        self.assertRedirects(self.client.post(reverse("login"),dict(self.data,next=reverse("management"))),
                             reverse("portal"),fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("management")).status_code,403)
        self.person.groups.add(ensure_role("administrador"))
        self.assertRedirects(self.client.get(reverse("management")),reverse("management_login"))
        self.assertNotIn("_auth_user_id",self.client.session)

    def test_academic_route(self):
        self.person.institutional_number = None
        self.person.save()
        self.person.groups.add(ensure_role("docente"))
        self.client.post(reverse("login"),self.data)
        self.assertNotIn("_auth_user_id",self.client.session)
        self.assertRedirects(self.client.post(reverse("academic_login"),self.data),reverse("portal"))
        self.assertEqual(self.client.get(reverse("management")).status_code,403)
