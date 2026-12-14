import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Preferences(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="preferences", on_delete=models.CASCADE)
    zoom = models.CharField("Ampliação inicial do leitor", max_length=5, default="fit",
                            choices=[("fit", "Ajustar à largura"), ("1", "100%"), ("1.25", "125%"), ("1.5", "150%")])
    news = models.BooleanField("Receber novidades académicas no portal", default=False)
    mail = models.BooleanField("Receber avisos da biblioteca por correio quando o serviço estiver activo", default=False)
    history = models.BooleanField("Permitir guardar pesquisas quando eu seleccionar essa opção", default=True)
    recommendations = models.BooleanField("Usar os temas dos meus cursos para sugerir leituras", default=False)


class Course(models.Model):
    title = models.CharField("Nome do curso", max_length=220)
    introduction = models.TextField("Apresentação e objectivos", max_length=5000)
    category = models.CharField("Categoria", max_length=15, choices=[("online", "Curso online"), ("training", "Formação académica")])
    faculty = models.CharField("Faculdade", max_length=180)
    department = models.ForeignKey("catalog.AcademicUnit", verbose_name="Departamento", on_delete=models.PROTECT,
                                   limit_choices_to={"level": "department"}, related_name="courses")
    subject = models.ForeignKey("catalog.AcademicUnit", verbose_name="Disciplina", on_delete=models.PROTECT,
                                limit_choices_to={"level": "subject"}, related_name="subject_courses")
    level = models.CharField("Nível académico", max_length=100)
    instructors = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="teaching", verbose_name="Instrutores")
    published = models.BooleanField(default=False)
    approval = models.CharField("Referência da autorização para certificados", max_length=200, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [("coordinate", "Coordenar cursos e participantes"), ("teach", "Leccionar cursos atribuídos"),
                       ("certify", "Autorizar, emitir e revogar certificados")]

    def __str__(self):
        return self.title


class Module(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField("Módulo", max_length=200)
    position = models.PositiveSmallIntegerField("Ordem", default=1)

    class Meta:
        ordering = ("position", "pk")

    def __str__(self):
        return self.title


class Lesson(models.Model):
    TYPES = [(v, v) for v in ("Aula", "Manual", "Apostila", "Guia de estudo", "Apresentação",
                              "Vídeo educativo", "Áudio", "Podcast", "Questionário", "Exercício", "Recurso educativo aberto")]
    module = models.ForeignKey(Module, verbose_name="Módulo", related_name="lessons", on_delete=models.CASCADE)
    position = models.PositiveSmallIntegerField("Ordem", default=1)
    title = models.CharField("Título", max_length=240)
    kind = models.CharField("Tipo de recurso", choices=TYPES, max_length=40)
    body = models.TextField("Conteúdo, transcrição ou enunciado", max_length=30000)
    media = models.URLField("Ligação HTTPS ao recurso autorizado", max_length=1000, blank=True)
    rights = models.CharField("Licença ou autorização do recurso", max_length=250)
    material = models.ForeignKey("documents.Version", verbose_name="Material descarregável do catálogo",
                                 on_delete=models.PROTECT, null=True, blank=True)

    class Meta:
        ordering = ("position", "pk")

    def __str__(self):
        return self.title


class Question(models.Model):
    lesson = models.ForeignKey(Lesson, related_name="questions", on_delete=models.CASCADE, verbose_name="Aula")
    prompt = models.CharField("Pergunta", max_length=500)
    a = models.CharField("Opção A", max_length=300)
    b = models.CharField("Opção B", max_length=300)
    c = models.CharField("Opção C", max_length=300, blank=True)
    answer = models.CharField("Resposta correcta", max_length=1, choices=[("a", "A"), ("b", "B"), ("c", "C")])

    def options(self):
        return [(key, getattr(self, key)) for key in "abc" if getattr(self, key)]


class Enrollment(models.Model):
    learner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="enrollments")
    started = models.DateTimeField(auto_now_add=True)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["learner", "course"], name="learning_single_enrollment")]

    def finished(self):
        total = Lesson.objects.filter(module__course=self.course).count()
        return total > 0 and self.progress.filter(lesson__module__course=self.course, passed=True).count() == total


class Completion(models.Model):
    enrollment = models.ForeignKey(Enrollment, related_name="progress", on_delete=models.CASCADE)
    lesson = models.ForeignKey(Lesson, on_delete=models.PROTECT)
    passed = models.BooleanField(default=False)
    attempts = models.PositiveIntegerField(default=0)
    score = models.PositiveIntegerField(default=0)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["enrollment", "lesson"], name="learning_one_completion")]


class Certificate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enrollment = models.OneToOneField(Enrollment, on_delete=models.PROTECT, related_name="certificate")
    signer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    approval = models.CharField(max_length=200)
    title = models.CharField(max_length=220)
    recipient = models.CharField(max_length=320)
    issued = models.DateTimeField(default=timezone.now)
    revoked = models.DateTimeField(null=True)
