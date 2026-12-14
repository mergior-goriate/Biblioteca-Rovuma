from django.db import models


class Author(models.Model):
    name = models.CharField(max_length=200, unique=True)
    apa_name = models.CharField("Nome bibliográfico APA (apelido, iniciais ou entidade)", max_length=200, blank=True)
    orcid = models.CharField("ORCID", max_length=19, unique=True, null=True, blank=True)
    affiliation = models.CharField("Afiliação institucional", max_length=200, blank=True)
    def __str__(self): return self.name


class Subject(models.Model):
    name = models.CharField(max_length=150, unique=True)
    def __str__(self): return self.name


class Collection(models.Model):
    name = models.CharField("Nome", max_length=180, unique=True)
    description = models.TextField("Descrição", blank=True)
    published = models.BooleanField("Visível no catálogo", default=False)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Work(models.Model):
    class State(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        PUBLISHED = "published", "Publicada"
        ARCHIVED = "archived", "Arquivada"

    class Kind(models.TextChoices):
        BOOK = "book", "Livro"
        EBOOK = "ebook", "E-book"
        MANUAL = "manual", "Manual"
        ENCYCLOPEDIA = "encyclopedia", "Enciclopédia"
        DICTIONARY = "dictionary", "Dicionário"
        JOURNAL = "journal", "Revista científica"
        PERIODICAL = "periodical", "Periódico"
        NEWSPAPER = "newspaper", "Jornal"
        MANUSCRIPT = "manuscript", "Manuscrito"
        THESIS = "thesis", "Trabalho académico"
        DOCTORATE = "doctorate", "Tese de doutoramento"
        MASTERS = "masters", "Dissertação de mestrado"
        MONOGRAPH = "monograph", "Monografia"
        ARTICLE = "article", "Artigo"
        SCIENTIFIC_ARTICLE = "scientific_article", "Artigo científico"
        REPORT = "report", "Relatório científico"
        PROCEEDINGS = "proceedings", "Actas de congresso"
        INSTITUTIONAL = "institutional", "Documento institucional"
        MAP = "map", "Mapa"
        ATLAS = "atlas", "Colecção de mapas (atlas)"
        MULTIMEDIA = "multimedia", "Recurso multimédia"
        TEACHING = "teaching", "Material didáctico"
        ARCHIVE = "archive", "Arquivo histórico"
        SPECIAL_COLLECTION = "special_collection", "Colecção especial"
        OTHER = "other", "Outro"

    class Classification(models.TextChoices):
        CDU = "CDU", "CDU · Decimal Universal"
        CDD = "CDD", "CDD · Decimal de Dewey"
        LCC = "LCC", "LCC · Library of Congress"
        LOCAL = "local", "Sistema local"

    title = models.CharField(max_length=300)
    subtitle = models.CharField(max_length=300, blank=True)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.BOOK)
    classification = models.CharField("Sistema de classificação", max_length=10, choices=Classification.choices, blank=True)
    class_code = models.CharField("Código de classificação", max_length=80, blank=True, db_index=True)
    language = models.CharField(max_length=80)
    summary = models.TextField(blank=True)
    keywords = models.TextField(blank=True)
    terms = models.TextField(blank=True)
    state = models.CharField(max_length=12, choices=State.choices, default=State.DRAFT, db_index=True)
    authors = models.ManyToManyField(Author, blank=True)
    subjects = models.ManyToManyField(Subject, blank=True)
    collections = models.ManyToManyField(Collection, related_name="works", blank=True, verbose_name="Colecções")
    is_demo = models.BooleanField(default=False, editable=False)
    modified = models.DateTimeField(auto_now=True)

    class Meta:
        permissions = (("manage_collection", "Gerir acervo"),)
        indexes = [models.Index(fields=("state", "id"), name="work_public_cursor_idx"),
                   models.Index(fields=("state", "title"), name="work_state_title_idx"),
                   models.Index(fields=("kind", "language"), name="work_kind_language_idx")]
    def __str__(self): return self.title


class Edition(models.Model):
    work = models.ForeignKey(Work, related_name="editions", on_delete=models.PROTECT)
    label = models.CharField(max_length=150)
    publisher = models.CharField(max_length=200, blank=True)
    year = models.PositiveIntegerField(null=True, blank=True)
    journal = models.CharField("Revista", max_length=250, blank=True)
    volume = models.CharField("Volume", max_length=30, blank=True)
    issue = models.CharField("Número", max_length=30, blank=True)
    pages = models.CharField("Páginas ou número de artigo", max_length=50, blank=True)
    thesis_type = models.CharField("Tipo de trabalho académico", max_length=120, blank=True)
    institution = models.CharField("Instituição", max_length=200, blank=True)
    programme = models.CharField("Curso ou programa", max_length=200, blank=True)
    advisor = models.CharField("Orientação científica", max_length=200, blank=True)
    event = models.CharField("Congresso ou evento", max_length=200, blank=True)
    scale = models.CharField("Escala cartográfica", max_length=80, blank=True)
    duration = models.DurationField("Duração", null=True, blank=True, help_text="Horas, minutos e segundos (HH:MM:SS).")
    series = models.CharField("Série ou fundo documental", max_length=200, blank=True)
    extent = models.CharField("Descrição física ou suporte", max_length=200, blank=True)
    source_url = models.URLField("Ligação pública da fonte", blank=True)
    edition_number = models.PositiveSmallIntegerField("Número da edição", null=True, blank=True)
    class Meta:
        indexes = [models.Index(fields=("year", "work"), name="edition_year_work_idx")]

    def __str__(self): return f"{self.work}: {self.label}"


