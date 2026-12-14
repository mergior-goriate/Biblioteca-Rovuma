from django.test import Client, TestCase
from django.urls import reverse
from accounts.roles import ensure_role
from catalog.models import AcademicUnit
from catalog.test_availability import reader, editor
from lab.models import SearchHistory
from .models import Enrollment, Course, Module, Lesson, Question, Certificate, Completion, Preferences


class CourseTests(TestCase):
    def setUp(self):
        self.student = reader("LEARN-01")
        self.teacher = editor("teacher")
        self.teacher.groups.add(ensure_role("instrutor"))
        self.admin = editor("coordinator")
        self.admin.groups.add(ensure_role("coordenador_cursos"))
        self.department = AcademicUnit.objects.create(level="department", name="Ciências")
        self.subject = AcademicUnit.objects.create(level="subject", name="Biologia")
        self.course = Course.objects.create(title="Ecologia", introduction="Introdução", faculty="FC",
            department=self.department, subject=self.subject, level="Licenciatura", category="online")
        self.course.instructors.add(self.teacher)
        self.module = Module.objects.create(course=self.course, title="Módulo 1")
        self.lesson = Lesson.objects.create(module=self.module, title="Ambiente", body="Notas", kind="Questionário", rights="Teste")
        self.q = Question.objects.create(lesson=self.lesson, prompt="Qual?", a="A", b="B", answer="b")
        self.desk, self.tutor = Client(), Client()
        self.desk.force_login(self.admin)
        self.client.force_login(self.student)
        self.tutor.force_login(self.teacher)
        self.manage = reverse("manage_course", args=[self.course.pk])
        self.join = reverse("join_course", args=[self.course.pk])
        self.learn = reverse("lesson", args=[self.lesson.pk])

    def enroll(self):
        self.assertEqual(self.desk.post(self.manage, {"action":"publish"}).status_code, 302)
        for _ in range(2):
            self.assertEqual(self.client.post(self.join).status_code, 302)
        return Enrollment.objects.get()

    def test_catalogue_and_scope(self):
        self.assertEqual(Client().get(self.join).status_code, 302)
        self.assertNotContains(self.client.get(reverse("courses")), self.course.title)
        self.assertEqual(self.client.post(self.join).status_code, 404)
        self.assertEqual(self.client.get(self.manage).status_code, 403)
        self.assertEqual(self.tutor.post(self.manage, {"action":"publish"}).status_code, 403)
        self.assertEqual(self.desk.get(self.manage).status_code, 200)
        self.assertContains(self.tutor.get(self.manage), "Editar programa")
        self.assertEqual(self.tutor.post(self.manage, {"action":"module", "target":self.module.pk, "title":"Nova", "position":2}).status_code, 302)
        self.assertTrue(Module.objects.filter(title="Nova").exists())
        self.course.instructors.clear()
        self.assertEqual(self.tutor.get(self.manage).status_code, 403)

    def test_progress_and_authorization(self):
        self.assertEqual(self.client.get(self.learn).status_code, 403)
        item = self.enroll()
        participant = reverse("participant", args=[self.course.pk, item.pk])
        self.assertContains(self.client.get(self.learn), "Qual?")
        self.assertEqual(self.client.post(self.learn).status_code, 400)
        key = "q" + str(self.q.pk)
        self.client.post(self.learn, {key:"a"})
        self.assertFalse(item.finished())
        self.assertEqual(self.desk.post(participant, {"action":"issue"}).status_code, 403)
        self.admin.groups.add(ensure_role("certificacao"))
        self.desk.post(self.manage, {"action":"approval", "approval":"D-TESTE"})
        self.assertEqual(self.desk.post(participant, {"action":"issue"}).status_code, 403)
        self.client.post(self.learn, {key:"b"})
        self.client.post(self.learn, {key:"a"})
        self.assertTrue(item.finished())
        self.assertEqual(Completion.objects.get().attempts, 2)
        self.assertFalse(Certificate.objects.exists())
        for _ in range(2):
            self.assertEqual(self.desk.post(participant, {"action":"issue"}).status_code, 302)
        cert = Certificate.objects.get()
        url = reverse("certificate", args=[cert.pk])
        self.assertTrue(self.client.get(url).content.startswith(b"%PDF"))
        self.assertEqual(self.tutor.get(url).status_code, 403)
        self.desk.post(participant, {"action":"revoke"})
        self.assertEqual(self.client.get(url).status_code, 404)
        self.desk.post(participant, {"action":"toggle"})
        self.assertEqual(self.client.get(self.learn).status_code, 403)
        self.assertEqual(self.tutor.post(self.manage, {"action":"module"}).status_code, 403)

    def test_dashboard_privacy(self):
        self.enroll()
        url = reverse("dashboard")
        self.assertContains(self.client.get(url), self.course.title)
        self.assertEqual(self.client.post(url, {"zoom":"1.25"}).status_code, 302)
        self.client.get(reverse("discover"), {"q":"Teste","remember":"on"})
        self.assertFalse(SearchHistory.objects.exists())
        self.assertFalse(Preferences.objects.get().mail)
        self.assertEqual(Preferences.objects.get().zoom, "1.25")

    def test_manage_content(self):
        data = dict(title="Investigação", faculty="Ciências", introduction="Ler", level="Mestrado",
                    instructors=self.teacher.pk, department=self.department.pk, subject=self.subject.pk, category="online")
        self.assertEqual(self.desk.post(reverse("new_course"), data).status_code, 302)
        item = Course.objects.get(title=data["title"])
        url = reverse("manage_course", args=[item.pk])
        response = self.tutor.post(url, {"action":"lesson","module":self.module.pk,"title":"Segunda",
            "kind":"Aula","body":"Introdução","rights":"Teste","position":1})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Lesson.objects.filter(title="Segunda").exists())
