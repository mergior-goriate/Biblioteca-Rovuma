from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.access import EDITOR, permission, require, student
from documents.views import read_permission, version_for
from .models import Bookmark, PageNote, Progress


@require(read_permission)
@never_cache
def reader(request, pk):
    return render_reader(request, pk)


@permission(EDITOR)
def preview(request, pk):
    return render_reader(request, pk, editorial=True)


def render_reader(request, pk, editorial=False):
    version = version_for(request.user, pk)
    work = version.document.edition.work
    editorial = editorial or version.state != version.State.PUBLISHED or work.state != work.State.PUBLISHED
    personal = student(request.user) and not editorial
    if personal and request.method == "GET":
        from documents.metrics import count_access
        count_access(version, "readers")
        from office.models import track
        track(request.user, version, "opens")
    progress = Progress.objects.filter(user=request.user, version=version).first() if personal else None
    try:
        page = max(1, min(version.pages, int(request.GET.get("pagina", progress.page if progress else 1))))
    except ValueError:
        page = 1
    return render(request, "reader.html", {"version": version, "work": work, "page": page, "personal": personal,
                                            "editorial": editorial, "note_limit": PageNote.MAX_LENGTH})


@require(student)
@require_POST
@never_cache
def update(request, pk):
    version = version_for(request.user, pk)
    if version.state != version.State.PUBLISHED or version.document.edition.work.state != "published":
        return JsonResponse({"error": "Versão indisponível."}, status=404)
    try:
        page = int(request.POST.get("page", "0"))
    except ValueError:
        page = 0
    if not 1 <= page <= version.pages:
        return JsonResponse({"error": "Página inválida."}, status=400)
    action = request.POST.get("action", "progress")
    notes = PageNote.objects.filter(user=request.user, version=version, page=page)
    if action == "mark":
        Bookmark.objects.get_or_create(user=request.user, version=version, page=page)
    elif action == "unmark":
        Bookmark.objects.filter(user=request.user, version=version, page=page).delete()
    elif action == "progress":
        Progress.objects.update_or_create(user=request.user, version=version, defaults={"page": page})
    elif action == "save_note":
        text = request.POST.get("text", "").strip()
        if not text or len(text) > PageNote.MAX_LENGTH or "\x00" in text:
            return JsonResponse({"error": f"Escreva uma nota válida com até {PageNote.MAX_LENGTH} caracteres."}, status=400)
        PageNote.objects.update_or_create(user=request.user, version=version, page=page, defaults={"text": text})
        return JsonResponse({"note": text})
    elif action == "delete_note":
        notes.delete()
        return JsonResponse({"note": ""})
    else:
        return JsonResponse({"error": "Acção inválida."}, status=400)
    result = {"page": page, "marked": Bookmark.objects.filter(user=request.user, version=version, page=page).exists()}
    if action == "progress":
        result["note"] = notes.values_list("text", flat=True).first() or ""
    return JsonResponse(result)
