from io import BytesIO
import logging
import os
from tempfile import mkstemp

from PIL import Image, UnidentifiedImageError
from django.conf import settings
from django.db import IntegrityError, transaction
from django import forms
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q, Exists, OuterRef, Prefetch
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from accounts.access import EDITOR, can_manage, has, permission, require, student
from audit.models import record
from circulation import queue
from documents.loans import EXCLUSIVE_KINDS, work_has_active_loan
from documents.models import DigitalLoan, Version, SearchText
from reading.models import Bookmark, PageNote, Progress, SavedWork
from .availability import copies_with_availability, has_consultable_format, unpublish_if_unavailable
from .bibliography import as_apa, as_bibtex, as_ris
from .metadata import (
    AuthorForm, EditionForm, IdentifierForm, as_metadata, check_classification, edition_metadata, metadata_query,
)
from .models import Author, Collection, Copy, Edition, Identifier, Location, Subject, Work
from .sample_assets import KEYS, PREFIX, SCHEME, asset


logger = logging.getLogger(__name__)


def allowed(user):
    return student(user) or has(user, EDITOR)


def visible(*, cards=False):
    return Work.objects.filter(state=Work.State.PUBLISHED).prefetch_related(
        Prefetch("authors", queryset=Author.objects.order_by("pk")), *(() if cards else ("subjects", "editions__identifiers")),
    )


def with_formats(works, edition_year=None):
    digital = Version.objects.filter(document__edition__work=OuterRef("pk"), state=Version.State.PUBLISHED)
    physical = copies_with_availability().filter(edition__work=OuterRef("pk"), state=Copy.State.LOCAL)
    if edition_year is not None:
        digital = digital.filter(document__edition__year=edition_year)
        physical = physical.filter(edition__year=edition_year)
    return works.annotate(
        digital=Exists(digital),
        physical=Exists(physical),
        local_free=Exists(physical.filter(free_now=True)),
        physical_loan=Exists(physical.filter(on_loan=True)),
        physical_hold=Exists(physical.filter(reserved=True)),
    )


def available_readings(model, user):
    return model.objects.filter(user=user, version__state=Version.State.PUBLISHED,
        version__document__edition__work__state=Work.State.PUBLISHED
    ).filter(Q(version__loan_policy__isnull=True) | Q(version__loan_policy__loans__reader=user, version__loan_policy__loans__returned__isnull=True, version__loan_policy__loans__expires__gt=timezone.now())).distinct().select_related("version__document__edition__work")


@require(lambda user: user.is_authenticated)
def home(request):
    if not student(request.user) and can_manage(request.user):
        return redirect("management")
    return redirect("portal")


@require(lambda user: user.is_authenticated)
def portal(request):
    if not allowed(request.user):
        return render(request, "staff_home.html")
    recent = available_readings(Progress, request.user).order_by("-updated")[:6] if student(request.user) else []
    featured = with_formats(visible(cards=True)).order_by("is_demo", "-modified", "-pk")[:4]
    return render(request, "home.html", {"recent": recent, "featured": featured})


