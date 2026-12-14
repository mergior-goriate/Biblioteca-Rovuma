from hashlib import file_digest, sha256

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from accounts.access import has, require, student
from audit.models import record
from catalog.models import Author
from .models import Deposit, Revision
from .metadata import metadata, dc_xml


def submitter(user):
    return student(user) or has(user, "repository.submit_research")


def reviewer(user):
    return has(user, "catalog.manage_collection") and has(user, "repository.review_research")


def privileged(user, row):
    return reviewer(user) or (submitter(user) and row.deposit.owner_id == user.pk)


def readable(user, row):
    if row.state in ("pending", "returned", "rejected"):
        return False
    if privileged(user, row):
        return True
    return (row.state == "live" and (not row.release or row.release <= timezone.localdate())
            and (row.access == "public" or (row.access == "campus" and submitter(user))))


class Submission(forms.ModelForm):
    orcids = forms.CharField(label="ORCID dos autores já catalogados, um por linha", required=False,
                             widget=forms.Textarea(attrs={"rows": 2}), max_length=1000)
    pdf = forms.FileField(label="Original PDF (até 50 MiB)", widget=forms.FileInput(attrs={"accept": ".pdf"}))
    consent = forms.BooleanField(label="Tenho autorização para depositar o original e publicar os metadados, incluindo durante o embargo.")

    class Meta:
        model = Revision
        fields = ("kind", "title", "authors", "faculty", "department", "year", "language", "keywords",
                  "abstract", "pid", "licence", "access", "release")
        widgets = {"authors": forms.Textarea(attrs={"rows": 3}), "abstract": forms.Textarea(attrs={"rows": 6}),
                   "release": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def clean(self):
        data = super().clean()
        ids = {v.strip() for v in data.get("orcids", "").splitlines() if v.strip()}
        authors = list(Author.objects.filter(orcid__in=ids))
        names = {s.strip().casefold() for s in data.get("authors", "").splitlines()}
        if len(authors) != len(ids) or any(a.name.casefold() not in names for a in authors):
            self.add_error("orcids", "Confirme os ORCID e os nomes dos autores no catálogo.")
        data["links"] = authors
        return data

    def clean_pid(self):
        pid = self.cleaned_data["pid"]
        if pid and not pid.startswith("https://"):
            raise forms.ValidationError("Use um endereço HTTPS.")
        return pid

    def clean_year(self):
        year = self.cleaned_data["year"]
        if not 1000 <= year <= timezone.localdate().year + 1:
            raise forms.ValidationError("Confirme o ano de publicação.")
        return year

    def clean_pdf(self):
        pdf = self.cleaned_data["pdf"]
        if pdf.size > min(settings.UPLOAD_MAX_BYTES, 50 * 1024**2) or pdf.read(5) != b"%PDF-":
            raise forms.ValidationError("Seleccione um PDF válido dentro do limite.")
        pdf.seek(0)
        return pdf


@require_GET
def index(request):
    section = request.GET.get("area", "public")
    rows = Revision.objects.select_related("deposit", "department")
    if section == "meus":
        if not submitter(request.user):
            raise PermissionDenied
        rows = rows.filter(deposit__owner=request.user).order_by("-created")
    elif section == "revisao":
        if not reviewer(request.user):
            raise PermissionDenied
        rows = rows.filter(state__in=["pending", "review", "approved"]).order_by("created")
    else:
        section = "public"
        rows = rows.filter(state="live").order_by("-published", "pk")
    q = request.GET.get("q", "").strip()[:160]
    kind = request.GET.get("tipo", "")
    if q:
        rows = rows.filter(Q(title__icontains=q) | Q(authors__icontains=q) | Q(keywords__icontains=q)
                           | Q(abstract__icontains=q) | Q(department__name__icontains=q)
                           | Q(faculty__icontains=q) | Q(pid__icontains=q))
    if kind:
        rows = rows.filter(kind=kind)
    if request.GET.get("orcid"):
        rows = rows.filter(catalog_authors__orcid=request.GET["orcid"][:19])
    if request.GET.get("faculdade"):
        rows = rows.filter(faculty=request.GET["faculdade"][:180])
    return render(request, "repository/index.html", {
        "area": section, "q": q, "kind": kind, "kinds": Revision.KINDS,
        "page": Paginator(rows, 15).get_page(request.GET.get("page")),
        "submitter": submitter(request.user), "reviewer": reviewer(request.user),
    })


@require(submitter)
@never_cache
@require_http_methods(["GET", "POST"])
def submit(request, pk=None):
    item = get_object_or_404(Deposit, pk=pk, owner=request.user) if pk else None
    last = item.versions.order_by("-number").first() if item else None
    initial = forms.models.model_to_dict(last, fields=Submission.Meta.fields) if last else {}
    if last:
        initial["orcids"] = "\n".join(a.orcid for a in last.catalog_authors.all() if a.orcid)
    form = Submission(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        row = form.save(commit=False)
        created = False
        try:
            with transaction.atomic():
                if item:
                    item = Deposit.objects.select_for_update().get(pk=pk, owner=request.user)
                    latest = item.versions.order_by("-number").first()
                    if latest.state not in ("live", "returned", "rejected"):
                        return HttpResponseBadRequest("Já existe uma versão em avaliação.")
                    row.number = latest.number + 1
                else:
                    item = Deposit.objects.create(owner=request.user)
                    row.number = 1
                row.deposit = item
                row.path.parent.mkdir(parents=True, exist_ok=True)
                digest = sha256()
                with row.path.open("xb") as target:
                    created = True
                    for chunk in form.cleaned_data["pdf"].chunks():
                        digest.update(chunk)
                        target.write(chunk)
                row.digest = digest.hexdigest()
                row.save()
                row.catalog_authors.set(form.cleaned_data['links'])
                record(request.user, "repository", "Depositou original", row.pk, version=row.number)
        except Exception:
            if created:
                row.path.unlink(missing_ok=True)
            raise
        messages.success(request, "Original recebido para análise técnica.")
        return redirect("revision", pk=row.pk)
    return render(request, "repository/submit.html", {"form": form, "item": item})


def visible(request, pk):
    row = get_object_or_404(Revision.objects.select_related("deposit", "department"), pk=pk)
    if row.state != "live" and not privileged(request.user, row):
        raise Http404
    return row


@require_GET
def detail(request, pk):
    row = visible(request, pk)
    private = privileged(request.user, row)
    owner = submitter(request.user) and row.deposit.owner_id == request.user.pk
    return render(request, "repository/detail.html", {
        "row": row, "readable": readable(request.user, row), "private": private,
        "reviewer": reviewer(request.user) and row.deposit.owner_id != request.user.pk,
        "history": row.deposit.versions.order_by("-number") if private else [],
        "can_update": owner and row.state in ("live", "returned", "rejected") and not row.deposit.versions.filter(number__gt=row.number).exists(),
    })


@require_GET
def persistent(request, pk):
    row = get_object_or_404(Revision, deposit_id=pk, state="live")
    return redirect("revision", pk=row.pk)


@never_cache
@require_GET
def original(request, pk):
    row = visible(request, pk)
    if not readable(request.user, row):
        raise Http404
    source = row.path.open("rb")
    if file_digest(source, "sha256").hexdigest() != row.digest:
        source.close()
        return HttpResponse("Original em verificação.", status=503)
    source.seek(0)
    return FileResponse(source, as_attachment=True, filename=f"{row.deposit_id}-v{row.number}.pdf")


@require(reviewer, login_url="management_login")
@require_POST
@transaction.atomic
def decide(request, pk):
    item = get_object_or_404(Deposit.objects.select_for_update(), versions__pk=pk)
    if item.owner_id == request.user.pk:
        raise PermissionDenied
    row = item.versions.select_for_update().get(pk=pk)
    choice = request.POST.get("decision")
    note = request.POST.get("note", "").strip()[:2000]
    if choice in ("return", "reject") and row.state in ("pending", "review", "approved") and note:
        row.state = "rejected" if choice == "reject" else "returned"
        row.feedback = note
    elif choice == "approve" and row.state == "review":
        row.state = "approved"
    elif choice == "publish" and row.state == "approved":
        with row.path.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != row.digest:
                return HttpResponseBadRequest("Verifique a integridade do original.")
        item.versions.filter(state="live").update(state="old")
        row.state = "live"
        row.published = timezone.now()
    else:
        return HttpResponseBadRequest("Transição inválida ou motivo em falta.")
    row.save()
    from circulation.queue import notify
    notify(item.owner_id, f"revision:{row.pk}:{row.state}", f"Depósito científico · {row.get_state_display()}.")
    record(request.user, "repository", row.get_state_display(), row.pk, version=row.number)
    return redirect("revision", pk=row.pk)


@require_GET
def export(request, pk, fmt):
    row = get_object_or_404(Revision, deposit_id=pk, state="live")
    if fmt == "json":
        return JsonResponse(metadata(row))
    if fmt == "xml":
        return HttpResponse(dc_xml(row), content_type="application/xml")
    raise Http404
