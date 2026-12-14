from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.access import administrative, can_manage, has, require, student
from learning.models import Preferences
from .models import Notice


def eligible(user):
    return student(user) or can_manage(user) or has(user, "repository.submit_research")


class Channels(forms.ModelForm):
    class Meta:
        model = Preferences
        fields = ("mail", "news")


@require_http_methods(["GET", "POST"])
def inbox(request):
    user = request.user
    staff = administrative(user)
    if staff != (request.resolver_match.url_name == "management_inbox"):
        raise PermissionDenied
    rows = Notice.objects.filter(recipient=user)
    prefs = Preferences.objects.filter(user=user).first() or Preferences(user=user)
    action = request.POST.get("action")
    form = Channels(request.POST if action == "preferences" else None, instance=prefs)
    if not student(user):
        form.fields.pop("news")
    if request.method == "POST":
        if action == "read":
            key = request.POST.get("notice", "")
            if not key.isdecimal() or len(key) > 18:
                return HttpResponseBadRequest()
            row = get_object_or_404(rows, pk=key)
            rows.filter(pk=row.pk, read_at=None).update(read_at=timezone.now())
        elif action == "all":
            rows.filter(read_at=None).update(read_at=timezone.now())
        elif action == "preferences" and form.is_valid():
            form.save()
            messages.success(request, "Preferências de notificações guardadas.")
        else:
            return HttpResponseBadRequest()
        return redirect(request.get_full_path())
    unread = request.GET.get("filter") == "unread"
    if unread:
        rows = rows.filter(read_at=None)
    return render(request, "circulation/inbox.html", {
        "layout": "management/base.html" if staff else "portal_base.html",
        "page": Paginator(rows, 20).get_page(request.GET.get("page")),
        "only_unread": unread, "channels": form, "verified": bool(user.verified_email),
        "enabled": settings.CIRCULATION_NOTICES_ENABLED,
        "mail_enabled": settings.CIRCULATION_EMAIL_ENABLED,
    })


student_inbox = require(eligible)(inbox)
management_inbox = require(can_manage, login_url="management_login")(inbox)
