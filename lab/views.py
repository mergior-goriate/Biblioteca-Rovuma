from hashlib import sha256

from django.contrib import messages
from django.core import signing
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from accounts.access import require
from accounts.throttling import admit
from discovery.providers import fetch, identifier
from discovery.views import member
from .bibliography import STYLES, parse, serialize, render_list
from .forms import ProjectForm, ReferenceForm, UploadForm, AnnotationForm
from .models import Project, Reference, Attachment, SearchHistory


def owned(request, pk):
    return get_object_or_404(Project, pk=pk, owner=request.user)


def reference(request, pk):
    return get_object_or_404(Reference.objects.select_related("project"), pk=pk, project__owner=request.user)


def save_ref(project, form):
    candidate = form.save(commit=False)
    candidate.project = project
    if candidate.doi and project.references.filter(doi__iexact=candidate.doi).exclude(pk=candidate.pk).exists():
        form.add_error("doi", "Este DOI já existe no projecto.")
        return None
    candidate.save()
    return candidate


@require(member)
@never_cache
@require_http_methods(["GET", "POST"])
def home(request):
    form = ProjectForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.instance.owner = request.user
        return redirect("project", pk=form.save().pk)
    return render(request, "lab/home.html", {
        "form": form, "projects": Project.objects.filter(owner=request.user).order_by("-created"),
        "history": SearchHistory.objects.filter(owner=request.user).order_by("-created")[:50],
    })


@require(member)
@require_POST
def clear(request):
    SearchHistory.objects.filter(owner=request.user).delete()
    return redirect("lab")


def selected(request, project):
    rows = project.references.select_related("attachment").order_by("pk")
    q = request.GET.get("q", "").strip()[:150]
    folder = request.GET.get("pasta", "")[:100]
    reading = request.GET.get("estado", "")
    if q:
        rows = rows.filter(Q(title__icontains=q) | Q(authors__icontains=q) | Q(notes__icontains=q)
                           | Q(doi__icontains=q) | Q(attachment__ready=True, attachment__text__icontains=q)
                           | Q(attachment__annotations__text__icontains=q)).distinct()
    if folder:
        rows = rows.filter(folder=folder)
    if reading:
        rows = rows.filter(reading=reading)
    return rows