@require(allowed)
def catalogue(request):
    qs = visible(cards=True)
    q = request.GET.get("q", "").strip()[:200]
    kind = request.GET.get("tipo", "")
    language = request.GET.get("idioma", "")
    year = request.GET.get("ano", "")
    fmt = request.GET.get("formato", "")
    collections = Collection.objects.filter(published=True)
    collection_id = request.GET.get("coleccao", "")
    selected_collection = None
    if collection_id:
        if not (collection_id.isascii() and collection_id.isdigit() and len(collection_id) <= 19):
            raise Http404
        selected_id = int(collection_id)
        if selected_id > 2**63 - 1:
            raise Http404
        selected_collection = get_object_or_404(collections, pk=selected_id)
        qs = qs.filter(collections=selected_collection)
    if q:
        # A indexação é opcional e só pesquisa texto de versões publicadas sem empréstimo restrito.
        indexed = SearchText.objects.filter(indexed__isnull=False, version__state=Version.State.PUBLISHED,
            version__loan_policy__isnull=True, text__icontains=q).exclude(authorization='').values('version__document__edition__work_id')
        qs = qs.filter(Q(pk__in=indexed) | metadata_query(q))
    if kind: qs = qs.filter(kind=kind)
    if language: qs = qs.filter(language=language)
    edition_year = int(year) if len(year) <= 4 and year.isascii() and year.isdigit() else None
    if edition_year is not None:
        qs = qs.filter(editions__year=edition_year)
    qs = with_formats(qs, edition_year=edition_year)
    if fmt in {"digital", "ambos"}:
        qs = qs.filter(digital=True)
    if fmt in {"fisico", "ambos"}:
        qs = qs.filter(physical=True)
    if fmt == "livre":
        qs = qs.filter(local_free=True)
    languages = Work.objects.filter(state=Work.State.PUBLISHED).exclude(language="").order_by("language").values_list("language", flat=True).distinct()
    page = Paginator(qs.distinct().order_by("title", "pk"), 24).get_page(request.GET.get("page"))
    return render(request, "catalogue.html", {"page": page, "q": q, "kind": kind, "language": language,
                   "year": year, "format": fmt, "kinds": Work.Kind.choices, "languages": languages,
                   "collections": collections, "selected_collection": selected_collection})


@require(allowed)
@never_cache
def detail(request, pk):
    work = get_object_or_404(visible(), pk=pk)
    versions = Version.objects.filter(document__edition__work=work, state=Version.State.PUBLISHED).select_related(
        "document__edition", "loan_policy",
    )
    is_student = student(request.user)
    if is_student:
        now = timezone.now()
        student_loan = DigitalLoan.objects.filter(
            policy__version=OuterRef("pk"), reader=request.user, expires__gt=now, returned__isnull=True,
        )
        versions = list(versions.annotate(
            borrowed=Exists(student_loan),
            active_count=Count("loan_policy__loans", filter=Q(
                loan_policy__loans__expires__gt=now, loan_policy__loans__returned__isnull=True,
            )),
        ))
        exclusive = work.kind in EXCLUSIVE_KINDS
        occupied = exclusive and any(hasattr(version, "loan_policy") for version in versions) and work_has_active_loan(work)
        for version in versions:
            if hasattr(version, "loan_policy"):
                version.loan_available = not occupied if exclusive else version.active_count < version.loan_policy.seats
    copies = list(copies_with_availability().filter(edition__work=work, state=Copy.State.LOCAL)
                  .select_related("location", "edition")
                  .order_by("-free_now", "location__name", "edition__label", "inventory"))
    return render(request, "work.html", {"work": work, "versions": versions, "copies": copies,
                                         "free_count": sum(copy.free_now for copy in copies),
                                         "reserve_options": queue.options(request.user, copies, work.kind),
                                         "collections": work.collections.filter(published=True)})


