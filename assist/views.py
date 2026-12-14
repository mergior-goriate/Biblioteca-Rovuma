from django import forms
from django.conf import settings
from django.db.models import Q
from django.db.models.functions import Substr, Trim
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.access import require, has, EDITOR
from accounts.throttling import admit
from catalog.views import allowed
from discovery.views import member
from documents.models import Version
from repository.models import Revision
from .engine import analyse
from .models import Source, Usage


def eligible(user):
    versions = Version.objects.filter(state="published", access_mode="download", loan_policy__isnull=True,
        document__edition__work__state="published", search_text__indexed__isnull=False).annotate(
        permit=Trim("search_text__authorization")).exclude(permit="").exclude(search_text__text="")
    revisions = Revision.objects.filter(Q(release=None) | Q(release__lte=timezone.localdate()),
        state="live", access="public", search_index__indexed__isnull=False).annotate(
        permit=Trim("search_index__authorization")).exclude(permit="").exclude(search_index__text="")
    if not allowed(user):
        versions = versions.none()
    for row in versions.select_related("document__edition__work", "search_text").defer("search_text__text"):
        if not row.permit.strip() or not row.authorization.strip():
            continue
        edition = row.document.edition
        yield f"v{row.pk}", (row, row.search_text.indexed, edition.work.title, edition.label)
    for row in revisions.select_related("search_index").defer("search_index__text"):
        if not row.permit.strip():
            continue
        yield f"r{row.pk}", (row, row.search_index.indexed, row.title, f"Revisão {row.number}")


def document(key, entry):
    row, indexed, title, label = entry
    if key.startswith("v"):
        edition = row.document.edition
        authors = ", ".join(edition.work.authors.values_list("name", flat=True))
        year = edition.year
        url = reverse("work", args=[edition.work_id])
        index = row.search_text
    else:
        authors, year = row.authors, row.year
        url = reverse("deposit", args=[row.deposit_id])
        index = row.search_index
    text = type(index).objects.filter(pk=index.pk, indexed=indexed).annotate(
        sample=Substr("text", 1, 60000)).values_list("sample", flat=True).first()
    return dict(key=key, title=title, label=label, authors=authors, year=year, url=url, text=text or "")


class Query(forms.Form):
    mode = forms.ChoiceField(label="Tarefa", choices=[
        ("search", "Pesquisa semântica"), ("ask", "Perguntar às fontes"),
        ("summary", "Resumo por excertos"), ("concepts", "Extrair conceitos"),
        ("keywords", "Palavras-chave"), ("explain", "Explicar um conceito"),
        ("reading", "Sugerir leituras"), ("references", "Recomendar bibliografia"),
        ("strategy", "Construir estratégia de pesquisa"), ("compare", "Comparar dois documentos")])
    q = forms.CharField(label="Pergunta ou tema", required=False, max_length=200)
    sources = forms.MultipleChoiceField(label="Fontes autorizadas", required=False,
                                       widget=forms.CheckboxSelectMultiple)

    def clean(self):
        data = super().clean()
        keys = list(dict.fromkeys(data.get("sources", [])))
        if len(keys) > 12 or (data.get("mode") == "compare" and len(keys) != 2):
            raise forms.ValidationError("Escolha duas fontes para comparar e até doze para as outras tarefas.")
        if not data.get("q") and data.get("mode") not in ("compare", "summary", "keywords", "concepts"):
            raise forms.ValidationError("Escreva uma pergunta ou tema.")
        data["sources"] = keys
        return data


@never_cache
@require(member)
@require_http_methods(["GET", "POST"])
def assistant(request):
    if not settings.ACADEMIC_ASSISTANT_ENABLED:
        raise Http404
    curator = has(request.user, EDITOR) and has(request.user, "assist.authorize_source")
    entries = dict(eligible(request.user))
    active = {("v" + str(s.version_id) if s.version_id else "r" + str(s.revision_id)): s
              for s in Source.objects.filter(active=True)}
    available = {k: v for k, v in entries.items() if k in active and active[k].indexed == v[1]}
    post = request.method == "POST"
    if post and "grant" in request.POST:
        if not curator:
            return HttpResponseForbidden()
        key = request.POST["grant"]
        ref = request.POST.get("reference", "").strip()
        if request.POST.get("revoke") and key in active:
            item = active[key]
            item.active = False
            item.save(update_fields=["active", "changed"])
        elif key in entries and 1 <= len(ref) <= 240:
            row, indexed, *_ = entries[key]
            Source.objects.update_or_create(**{"version" if key.startswith("v") else "revision": row},
                defaults=dict(indexed=indexed, reference=ref, operator=request.user, active=True))
        else:
            return HttpResponse("Verifique a fonte e a autorização.", status=400)
        return redirect("assistant")
    form = Query(request.POST if post else None)
    form.fields["sources"].choices = [(k, f"{v[2]} · {v[3]} · {k[:9]}") for k, v in available.items()]
    results, note, task = [], "", ""
    if form.is_valid():
        if not admit(request, "assist", 30):
            return HttpResponse("Limite atingido. Tente novamente mais tarde.", status=429)
        data = form.cleaned_data
        mode = data["mode"]
        keys = data["sources"] or list(available)[:12]
        if len(available) > 12 and not data["sources"]:
            form.add_error(None, "Seleccione até doze fontes para limitar a pesquisa.")
        else:
            results, note = analyse([document(k, available[k]) for k in keys], mode, data["q"])
            task = dict(form.fields["mode"].choices)[mode]
            Usage.objects.create(mode=mode, sources=len(keys), results=len(results))
    return render(request, "assist.html", dict(form=form, results=results, task=task, note=note,
        curator=curator, entries=entries if curator else {}, available=available,
        obsolete=set(active)-set(entries) if curator else set()))