class Identifier(models.Model):
    edition = models.ForeignKey(Edition, related_name="identifiers", on_delete=models.CASCADE)
    scheme = models.CharField(max_length=30)
    value = models.CharField(max_length=150)
    class Meta:
        constraints = [models.UniqueConstraint(fields=("scheme", "value"), name="unique_bibliographic_identifier")]


class Location(models.Model):
    name = models.CharField(max_length=200, unique=True)
    description = models.TextField(blank=True)
    unit = models.CharField("Biblioteca ou unidade", max_length=160, blank=True)
    room = models.CharField("Sala", max_length=80, blank=True)
    shelf = models.CharField("Estante", max_length=80, blank=True)
    level = models.CharField("Prateleira", max_length=80, blank=True)

    @property
    def placement(self):
        return " · ".join(filter(None, (self.unit, self.room, self.shelf, self.level)))

    def __str__(self): return self.name


class Copy(models.Model):
    class State(models.TextChoices):
        LOCAL = "local", "Consulta local"
        MAINTENANCE = "maintenance", "Em manutenção"
        UNAVAILABLE = "unavailable", "Indisponível"
        REMOVED = "removed", "Retirado"
    edition = models.ForeignKey(Edition, related_name="copies", on_delete=models.PROTECT)
    location = models.ForeignKey(Location, on_delete=models.PROTECT)
    condition = models.CharField("Condição de conservação", max_length=160, blank=True)
    inventory = models.CharField(max_length=100, unique=True)
    state = models.CharField(max_length=16, choices=State.choices, default=State.LOCAL)


class AcademicUnit(models.Model):
    class Level(models.TextChoices):
        FACULTY = 'faculty', 'Faculdade'
        PROGRAM = 'program', 'Curso'
        AREA = 'area', 'Área científica'
        DEPARTMENT = 'department', 'Departamento'
        DEGREE = 'degree', 'Licenciatura'
        POSTGRAD = 'postgrad', 'Pós-graduação'
        MASTER = 'master', 'Mestrado'
        DOCTORATE = 'doctorate', 'Doutoramento'
        YEAR = 'year', 'Ano curricular'
        SUBJECT = 'subject', 'Disciplina'

    name = models.CharField(max_length=180)
    level = models.CharField(max_length=20, choices=Level.choices)
    parent = models.ForeignKey('self', null=True, blank=True, on_delete=models.PROTECT, related_name='children')
    works = models.ManyToManyField(Work, blank=True, related_name='academic_units')

    class Meta:
        ordering = ('name', 'pk')

    def __str__(self):
        return f'{self.get_level_display()}: {self.name}'


class LocalConsultation(models.Model):
    copy = models.ForeignKey(Copy, on_delete=models.PROTECT, related_name='consultations')
    reader = models.ForeignKey('accounts.User', on_delete=models.PROTECT)
    opened = models.DateTimeField(auto_now_add=True)
    closed = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('copy',), condition=models.Q(closed__isnull=True), name='one_open_local_consultation')]


class AcademicMembership(models.Model):
    class Role(models.TextChoices):
        STUDENT = 'student', 'Estudante'
        RESEARCHER = 'researcher', 'Investigador'
        LIBRARIAN = 'librarian', 'Bibliotecário responsável'
        TEACHER = 'teacher', 'Docente'
        COORDINATOR = 'coordinator', 'Coordenador'
        HEAD = 'head', 'Chefe de departamento'

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='academic_memberships')
    unit = models.ForeignKey(AcademicUnit, on_delete=models.PROTECT, related_name='memberships')
    role = models.CharField(max_length=20, choices=Role.choices)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('user', 'unit', 'role'), name='unique_academic_membership')]


class ScientificRecord(models.Model):
    source = models.CharField(max_length=24)
    identifier = models.CharField(max_length=512)
    title = models.CharField(max_length=400)
    authors = models.CharField(max_length=500, blank=True)
    year = models.CharField(max_length=4, blank=True)
    url = models.URLField(max_length=2048)
    search_text = models.TextField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=('source', 'identifier'), name='scientific_record_source_id'),
        ]


class ScientificHarvest(models.Model):
    source = models.CharField(max_length=24, primary_key=True)
    token = models.TextField(blank=True)
    started_on = models.DateField(null=True)
    completed_through = models.DateField(null=True)
