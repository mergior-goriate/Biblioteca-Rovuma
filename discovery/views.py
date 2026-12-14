import re
from concurrent.futures import ThreadPoolExecutor
from django import forms
from django.core import signing
from lab.models import Project, SearchHistory
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from accounts.access import require
from accounts.throttling import admit
from catalog.metadata import metadata_query
from catalog.models import Edition, Work
from catalog.scientific_harvest import FEEDS, search_text
from catalog.views import allowed
from documents.models import Version, SearchText
from repository.models import Revision
from repository.views import submitter, readable
from .providers import SOURCES, fetch, identifier


def member(user):
    return allowed(user) or submitter(user)


class Search(forms.Form):
    max_external = 5
    q = forms.CharField(label="Pesquisa", max_length=150, required=False,
                        widget=forms.TextInput(attrs={"placeholder": "Título, autor, DOI ou termo"}))
    sources = forms.MultipleChoiceField(label="Fontes", required=False, choices=[
        ("catalog", "Catálogo"), ("repo", "Repositório"), *SOURCES.items(),
    ], widget=forms.CheckboxSelectMultiple, initial=["catalog", "repo"])
    title = forms.CharField(label="Título", required=False, max_length=120)
    authors = forms.CharField(label="Autor", required=False, max_length=100)
    doi = forms.CharField(label="DOI", required=False, max_length=150)
    isbn = forms.CharField(label="ISBN", required=False, max_length=24)
    issn = forms.CharField(label="ISSN", required=False, max_length=12)
    institution = forms.CharField(label="Instituição", required=False, max_length=100)
    keywords = forms.CharField(label="Palavras-chave", required=False, max_length=120)
    area = forms.CharField(label="Área científica", required=False, max_length=100)
    kind = forms.CharField(label="Tipo de publicação", required=False, max_length=70)
    year = forms.IntegerField(label="Ano", min_value=1000, max_value=9999, required=False)
    full = forms.BooleanField(label="Só com ligação ao texto integral", required=False)
    inside = forms.BooleanField(label="Só no texto indexado localmente", required=False)
    remember = forms.BooleanField(label="Guardar consulta no meu histórico privado", required=False)
    order = forms.ChoiceField(label="Ordenar por", choices=[("score", "Relevância"), ("year", "Ano"),
                                                          ("citations", "Citações")], required=False)

    def clean(self):
        d = super().clean()
        d["sources"] = list(dict.fromkeys(d.get("sources") or ["catalog", "repo"]))
        remote = [s for s in d["sources"] if s in SOURCES and s not in FEEDS]
        if len(remote) > self.max_external:
            self.add_error("sources", f"Seleccione até {self.max_external} APIs externas por consulta.")
        if d.get("inside") and not d.get("q"):
            raise forms.ValidationError("Introduza o texto a pesquisar.")
        d["term"] = next((d[k] for k in ("q", "doi", "title", "authors", "keywords", "isbn", "issn",
                                          "institution", "area", "kind") if d.get(k)), str(d.get("year") or ""))
        if not d["term"]:
            raise forms.ValidationError("Indique um termo ou filtro.")
        return d


def catalogue(d):
    qs = Edition.objects.filter(work__state="published").select_related("work").prefetch_related(
        "identifiers", "work__authors", "work__subjects")
    digital = Version.objects.filter(state="published", loan_policy__isnull=True)
    if d["kind"]:
        qs = qs.filter(work__kind__in=[key for key, label in Work.Kind.choices
                                      if search_text(d["kind"]) in search_text(label)])
    if d["q"]:
        indexed = SearchText.objects.filter(version__in=digital, indexed__isnull=False,
                                            text__icontains=d["q"]).exclude(authorization="")
        match = Q(document__versions__search_text__in=indexed)
        if not d["inside"]:
            match |= Q(work__in=Work.objects.filter(metadata_query(d["q"])))
            match |= Q(work__summary__icontains=d["q"])
        qs = qs.filter(match)
    for name, field in (("title", "work__title"), ("authors", "work__authors__name"), ("institution", "institution"),
                        ("area", "work__subjects__name"), ("keywords", "work__keywords")):
        if d[name]:
            qs = qs.filter(**{field + "__icontains": d[name]})
    if d["year"]:
        qs = qs.filter(year=d["year"])
    for name in ("isbn", "issn", "doi"):
        if d[name]:
            qs = qs.filter(identifiers__scheme__iexact=name)
    if d["full"]:
        qs = qs.filter(document__versions__in=digital)
    qs = qs.annotate(free=Exists(digital.filter(document__edition=OuterRef("pk"))))
    for e in qs.order_by("-year", "pk").distinct()[:200]:
        work = e.work
        ids = {i.scheme.lower(): i.value for i in e.identifiers.all()}
        url = reverse("work", args=[work.pk])
        people = [a.name for a in work.authors.all()]
        yield dict(title=work.title, authors="; ".join(people), creators=people, year=e.year, kind=work.get_kind_display(),
                   institution=e.institution, area=", ".join(s.name for s in work.subjects.all()), keywords=work.keywords,
                   abstract=work.summary, doi=identifier(ids.get("doi")), isbn=ids.get("isbn"), issn=ids.get("issn"),
                   journal=e.journal, publisher=e.publisher, volume=e.volume, issue=e.issue, pages=e.pages,
                   url=url, full_text_url=url if e.free else "", source="catalog", origin="Catálogo · " + e.label)


