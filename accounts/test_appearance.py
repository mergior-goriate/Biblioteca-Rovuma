from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from catalog.test_availability import reader
from .models import ProfileAppearance


def picture():
    buffer = BytesIO()
    Image.new("RGB", (400, 240), "blue").save(buffer, "PNG")
    return SimpleUploadedFile("portrait.png", buffer.getvalue(), "image/png")


class AppearanceTests(TestCase):
    def setUp(self):
        self.user = reader("ST01")
        self.client.force_login(self.user)
        self.url = reverse("profile")
        self.photo = reverse("profile_photo")

    def test_photo_and_name_are_private(self):
        official = self.user.get_full_name()
        self.assertRedirects(self.client.post(self.url, {
            "display_name": "Ana Maria", "photo": picture(), "username": "changed",
        }), self.url)
        self.assertContains(self.client.get(self.url), "Ana Maria")
        response = self.client.get(self.photo)
        self.assertIn("no-store", response["Cache-Control"])
        with Image.open(BytesIO(response.content)) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (320, 320)))
        self.user.refresh_from_db()
        self.assertEqual(self.user.get_full_name(), official)
        self.assertNotEqual(self.user.username, "changed")
        self.assertEqual(Client().get(self.photo).status_code, 302)
        self.client.force_login(reader("ST02"))
        self.assertEqual(self.client.get(self.photo, {"user": self.user.pk}).status_code, 404)
        self.assertNotContains(self.client.get(self.url), "Ana Maria")

    def test_header_follows_student_profile(self):
        portal = reverse("portal")
        self.assertContains(self.client.get(portal), 'class="student-initial"')
        self.assertContains(self.client.get(portal), 'aria-label="Abrir perfil"')
        self.client.post(self.url, {"display_name": "Ana Maria", "photo": picture()})
        page = self.client.get(portal)
        self.assertContains(page, 'aria-label="Abrir perfil"')
        self.assertNotContains(page, "Ana Maria")
        self.assertContains(page, f'src="{self.photo}"')
        self.client.force_login(reader("ST03"))
        other = self.client.get(portal)
        self.assertNotContains(other, "Ana Maria")
        self.assertNotContains(other, f'src="{self.photo}"')

    def test_invalid_upload_and_removal(self):
        self.client.post(self.url, {"display_name": "Ana", "photo": picture()})
        for upload in (SimpleUploadedFile("fake.jpg", b"invalid"), SimpleUploadedFile("big.png", b"x"*5242881)):
            response = self.client.post(self.url, {"display_name": "B", "photo": upload})
            self.assertTrue(response.context["profile_form"].errors)
        self.assertEqual(ProfileAppearance.objects.get(user=self.user).display_name, "Ana")
        self.client.post(self.url, {"display_name": "Maria"})
        self.assertEqual(self.client.get(self.photo).status_code, 200)
        self.client.post(self.url, {"remove_photo": "on", "display_name": ""})
        self.assertEqual(self.client.get(self.photo).status_code, 404)
        self.assertEqual(self.client.get(self.url).context["display_name"],
                         self.user.get_full_name() or "Estudante")
