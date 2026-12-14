import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q


class Deposit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [("submit_research", "Depositar investigação como docente ou investigador"),
                       ("review_research", "Rever e publicar produção científica")]


class Revision(models.Model):
    KINDS = [(k, k) for k in ("Monografia", "Dissertação", "Tese", "Artigo científico", "Preprint",
                             "Relatório de investigação", "Trabalho de conferência",
                             "Publicação institucional", "Documento de projecto científico")]
    LICENCES = [(k, k) for k in ("CC BY 4.0", "CC BY-SA 4.0", "CC BY-ND 4.0", "CC BY-NC 4.0",
                                "CC BY-NC-SA 4.0", "CC BY-NC-ND 4.0", "Todos os direitos reservados")]
    STATES = [("pending", "Em análise técnica"), ("review", "Em revisão"), ("approved", "Aprovada"),
              ("returned", "Devolvida para correcção"), ("rejected", "Rejeitada"), ("live", "Publicada"), ("old", "Substituída")]
    deposit = models.ForeignKey(Deposit, related_name="versions", on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    title = models.CharField("Título", max_length=300)
    kind = models.CharField("Tipo", choices=KINDS, max_length=64)
    authors = models.TextField("Autores, um por linha", max_length=1600)
    catalog_authors = models.ManyToManyField("catalog.Author", blank=True, related_name="repository_revisions")
    faculty = models.CharField("Faculdade", max_length=180)
    department = models.ForeignKey("catalog.AcademicUnit", verbose_name="Departamento", on_delete=models.PROTECT,
                                   limit_choices_to={"level": "department"})
    year = models.PositiveSmallIntegerField("Ano")
    abstract = models.TextField("Resumo", max_length=8000)
    keywords = models.CharField("Palavras-chave separadas por vírgulas", max_length=500)
    language = models.CharField("Idioma", max_length=40, default="Português")
    pid = models.URLField("DOI, Handle ou outro identificador existente em HTTPS", blank=True, max_length=500)
    licence = models.CharField("Licença", max_length=50, choices=LICENCES)
    access = models.CharField("Acesso ao original", max_length=10,
                              choices=[("public", "Público"), ("campus", "Comunidade académica"),
                                       ("closed", "Apenas depositante e revisores")])
    release = models.DateField("Data de levantamento do embargo", blank=True, null=True)
    state = models.CharField(max_length=12, choices=STATES, default="pending", db_index=True)
    created = models.DateTimeField(auto_now_add=True)
    published = models.DateTimeField(null=True, db_index=True)
    key = models.UUIDField(default=uuid.uuid4, unique=True)
    digest = models.CharField(max_length=64)
    pages = models.PositiveIntegerField(default=0)
    feedback = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["deposit", "number"], name="repository_version_number"),
            models.UniqueConstraint(fields=["deposit"], condition=Q(state="live"), name="repository_one_live"),
            models.UniqueConstraint(fields=["deposit"], condition=Q(state__in=["pending", "review", "approved"]),
                                    name="repository_one_submission"),
            models.CheckConstraint(condition=~Q(state="live") | Q(published__isnull=False, pages__gt=0),
                                   name="repository_verified_publication"),
        ]

    @property
    def path(self):
        return settings.PRIVATE_ROOT / "repository" / f"{self.key}.pdf"

    @property
    def identifier(self):
        return f"urn:uuid:{self.deposit_id}"