def repository(d, user):
    rows = Revision.objects.filter(state="live").select_related("department", "deposit")
    if d["q"]:
        q = d["q"]
        match = (Q(access="public", search_index__text__icontains=q) & ~Q(search_index__authorization="")
                 & (Q(release=None) | Q(release__lte=timezone.localdate())))
        if not d["inside"]:
            match |= (Q(title__icontains=q) | Q(authors__icontains=q) | Q(abstract__icontains=q)
                      | Q(keywords__icontains=q) | Q(faculty__icontains=q) | Q(department__name__icontains=q)
                      | Q(pid__icontains=q))
        rows = rows.filter(match)
    for key in ("title", "authors", "keywords", "kind"):
        if d[key]:
            rows = rows.filter(**{key + "__icontains": d[key]})
    if d["year"]:
        rows = rows.filter(year=d["year"])
    if d["area"]:
        rows = rows.filter(department__name__icontains=d["area"])
    for r in rows.order_by("-year", "pk")[:200]:
        yield dict(title=r.title, authors=r.authors, creators=r.authors.splitlines(), year=r.year, kind=r.kind,
                   institution="Universidade Rovuma · " + r.faculty, area=r.department.name, keywords=r.keywords,
                   abstract=r.abstract, doi=identifier(r.pid), url=reverse("deposit", args=[r.deposit_id]),
                   full_text_url=reverse("original_pdf", args=[r.pk]) if readable(user, r) else "",
                   source="repo", origin="Repositório institucional")


def matches(item, d):
    if d["full"] and not item.get("full_text_url"):
        return False
    for key in ("title", "authors", "doi", "isbn", "issn", "institution", "keywords", "area", "kind", "year"):
        if not d[key]:
            continue
        needle, field = str(d[key]), str(item.get(key) or "")
        if key in ("isbn", "issn"):
            clean = lambda v: re.sub(r"[-\s]", "", v).upper()
            if clean(needle) not in [clean(v) for v in field.split(";")]:
                return False
        elif key == "doi":
            if not identifier(needle) or identifier(needle).casefold() != field.casefold():
                return False
        elif search_text(needle) not in search_text(field):
            return False
    return True


def combine(rows, d):
    unique = {}
    for row in rows:
        if not matches(row, d):
            continue
        key = ("doi", row["doi"].casefold()) if row.get("doi") else ("url", row["url"], row.get("year"), row.get("origin"))
        if key in unique:
            other = unique[key]
            other["also"].append((row["origin"], row["url"]))
            if other.get("citations") is None:
                other["citations"] = row.get("citations")
            if not other.get("full_text_url"):
                other["full_text_url"] = row.get("full_text_url")
            continue
        item = unique[key] = dict(row, also=[])
        term = search_text(d["term"])
        title = search_text(row["title"])
        item["score"] = 5 * (term == title) + 3 * (term in title) + (term in search_text(row["authors"]))
    def rank(row):
        field = row.get(d["order"] or "score")
        return int(field) if str(field).isascii() and str(field).isdigit() else -1
    return sorted(unique.values(), key=rank, reverse=True)


@require(member)
@never_cache
@require_GET
def discover(request):
    form = Search(request.GET or None)
    results, warnings, rows = [], [], []
    if form.is_valid():
        d = form.cleaned_data
        if "catalog" in d["sources"]:
            if allowed(request.user):
                rows.extend(catalogue(d))
            else:
                warnings.append("O catálogo exige credencial de estudante ou acesso de bibliotecário.")
        if "repo" in d["sources"]:
            rows.extend(repository(d, request.user))
        if d["inside"] and not {"catalog", "repo"}.intersection(d["sources"]):
            warnings.append("Seleccione o catálogo ou o repositório para pesquisar no texto indexado.")
        sources = [s for s in d["sources"] if s in SOURCES and not d["inside"]]
        if sources and admit(request, "discovery", 30):
            for s in sources:
                if s in FEEDS:
                    items, error = fetch(s, d["term"])
                    rows.extend(items)
                    if error:
                        warnings.append(f"{SOURCES[s]} · {error}")
            with ThreadPoolExecutor(max_workers=Search.max_external) as pool:
                jobs = {s: pool.submit(fetch, s, d["term"]) for s in sources if s not in FEEDS}
                for s, job in jobs.items():
                    try:
                        items, error = job.result()
                    except Exception:
                        items, error = [], "Serviço temporariamente indisponível."
                    rows.extend(items)
                    if error:
                        warnings.append(f"{SOURCES[s]} · {error}")
        elif sources:
            warnings.append("Limite temporário de consultas externas atingido.")
        results = combine(rows, d)
        if d.get("remember") and "page" not in request.GET and getattr(getattr(request.user, "preferences", None), "history", True):
            params = request.GET.copy()
            params.pop("remember", None)
            query = params.urlencode()
            if len(query) <= 4000:
                SearchHistory.objects.get_or_create(owner=request.user, label=d["term"], query=query)
    page = Paginator(results, 15).get_page(request.GET.get("page"))
    projects = list(Project.objects.filter(owner=request.user).order_by("title"))
    if projects:
        for result in page:
            metadata = {key: result.get(key) for key in ("title", "authors", "creators", "year", "doi", "url", "kind",
                                                           "publisher", "journal", "volume", "issue", "pages")}
            result["token"] = signing.dumps({"user": request.user.pk, "data": metadata}, salt="lab-result", compress=True)
    return render(request, "discovery/index.html", {"form": form, "page": page, "warnings": warnings, "projects": projects})
