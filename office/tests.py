from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from audit.models import Event
from catalog.test_availability import reader, editor, make_copy
from catalog.models import AcademicUnit
from circulation.models import Notice
from documents.models import Document, Version
from .models import Operation, track
from .news import dispatch
from .views import report


class OfficeTests(TestCase):
    def setUp(self):
        self.user = reader("FS7")
        self.staff = editor("operator")
        self.unit = AcademicUnit.objects.create(level="faculty",name="=FC")
        self.copy = make_copy()
        self.url = reverse("office")

    def test_access(self):
        self.assertEqual(self.client.get(self.url).status_code,302)
        self.client.force_login(self.user)
        for fmt in ["csv","pdf",""]:
            self.assertEqual(self.client.get(self.url,{"format":fmt}).status_code,403)
        self.assertEqual(self.client.post(self.url,{}).status_code,403)

    def test_report(self):
        self.client.force_login(self.staff)
        self.unit.works.add(self.copy.edition.work)
        version = Version.objects.create(document=Document.objects.create(edition=self.copy.edition))
        for field in ["opens","opens","requests","downloads"]:
            track(self.user,version,field)
        today = timezone.localdate()
        groups = report(today,today)
        self.assertEqual(dict(groups[1][1])["Utilizadores digitais únicos"],1)
        self.assertEqual(groups[3][1],[("=FC",2)])
        self.assertContains(self.client.get(self.url),"Indicadores e operações")
        self.assertContains(self.client.get(self.url,{"format":"csv"}),"'=FC")
        self.assertTrue(self.client.get(self.url,{"format":"pdf"}).content.startswith(b"%PDF"))
        self.assertContains(self.client.get(self.url,{"start":"2025-01-01","end":"2024-01-01"}),"366 dias")

    def test_register(self):
        self.client.force_login(self.staff)
        data = dict(kind="inventory", unit=self.unit.pk, title="Verificação", amount=0,notes="Intacto")
        self.assertContains(self.client.post(self.url,data),"Indique o exemplar")
        for kind in ["care","inventory","purchase","gift"]:
            self.assertEqual(self.client.post(self.url,dict(data,kind=kind,inventory="INV-1")).status_code,302)
        op = Operation.objects.get(kind="inventory")
        close = dict(close=op.pk,state="done")
        self.assertEqual(self.client.post(self.url,close).status_code,302)
        self.assertEqual(self.client.post(self.url,close).status_code,404)
        self.assertEqual(Event.objects.filter(area="office").count(),5)

    @override_settings(CIRCULATION_NOTICES_ENABLED=True)
    def test_once(self):
        dispatch()
        dispatch()
        self.assertEqual(Notice.objects.filter(recipient=self.user).count(),1)