@require(member)
@never_cache
@require_http_methods(["GET", "POST"])
def project(request, pk):
    item = owned(request, pk)
    form = ProjectForm(request.POST if request.method == "POST" else None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("project", pk=pk)
    style = request.GET.get("style", "apa")
    if style not in STYLES:
        raise Http404
    rows = list(selected(request, item))
    fmt = request.GET.get("export")
    if fmt in ("bib", "ris", "json", "txt"):
        output = serialize(rows, style if fmt == "txt" else fmt)
        return HttpResponse(output, content_type="text/plain; charset=utf-8",
                            headers={"Content-Disposition": f'attachment; filename="bibliografia-{pk}.{fmt}"'})
    return render(request, "lab/project.html", {
        "project": item, "form": form, "rows": rows, "styles": STYLES.items(), "style": style,
        "bibliography": render_list(rows, style), "reading": Reference.READING,
        "folders": item.references.exclude(folder="").values_list("folder", flat=True).order_by("folder").distinct(),
    })


def initial_values(request, row):
    people = row.get("creators") or []
    address = row.get("url") or ""
    if address.startswith("/"):
        address = request.build_absolute_uri(address)
    kind = {"journal-article": "article-journal", "Artigo científico": "article-journal",
            "Livro": "book", "book": "book", "Tese": "thesis", "Dissertação": "thesis",
            "report": "report", "proceedings-article": "paper-conference"}.get(row.get("kind"), "document")
    return dict(title=row["title"], authors="\n".join(people) or row.get("authors", ""),
                kind=kind, year=row.get("year"), url=address,
                **{k: row.get(k) or "" for k in ("doi", "publisher", "journal", "volume", "issue", "pages")})


@require(member)
@never_cache
@require_http_methods(["GET", "POST"])
def edit(request, pk, ref=None):
    item = owned(request, pk)
    existing = get_object_or_404(item.references, pk=ref) if ref else None
    initial = {}
    if request.method == "GET" and not ref and "doi" in request.GET:
        doi = identifier(request.GET.get("doi", "")[:300])
        if not doi or not admit(request, "lab-doi", 20):
            messages.error(request, "Verifique o DOI ou aguarde antes de repetir a consulta.")
        else:
            rows, warning = fetch("crossref", doi)
            result = next((r for r in rows if r["doi"].casefold() == doi.casefold()), None)
            if result:
                initial = initial_values(request, result)
            else:
                messages.error(request, warning or "DOI não confirmado pela Crossref.")
    form = ReferenceForm(request.POST if request.method == "POST" else None, instance=existing, initial=initial)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = Project.objects.select_for_update().get(owner=request.user, pk=pk)
            row = save_ref(item, form)
        if row:
            return redirect("lab_record", pk=row.pk)
    return render(request, "lab/edit.html", {"form": form, "project": item, "existing": existing})


@require(member)
@never_cache
@require_POST
def from_search(request):
    try:
        payload = signing.loads(request.POST.get("token", ""), salt="lab-result", max_age=1800)
    except signing.BadSignature:
        return HttpResponseBadRequest("Resultado expirado. Repita a pesquisa.")
    if payload["user"] != request.user.pk:
        raise Http404
    if not request.POST.get("project", "").isdecimal():
        raise Http404
    item = owned(request, request.POST["project"])
    return render(request, "lab/edit.html", {
        "form": ReferenceForm(initial=initial_values(request, payload["data"])), "project": item,
    })


@require(member)
@require_POST
def import_refs(request, pk):
    item = owned(request, pk)
    file = request.FILES.get("file")
    try:
        if not file or file.size > 256 * 1024:
            raise ValueError
        rows = parse(file.read().decode("utf-8-sig"))
        if not 1 <= len(rows) <= 100:
            raise ValueError
        forms = [ReferenceForm({**r, "reading": "todo"}) for r in rows]
        if not all(f.is_valid() for f in forms):
            raise ValueError
    except Exception:
        messages.error(request, "Importação recusada. Verifique o formato UTF-8, campos e limite de 100 registos.")
        return redirect("project", pk=pk)
    with transaction.atomic():
        item = Project.objects.select_for_update().get(owner=request.user, pk=pk)
        saved = sum(1 for form in forms if save_ref(item, form))
    messages.success(request, f"{saved} referências importadas. {len(forms)-saved} DOI repetidos.")
    return redirect("project", pk=pk)


@require(member)
@never_cache
@require_http_methods(["GET", "POST"])
def record(request, pk):
    row = reference(request, pk)
    file = getattr(row, "attachment", None)
    upload = UploadForm()
    note = AnnotationForm()
    if request.method == "POST":
        if not file:
            upload = UploadForm(request.POST, request.FILES)
            if upload.is_valid():
                incoming = upload.cleaned_data["file"]
                doc = upload.save(commit=False)
                doc.extension = incoming.name.rsplit(".", 1)[-1].lower()
                doc.reference = row
                with transaction.atomic():
                    Reference.objects.select_for_update().get(pk=pk)
                    if Attachment.objects.filter(reference=row).exists():
                        return HttpResponseBadRequest("Documento já associado.")
                    doc.path.parent.mkdir(parents=True, exist_ok=False)
                    digest = sha256()
                    try:
                        with doc.path.open("xb") as target:
                            for chunk in incoming.chunks():
                                digest.update(chunk)
                                target.write(chunk)
                        doc.digest = digest.hexdigest()
                        doc.save()
                    except Exception:
                        doc.path.unlink(missing_ok=True)
                        raise
                return redirect("lab_record", pk=pk)
        elif file.ready:
            note = AnnotationForm(request.POST)
            if note.is_valid():
                if not 1 <= note.cleaned_data["page"] <= file.pages:
                    note.add_error("page", "A página não existe neste documento.")
                else:
                    note.instance.attachment = file
                    note.save()
                    return redirect("lab_record", pk=pk)
    return render(request, "lab/record.html", {
        "row": row, "project": row.project, "upload": upload, "doc": file, "annotation": note,
        "examples": [(name, render_list([row], key)[0]) for key, name in STYLES.items()] if row.year and row.authors.strip() else [],
    })


@require(member)
@never_cache
@require_GET
def download(request, pk, fmt):
    row = reference(request, pk)
    doc = get_object_or_404(Attachment, reference=row, ready=True)
    if fmt == "txt":
        return HttpResponse(doc.text, content_type="text/plain; charset=utf-8",
                            headers={"Content-Disposition": f'attachment; filename="texto-{pk}.txt"'})
    if fmt != "pdf":
        raise Http404
    return FileResponse(doc.pdf.open("rb"), filename=f"leitura-{pk}.pdf", content_type="application/pdf")


@require(member)
@require_POST
def remove(request, pk):
    row = reference(request, pk)
    project_id = row.project_id
    file = getattr(row, "attachment", None)
    with transaction.atomic():
        row.delete()
        if file:
            for path in {file.path, file.pdf}:
                transaction.on_commit(lambda path=path: path.unlink(missing_ok=True))
    return redirect("project", pk=project_id)
