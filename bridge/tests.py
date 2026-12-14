from datetime import timedelta
from io import StringIO
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs
from xml.etree.ElementTree import fromstring

from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from catalog.models import Work
from catalog.test_availability import reader, make_copy
from .models import ApiKey


class BridgeTests(TestCase):
    def setUp(self):
        self.reader = reader("API-8")
        self.work = make_copy().edition.work
        self.url = reverse("api_works")

    def test_page(self):
        self.assertEqual(self.client.get(self.url).status_code,401)
        self.assertContains(self.client.get(reverse("api_guide")), "Dublin Core")
        self.assertIn(self.url,self.client.get(reverse("api_schema")).json()["paths"])
        self.client.force_login(self.reader)
        draft = Work.objects.create(title="Oculta")
        other = Work.objects.create(title="Biologia",state="published")
        first = self.client.get(self.url,{"limit":1})
        self.assertEqual(first.json()["next"],self.work.pk)
        self.assertIn("no-store",first["Cache-Control"])
        last = self.client.get(self.url,{"after":self.work.pk}).json()
        self.assertEqual([w["id"] for w in last["results"]],[other.pk])
        self.assertIsNone(last["next"])
        self.assertEqual(self.client.get(reverse("api_work",args=[draft.pk])).status_code,404)
        self.assertEqual(self.client.get(self.url,{"limit":51}).status_code,400)
        xml = fromstring(self.client.get(self.url,{"q":"Atlas","format":"dc"}).content)
        self.assertEqual(xml.find(".//{http://purl.org/dc/elements/1.1/}title").text,"Atlas")
        with patch("bridge.api.admit",return_value=False):
            self.assertEqual(self.client.get(self.url).status_code,429)

    def test_key(self):
        out = StringIO()
        call_command("api_key",self.reader.username,stdout=out)
        auth = {"HTTP_AUTHORIZATION":"Bearer "+out.getvalue().strip()}
        self.assertEqual(self.client.get(self.url,**auth).status_code,200)
        self.reader.state = "suspended"
        self.reader.save()
        self.assertEqual(self.client.get(self.url,**auth).status_code,403)
        call_command("api_key",self.reader.username,revoke=True)
        self.assertEqual(self.client.get(self.url,**auth).status_code,401)
        self.assertFalse(ApiKey.objects.exists())

    def test_disabled(self):
        with override_settings(INSTITUTION_ENABLED=False):
            self.assertEqual(self.client.post(reverse("institution_start")).status_code,404)

    @override_settings(INSTITUTION_ENABLED=True,INSTITUTION=dict(AUTHORIZE="https://id.invalid/auth",
        TOKEN="https://id.invalid/token",PROFILE="https://id.invalid/profile",CLIENT="test",SECRET="mock",
        SCOPE="profile", CALLBACK="https://lib.invalid/institucional/retorno/"))
    @patch("bridge.identity.exchange")
    def test_login(self, exchange):
        start, callback = reverse("institution_start"),reverse("institution_callback")
        self.assertEqual(Client(enforce_csrf_checks=True).post(start).status_code,403)
        account = User.objects.create(username="fc",institutional_number="007",identity_subject="007",identity_source="institutional")
        def begin():
            result = self.client.post(start)
            params = parse_qs(urlsplit(result.url).query)
            self.assertEqual(params["code_challenge_method"],["S256"])
            return {"state":params["state"][0],"code":"example"}
        self.assertEqual(self.client.get(callback,dict(begin(),state="invalid")).status_code,400)
        exchange.assert_not_called()
        exchange.return_value = "unknown"
        self.assertEqual(self.client.get(callback,begin()).status_code,403)
        exchange.return_value = "007"
        data = begin()
        self.assertEqual(self.client.get(callback,data).status_code,302)
        self.assertEqual(self.client.session["_auth_user_id"],str(account.pk))
        self.assertEqual(self.client.get(callback,data).status_code,400)
        self.client.logout()
        account.is_staff = True
        account.save()
        self.assertEqual(self.client.get(callback,begin()).status_code,403)
        self.assertNotIn("_auth_user_id",self.client.session)
        account.is_staff = False
        account.state = "suspended"
        account.save()
        self.assertEqual(self.client.get(callback,begin()).status_code,403)

    @patch("bridge.identity.build_opener")
    def test_profile_exchange(self, build):
        from unittest.mock import MagicMock
        from bridge.identity import exchange
        def response(body):
            result = MagicMock()
            result.__enter__.return_value.status = 200
            result.__enter__.return_value.read.return_value = body
            return result
        opener = build.return_value
        opener.open.side_effect = [response(b'{"access_token":"sample","token_type":"Bearer"}'),
                                   response(b'{"sub":"007"}')]
        cfg = dict(CLIENT="test",SECRET="example",CALLBACK="https://lib.invalid/return",
                   TOKEN="https://id.invalid/token",PROFILE="https://id.invalid/profile")
        self.assertEqual(exchange(cfg,"test-code","proof"),"007")
        first, second = [call.args[0] for call in opener.open.call_args_list]
        self.assertIn(b"code_verifier=proof",first.data)
        self.assertEqual(second.get_header("Authorization"),"Bearer sample")
        opener.open.side_effect = [response(b'{}')]
        with self.assertRaises(KeyError):
            exchange(cfg,"test-code","proof")

    def test_retention(self):
        ApiKey.objects.create(owner=self.reader,session_version=0,digest="test",
                              expires=timezone.now()-timedelta(days=1))
        call_command("retention",stdout=StringIO())
        self.assertTrue(ApiKey.objects.exists())
        call_command("retention",apply=True,stdout=StringIO())
        self.assertFalse(ApiKey.objects.exists())
