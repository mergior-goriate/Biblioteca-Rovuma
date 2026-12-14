import uuid
from django.conf import settings
from django.db import models


class Project(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField("Projecto", max_length=180)
    notes = models.TextField("Notas de investigação", max_length=30000, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class Reference(models.Model):
    TYPES = [("article-journal", "Artigo"), ("book", "Livro"), ("chapter", "Capítulo"),
             ("thesis", "Tese ou dissertação"), ("paper-conference", "Comunicação"),
             ("report", "Relatório"), ("webpage", "Página Web"), ("document", "Outro")]
    READING = [("todo", "Por ler"), ("reading", "Em leitura"), ("done", "Lido")]
    project = models.ForeignKey(Project, related_name="references", on_delete=models.CASCADE)
    title = models.CharField("Título", max_length=500)
    authors = models.TextField("Autores, um por linha (Apelido, Nome)", max_length=6000, blank=True)
    kind = models.CharField("Tipo", choices=TYPES, max_length=30, default="document")
    year = models.PositiveSmallIntegerField("Ano", null=True, blank=True)
    journal = models.CharField("Revista ou obra de origem", max_length=400, blank=True)
    publisher = models.CharField("Editora ou instituição", max_length=300, blank=True)
    volume = models.CharField("Volume", max_length=50, blank=True)
    issue = models.CharField("Número", max_length=50, blank=True)
    pages = models.CharField("Páginas", max_length=80, blank=True)
    doi = models.CharField("DOI", max_length=300, blank=True)
    url = models.URLField("Endereço da fonte", max_length=1500, blank=True)
    folder = models.CharField("Pasta", max_length=100, blank=True)
    reading = models.CharField("Lista de leitura", max_length=12, choices=READING, default="todo")
    notes = models.TextField("Notas privadas", max_length=10000, blank=True)

    @property
    def missing(self):
        fields = ["authors", "year"]
        if self.kind == "article-journal":
            fields.extend(["journal", "volume", "pages"])
        if self.kind in ("book", "thesis", "report"):
            fields.append("publisher")
        missing = [self._meta.get_field(k).verbose_name.split(",")[0] for k in fields if not getattr(self, k)]
        if not self.doi and not self.url:
            missing.append("DOI ou endereço")
        if self.kind == "document":
            missing.append("Tipo de publicação")
        return missing


class Attachment(models.Model):
    reference = models.OneToOneField(Reference, related_name="attachment", on_delete=models.CASCADE)
    key = models.UUIDField(default=uuid.uuid4, unique=True)
    extension = models.CharField(max_length=5)
    authorization = models.CharField("Autorização de uso e conversão", max_length=220)
    ocr = models.BooleanField("Reconhecer páginas sem texto por OCR", default=False)
    ready = models.BooleanField(default=False)
    digest = models.CharField(max_length=64)
    pages = models.PositiveIntegerField(default=0)
    text = models.TextField(blank=True)
    metadata = models.JSONField(default=dict)
    keywords = models.JSONField(default=list)

    @property
    def path(self):
        return settings.PRIVATE_ROOT / "lab" / str(self.key) / ("original." + self.extension)

    @property
    def pdf(self):
        return self.path if self.extension == "pdf" else self.path.with_name("reading.pdf")


class Annotation(models.Model):
    attachment = models.ForeignKey(Attachment, related_name="annotations", on_delete=models.CASCADE)
    page = models.PositiveIntegerField("Página")
    text = models.TextField("Anotação", max_length=4000)


class SearchHistory(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    label = models.CharField(max_length=160)
    query = models.TextField()
    created = models.DateTimeField(auto_now_add=True)