@require(allowed)
@require_safe
@never_cache
def export_bibliography(request, pk, edition_pk, format):
    formats = {
        "apa": (as_apa, "text/plain"),
        "ris": (as_ris, "application/x-research-info-systems"),
        "bib": (as_bibtex, "application/x-bibtex"),
        "json": (as_metadata, "application/json"),
    }
    if format not in formats:
        raise Http404
    edition = get_object_or_404(
        Edition.objects.select_related("work").prefetch_related(
            Prefetch("work__authors", queryset=Author.objects.order_by("pk")), "identifiers",
        ),
        pk=edition_pk, work_id=pk, work__state=Work.State.PUBLISHED,
    )
    render_entry, content_type = formats[format]
    extension = "txt" if format == "apa" else format
    return HttpResponse(render_entry(edition), content_type=f"{content_type}; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="rovuma-{edition.pk}.{extension}"'})


def cover_path(pk):
    return settings.PRIVATE_ROOT / "covers" / f"{pk}.webp"


@require(allowed)
def cover(request, pk):
    work = get_object_or_404(visible(), pk=pk)
    path = cover_path(work.pk)
    if work.is_demo and not path.is_file():
        marker = Identifier.objects.filter(edition__work=work, scheme=SCHEME, value__startswith=PREFIX).values_list("value", flat=True).first()
        key = marker.removeprefix(PREFIX).lower() if marker else ""
        if key in KEYS:
            path = asset(key, "svg")
    try:
        image = path.open("rb")
    except FileNotFoundError:
        from django.templatetags.static import static
        return redirect(static("cover-default.svg"))
    response = FileResponse(image, content_type="image/svg+xml" if path.suffix == ".svg" else "image/webp")
    response["Cache-Control"] = "private, no-store"
    return response


@require(student)
@never_cache
def library(request):
    recent = available_readings(Progress, request.user).order_by("-updated")[:50]
    bookmarks = available_readings(Bookmark, request.user).order_by("-created")[:100]
    saved = Work.objects.filter(state=Work.State.PUBLISHED, saved_entries__user=request.user)
    saved = saved.order_by("-saved_entries__created", "-pk")
    page = Paginator(saved, 24).get_page(request.GET.get("page"))
    return render(request, "library.html", {"recent": recent, "bookmarks": bookmarks, "page": page})


@require(student)
@require_safe
@never_cache
def notebook(request):
    query = request.GET.get("q", "").strip()[:200]
    notes = available_readings(PageNote, request.user).order_by("-updated", "-pk")
    if query:
        notes = notes.filter(Q(text__icontains=query) | Q(version__document__edition__work__title__icontains=query))
    if request.GET.get("formato") == "txt":
        return StreamingHttpResponse(
            export_notes(notes), content_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="notas-rovuma.txt"'},
        )
    page = Paginator(notes, 12).get_page(request.GET.get("page"))
    return render(request, "notebook.html", {"page": page, "query": query})


def export_notes(notes):
    yield "Biblioteca Rovuma FC — Notas de leitura\n\n"
    for note in notes.iterator(chunk_size=100):
        edition = note.version.document.edition
        date = timezone.localtime(note.updated).strftime("%d/%m/%Y %H:%M")
        yield f"{edition.work.title} · {edition.label} · Página {note.page} · {date}\n{note.text}\n\n"


@require(student)
@require_POST
def save_work(request, pk):
    work = get_object_or_404(Work, pk=pk, state=Work.State.PUBLISHED)
    action = request.POST.get("action")
    if action == "save":
        SavedWork.objects.get_or_create(user=request.user, work=work)
        messages.success(request, "Obra guardada em Minhas leituras.")
    elif action == "remove":
        SavedWork.objects.filter(user=request.user, work=work).delete()
        messages.success(request, "Obra retirada da sua lista.")
        if request.POST.get("source") == "library":
            return redirect("library")
    else:
        raise Http404
    return redirect("work", pk=pk)


@permission(EDITOR)
def collection(request):
    q = request.GET.get("q", "").strip()[:150]
    state = request.GET.get("estado", "")
    works = Work.objects.all()
    if q:
        works = works.filter(metadata_query(q)).distinct()
    if state in Work.State.values:
        works = works.filter(state=state)
    else:
        state = ""
    page = Paginator(works.order_by("-modified", "-pk"), 30).get_page(request.GET.get("page"))
    return render(request, "collection.html", {"page": page, "q": q, "state": state, "states": Work.State.choices})



class WorkForm(forms.ModelForm):
    cover_image = forms.FileField(label="Capa (JPEG, PNG ou WebP)", required=False)

    def clean(self):
        data = super().clean()
        check_classification(data.get("classification"), data.get("class_code"))
        return data

    def clean_cover_image(self):
        uploaded = self.cleaned_data["cover_image"]
        if not uploaded:
            return None
        if uploaded.size > 5 * 1024**2:
            raise forms.ValidationError("A capa pode ter até 5 MiB.")
        try:
            with Image.open(uploaded, formats=("JPEG", "PNG", "WEBP")) as image:
                if image.width * image.height > 16_000_000:
                    raise forms.ValidationError("A imagem excede o limite de 16 megapíxeis.")
                image.thumbnail((600, 840))
                target = BytesIO()
                image.convert("RGB").save(target, "WEBP", quality=82)
                return target.getvalue()
        except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
            raise forms.ValidationError("Escolha uma imagem JPEG, PNG ou WebP válida.")

    class Meta:
        model = Work
        fields = ("title", "subtitle", "kind", "language", "classification", "class_code",
                  "summary", "keywords", "terms", "authors", "subjects", "collections")
        labels = {
            "title": "Título",
            "subtitle": "Subtítulo",
            "kind": "Tipo",
            "language": "Idioma",
            "summary": "Resumo",
            "keywords": "Palavras-chave",
            "terms": "Condições de utilização",
            "authors": "Autores",
            "subjects": "Assuntos",
        }


@permission(EDITOR)
def edit_work(request, pk=None, upload_document=False):
    work = get_object_or_404(Work, pk=pk) if pk else None
    form = WorkForm(request.POST if request.method == "POST" else None, request.FILES or None, instance=work)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if work is None:
                    saved = form.save()
                else:
                    current = Work.objects.select_for_update().get(pk=work.pk)
                    if ((current.kind in EXCLUSIVE_KINDS) != (work.kind in EXCLUSIVE_KINDS)
                            and work_has_active_loan(current)):
                        raise forms.ValidationError("Aguarde o fim dos empréstimos digitais antes de mudar o regime da obra.")
                    saved = form.save(commit=False)
                    fields = [name for name in WorkForm.Meta.fields if not Work._meta.get_field(name).many_to_many]
                    saved.save(update_fields=[*fields, "modified"])
                    form.save_m2m()
                if upload_document:
                    edition = Edition.objects.create(work=saved, label="1.ª edição")
                record(request.user, "collection", "Guardou obra", saved.pk, fields=form.changed_data)
                if form.cleaned_data["cover_image"]:
                    path = cover_path(saved.pk)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    fd, temporary = mkstemp(dir=path.parent)
                    try:
                        with os.fdopen(fd, "wb") as target:
                            target.write(form.cleaned_data["cover_image"])
                        os.replace(temporary, path)
                    finally:
                        if os.path.exists(temporary):
                            os.unlink(temporary)
        except forms.ValidationError as error:
            form.add_error(None, error)
        except OSError as error:
            logger.error("Falha ao guardar a capa no armazenamento privado: errno %s.", error.errno)
            form.add_error("cover_image", "Não foi possível guardar a capa. Volte a seleccionar a imagem ou guarde a obra sem capa.")
        else:
            if upload_document:
                return redirect("upload", pk=edition.pk)
            return redirect("manage_work", pk=saved.pk)
    return render(request, "form.html", {"form": form, "heading": "Registar obra digital" if upload_document else "Dados da obra",
                                        "layout": "management/base.html", "submit": "Continuar para o carregamento" if upload_document else None})


@permission(EDITOR)
def manage_work(request, pk):
    copies = Prefetch("editions__copies", queryset=copies_with_availability().select_related("location"))
    work = get_object_or_404(Work.objects.prefetch_related(copies, "editions__identifiers", "collections"), pk=pk)
    versions = Version.objects.filter(document__edition__work=work).select_related("document__edition", "job").order_by("-created")
    return render(request, "manage_work.html", {"work": work, "versions": versions})


@permission(EDITOR)
@require_POST
def work_state(request, pk):
    states = {"publish": Work.State.PUBLISHED, "withdraw": Work.State.DRAFT, "archive": Work.State.ARCHIVED}
    action = request.POST.get("action")
    if action not in states:
        raise Http404
    with transaction.atomic():
        work = get_object_or_404(Work.objects.select_for_update(), pk=pk)
        if action == "publish" and not has_consultable_format(work):
            messages.error(request, "Registe um exemplar para consulta local ou publique uma versão digital revista.")
        else:
            work.state = states[action]
            work.save(update_fields=["state", "modified"])
            record(request.user, "collection", "Alterou estado da obra", work.pk, state=work.state)
    return redirect("manage_work", pk=pk)


@permission(EDITOR)
def inventory(request):
    q = request.GET.get("q", "").strip()[:150]
    state = request.GET.get("estado", "")
    copies = copies_with_availability().select_related("edition__work", "location")
    states = [*Copy.State.choices, ("livre", "Livre agora"), ("ocupado", "Em consulta"),
              ("emprestado", "Emprestado"), ("reservado", "Reservado")]
    if q:
        copies = copies.filter(Q(inventory__icontains=q) | Q(edition__work__title__icontains=q)
                               | Q(location__name__icontains=q) | Q(location__unit__icontains=q)
                               | Q(location__room__icontains=q) | Q(location__shelf__icontains=q)
                               | Q(location__level__icontains=q))
    if state == "livre":
        copies = copies.filter(free_now=True)
    elif state == "ocupado":
        copies = copies.filter(in_consultation=True)
    elif state == "emprestado":
        copies = copies.filter(on_loan=True)
    elif state == "reservado":
        copies = copies.filter(reserved=True)
    elif state in Copy.State.values:
        copies = copies.filter(state=state)
    else:
        state = ""
    page = Paginator(copies.order_by("edition__work__title", "inventory"), 30).get_page(request.GET.get("page"))
    return render(request, "management/inventory.html", {"page": page, "q": q, "state": state, "states": states})


@permission(EDITOR)
def locations(request):
    q = request.GET.get("autor", "").strip()[:200]
    authors = Author.objects.order_by("name")
    if q:
        authors = authors.filter(Q(name__icontains=q) | Q(apa_name__icontains=q)
                                 | Q(orcid__icontains=q) | Q(affiliation__icontains=q))
    page = Paginator(authors.annotate(work_count=Count("work")), 30).get_page(request.GET.get("page"))
    return render(request, "locations.html", {"locations": Location.objects.all(),
                  "page": page, "author_query": q, "subjects": Subject.objects.order_by("name")})


@permission(EDITOR)
def manage_collections(request):
    collections = Collection.objects.order_by("name", "pk")
    page = Paginator(collections, 30).get_page(request.GET.get("page"))
    return render(request, "manage_collections.html", {"page": page})


class CollectionForm(forms.ModelForm):
    class Meta:
        model = Collection
        fields = ("name", "description", "published")


@permission(EDITOR)
def edit_collection(request, pk=None):
    collection = get_object_or_404(Collection, pk=pk) if pk else None
    form = CollectionForm(request.POST if request.method == "POST" else None, instance=collection)
    if form.is_valid():
        try:
            with transaction.atomic():
                item = form.save()
                record(request.user, "collection", "Guardou colecção", item.pk, published=item.published)
        except IntegrityError:
            form.add_error("name", "Já existe uma colecção com esse nome.")
        else:
            return redirect("manage_collections")
    return render(request, "form.html", {"form": form, "heading": "Editar colecção" if pk else "Nova colecção",
                                         "layout": "management/base.html", "submit": "Guardar colecção"})


@permission(EDITOR)
def edit_related(request, kind, parent=None, pk=None):
    definitions = {
        "edicao": (Edition, EditionForm.Meta.fields, "work", Work),
        "identificador": (Identifier, IdentifierForm.Meta.fields, "edition", Edition),
        "exemplar": (Copy, ("inventory", "location", "state", "condition"), "edition", Edition),
        "localizacao": (Location, ("name", "unit", "room", "shelf", "level", "description"), None, None),
        "autor": (Author, AuthorForm.Meta.fields, None, None),
        "assunto": (Subject, ("name",), None, None),
    }
    if kind not in definitions:
        raise Http404
    model, fields, relation, parent_model = definitions[kind]
    qs = model.objects.all()
    if relation:
        get_object_or_404(parent_model, pk=parent)
        qs = qs.filter(**{relation + "_id": parent})
    instance = get_object_or_404(qs, pk=pk) if pk else model()
    if relation and not pk:
        setattr(instance, relation + "_id", parent)
    custom_forms = {Author: AuthorForm, Edition: EditionForm, Identifier: IdentifierForm}
    Form = custom_forms.get(model) or forms.modelform_factory(model, fields=fields)
    form = Form(request.POST if request.method == "POST" else None, instance=instance)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if model is Copy:
                    work = Work.objects.select_for_update().get(pk=instance.edition.work_id)
                    if pk:
                        current = get_object_or_404(qs.select_for_update(), pk=pk)
                        changed = any(getattr(current, field) != getattr(instance, field)
                                      for field in ("state", "inventory", "location_id"))
                        if changed and copies_with_availability().filter(
                            Q(in_consultation=True) | Q(on_loan=True) | Q(reserved=True), pk=pk,
                        ).exists():
                            raise forms.ValidationError("Registe a devolução ou encerre a reserva antes de alterar o estado, inventário ou localização.")
                item = form.save()
                record(request.user, "collection", "Guardou registo", item.pk, kind=kind, fields=form.changed_data)
                if model is Copy and unpublish_if_unavailable(work, request.user):
                    messages.warning(request, "A obra voltou a rascunho porque já não tem um formato consultável.")
            if kind == "edicao":
                return redirect("manage_work", pk=item.work_id)
            if relation:
                return redirect("manage_work", pk=item.edition.work_id)
            return redirect("locations")
        except forms.ValidationError as error:
            form.add_error(None, error)
        except IntegrityError:
            form.add_error(None, "Já existe um registo com esses dados.")
    headings = {"autor": "Autor ou entidade", "edicao": "Dados da edição", "identificador": "Identificador bibliográfico"}
    return render(request, "form.html", {"form": form, "heading": headings.get(kind, "Registo do acervo"),
                                         "layout": "management/base.html", "edition_form": model is Edition})


@permission(EDITOR)
@never_cache
def import_collection(request):
    from .importing import preview, import_rows
    from hashlib import sha256
    rows, errors, content = [], [], ''

    def render_preview():
        return render(request, 'management/import_collection.html', {
            'rows': rows, 'errors': errors, 'csv': content, 'kinds': Work.Kind.choices,
        })

    if request.method == 'POST':
        content = request.POST.get('csv', '')
        uploaded = request.FILES.get('file') if request.POST.get('action') != 'confirm' else None
        if uploaded:
            try:
                content = uploaded.read(250001).decode('utf-8-sig')
            except UnicodeDecodeError:
                errors.append('Use um CSV em UTF-8.')
                return render_preview()
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        if len(content.encode('utf-8')) > 250000:
            errors = ['O CSV excede o tamanho permitido.']
        else:
            rows, errors = preview(content)
            digest = sha256(content.encode('utf-8')).hexdigest()
            if request.POST.get('action') == 'preview' and rows and not errors:
                request.session['collection_preview'] = digest
            if request.POST.get('action') == 'confirm' and rows and not errors:
                if request.session.pop('collection_preview', None) != digest:
                    errors.append('O CSV mudou ou não foi pré-visualizado. Pré-visualize novamente.')
                    return render_preview()
                try:
                    import_rows(rows, request.user)
                except forms.ValidationError as error:
                    errors.append(f'{error.messages[0]} Nenhuma linha foi importada.')
                except (IntegrityError, Location.DoesNotExist, Work.MultipleObjectsReturned, Edition.MultipleObjectsReturned):
                    errors.append('Conflito no acervo. Nenhuma linha foi importada.')
                else:
                    messages.success(request, f'{len(rows)} exemplares importados em obras em rascunho.')
                    return redirect('collection')
    return render_preview()


@permission(EDITOR)
@require_safe
@never_cache
def export_metadata(request):
    """Exportação local de metadados publicados; não publica externamente ficheiros ou utilizadores."""
    from django.http import JsonResponse
    records = []
    for edition in Edition.objects.filter(work__state=Work.State.PUBLISHED).select_related('work').prefetch_related('work__authors', 'work__subjects', 'identifiers'):
        work = edition.work
        records.append({'dc:title': work.title, 'dc:creator': [a.name for a in work.authors.all()],
                        'rovuma:metadata': edition_metadata(edition),
                        'dc:subject': [s.name for s in work.subjects.all()], 'dc:language': work.language,
                        'dc:type': work.kind, 'dc:publisher': edition.publisher, 'dc:date': str(edition.year or ''),
                        'dc:identifier': [{'scheme': i.scheme, 'value': i.value} for i in edition.identifiers.all()]})
    response = JsonResponse({'format': 'Dublin Core aligned JSON', 'records': records}, json_dumps_params={'ensure_ascii': False})
    response['Content-Disposition'] = 'attachment; filename="rovuma-metadados.json"'
    return response
