from django.core.paginator import Paginator
from django.shortcuts import render

from accounts.access import EDITOR, has, permission
from .models import Event


def visible_events(user):
    areas = []
    if has(user, EDITOR):
        areas.extend(["collection", "office"])
    if has(user, "learning.coordinate"):
        areas.append("learning")
    if has(user, "repository.review_research"):
        areas.append("repository")
    if has(user, "accounts.manage_credential") or has(user, "accounts.correct_number"):
        areas.append("credential")
    return Event.objects.filter(area__in=areas).select_related("actor").order_by("-created", "-pk")


@permission("audit.view_event")
def events(request):
    events = visible_events(request.user)
    from .filters import AuditFilter
    form = AuditFilter(request.GET)
    if form.is_valid():
        for key, value in form.cleaned_data.items():
            if value:
                events = events.filter(**{key:value})
    else:
        events = events.none()
    return render(request, "audit.html", {"form":form, "page": Paginator(events, 50).get_page(request.GET.get("page"))})
