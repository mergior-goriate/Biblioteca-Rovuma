from functools import wraps
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.utils import timezone
from django.urls import reverse

EDITOR = "catalog.manage_collection"
MANAGEMENT_PERMISSIONS = (EDITOR, "accounts.manage_credential", "accounts.correct_number", "audit.view_event")


def has(user, permission):
    return bool(user.is_authenticated and user.is_active and user.state == user.State.ACTIVE and (user.user_permissions.filter(content_type__app_label=permission.split(".")[0], codename=permission.split(".")[1]).exists() or user.groups.filter(permissions__content_type__app_label=permission.split(".")[0], permissions__codename=permission.split(".")[1]).exists()))


def student(user):
    return bool(user.is_authenticated and user.is_active and user.state == user.State.ACTIVE
                and user.institutional_number and user.credential_until
                and user.credential_until >= timezone.localdate())


def can_manage(user):
    if not user.is_authenticated or not user.is_active or user.state != user.State.ACTIVE:
        return False
    from django.contrib.auth.models import Permission
    from django.db.models import Q
    scope = Q()
    for code in MANAGEMENT_PERMISSIONS:
        app, name = code.split(".")
        scope |= Q(content_type__app_label=app, codename=name)
    return Permission.objects.filter(scope).filter(
        Q(user=user) | Q(group__user=user)
    ).exists()


def administrative(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser or can_manage(user))


def student_login_allowed(user):
    # Expired credentials still allow viewing the renewal notice, never the collection.
    return bool(user.institutional_number and not administrative(user))


def require(predicate, *, login_url="login"):
    def decorate(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated or not request.user.is_active or request.user.state != request.user.State.ACTIVE:
                return redirect_to_login(request.get_full_path(), login_url=reverse(login_url))
            if not predicate(request.user):
                raise PermissionDenied
            return view(request, *args, **kwargs)
        return wrapped
    return decorate


def permission(code):
    return require(lambda user: has(user, code), login_url="management_login")


def navigation(request):
    user = request.user
    from circulation.models import Notice
    from circulation.inbox import eligible
    inbox = None
    if eligible(user):
        inbox = "management_inbox" if administrative(user) else "inbox"
    unread = Notice.objects.filter(recipient=user, read_at=None).count() if inbox else 0
    from django.conf import settings
    return {"institution_enabled": settings.INSTITUTION_ENABLED, "assistant_enabled": settings.ACADEMIC_ASSISTANT_ENABLED, "can_learn": student(user) or has(user, EDITOR) or has(user, "repository.submit_research"), "inbox_route": inbox, "notice_count": unread, "nav_student": student(user), "nav_editor": has(user, EDITOR),
            "nav_credential": has(user, "accounts.manage_credential"),
            "nav_correct": has(user, "accounts.correct_number"),
            "nav_audit": has(user, "audit.view_event")}
