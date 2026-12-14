from django.contrib.auth.models import Group, Permission

ROLES = {
    "bibliotecario": ("catalog.manage_collection", "accounts.manage_credential", "audit.view_event"),
    "administrador": ("catalog.manage_collection", "accounts.manage_credential", "accounts.correct_number", "audit.view_event"),
    "tecnico": (),
    "coordenador_cursos": ("learning.coordinate",),
    "curador_assistente": ("assist.authorize_source",),
    "instrutor": ("learning.teach",),
    "certificacao": ("learning.certify",),
    "docente": ("repository.submit_research",),
    "investigador": ("repository.submit_research",),
    "revisor": ("repository.review_research",),
    "circulacao": ("circulation.manage_physical_loans",),
    "correccao": ("accounts.correct_number",),
}


def ensure_role(name):
    group, _ = Group.objects.get_or_create(name=name)
    permissions = []
    for code in ROLES[name]:
        app, codename = code.split(".")
        permissions.append(Permission.objects.get(content_type__app_label=app, codename=codename))
    group.permissions.set(permissions)
    return group
