from django.test import TestCase
from django.urls import reverse
from catalog.test_availability import reader


class PortalInfoTests(TestCase):
    def test_topics(self):
        url = reverse("portal_info", args=["sobre"])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(reader("INF01"))
        for topic in ("sobre", "documentacao", "suporte", "blog", "termos",
                      "privacidade", "cookies", "configuracoes"):
            target = reverse("portal_info", args=[topic])
            response = self.client.get(target)
            self.assertContains(response, f'href="{target}"')
            self.assertContains(response, f'<h1>{response.context["title"]}</h1>')
        self.assertContains(response, 'id="remember-theme"')
        self.assertEqual(self.client.get(reverse("portal_info", args=["outra"])).status_code, 404)
