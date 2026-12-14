from django.contrib.auth import views as auth
from django.http import HttpResponsePermanentRedirect
from django.urls import include, path, re_path, reverse_lazy

from accounts import views as account
from audit.views import events
from discovery.views import discover
from assist.views import assistant
from office.views import office
from bridge import api, identity
from circulation import views as circulation
from circulation.reports import report
from circulation import operations
from circulation.inbox import management_inbox, student_inbox
from catalog import views as catalog, academic, research
from documents import views as document, loans
from reading import views as reading
from management import views as management


def redirect_legacy_management(request, route=None):
    target = "/gestao-biblioteca/" + (route or "")
    query = request.get_full_path().partition("?")[2]
    if query:
        target += "?" + query
    return HttpResponsePermanentRedirect(target, preserve_request=True)


urlpatterns = [
    path("gestao-biblioteca/indicadores/", office, name="office"),
    path("assistente/", assistant, name="assistant"),
    path("cursos/", include("learning.urls")),
    path("laboratorio/", include("lab.urls")),
    path("descoberta/", discover, name="discover"),
    path("repositorio/", include("repository.urls")),
    path("gestao-biblioteca/politicas/", operations.policies, name="policies"),
    path("gestao-biblioteca/comprovativo/<int:pk>/", operations.receipt, name="receipt"),
    path("api/v1/obras/", api.works, name="api_works"),
    path("api/v1/obras/<int:pk>/", api.works, name="api_work"),
    path("api/v1/openapi.json", api.schema, name="api_schema"),
    path("api/v1/", api.guide, name="api_guide"),
    path("institucional/entrar/", identity.start, name="institution_start"),
    path("institucional/retorno/", identity.callback, name="institution_callback"),
    path("", catalog.home, name="home"),
    path("portal/", catalog.portal, name="portal"),
    path("conta/cadastrar/", account.register_student, name="register_student"),
    path("equipa/entrar/", account.AcademicLogin.as_view(), name="academic_login"),
    path("entrar/", account.LocalLogin.as_view(), name="login"),
    path("sair/", account.sign_out, name="logout"),
    path("conta/activar/<str:token>/", account.activate, name="activate"),
    path("conta/recuperar/", account.LocalReset.as_view(), name="password_reset"),
    path("conta/recuperar/enviado/", auth.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("conta/recuperar/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(token_generator=account.ResetToken()), name="password_reset_confirm"),
    path("conta/recuperar/concluido/", auth.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("conta/senha/", account.LocalChange.as_view(), name="password_change"),
    path("conta/senha/guardada/", auth.PasswordChangeDoneView.as_view(), name="password_change_done"),
    path("informacao/<slug:topic>/", account.portal_info, name="portal_info"),
    path("perfil/", account.profile, name="profile"),
    path("perfil/foto/", account.profile_photo, name="profile_photo"),
    path("academica/", academic.academic_portal, name="academic_portal"),
    path("academica/unidade/<int:pk>/obras/", academic.scoped_works, name="academic_works"),
    path("academica/minha/", academic.my_academic, name="my_academic"),
    path("gestao-biblioteca/academica/funcoes/", academic.memberships, name="academic_memberships"),
    path("gestao-biblioteca/academica/funcoes/<int:pk>/retirar/", academic.revoke_membership, name="academic_revoke"),
    path("gestao-biblioteca/academica/", academic.units, name="academic_manage"),
    path("gestao-biblioteca/academica/<int:pk>/", academic.units, name="academic_edit"),
    path("gestao-biblioteca/consultas/", academic.consultations, name="consultations"),
    path("gestao-biblioteca/emprestimos-fisicos/", circulation.desk, name="physical_desk"),
    path("gestao-biblioteca/emprestimos-fisicos/entregar/", circulation.issue, name="physical_issue"),
    path("gestao-biblioteca/emprestimos-fisicos/<int:pk>/renovar/", circulation.renew, name="physical_renew"),
    path("gestao-biblioteca/emprestimos-fisicos/<int:pk>/devolver/", circulation.receive, name="physical_return"),
    path("leituras/emprestimos-fisicos/", circulation.history, name="physical_history"),
    path("leituras/reservar/<int:edition_id>/<int:location_id>/", circulation.reserve, name="reserve_edition"),
    path("leituras/reservas/<int:pk>/cancelar/", circulation.cancel, name="cancel_reservation"),
    path("notificacoes/", student_inbox, name="inbox"),
    path("gestao-biblioteca/notificacoes/", management_inbox, name="management_inbox"),
    path("leituras/avisos/<int:pk>/ler/", circulation.mark_read, name="read_notice"),
    path("gestao-biblioteca/reservas/", circulation.pending, name="desk_reservations"),
    path("gestao-biblioteca/circulacao/relatorio/", report, name="circulation_report"),
    path("gestao-biblioteca/consultas/<int:pk>/devolver/", academic.return_copy, name="return_copy"),
    path("bases-de-dados/", research.research, name="research"),
    path("bases-de-dados/internet-archive/<str:identifier>/", research.archive_reader, name="archive_reader"),
    path("bases-de-dados/internet-archive/<str:identifier>/pdf/", research.archive_pdf, name="archive_pdf"),
    path("catalogo/", catalog.catalogue, name="catalogue"),
    path("obra/<int:pk>/", catalog.detail, name="work"),
    path("obra/<int:pk>/capa/", catalog.cover, name="cover"),
    path("obra/<int:pk>/edicao/<int:edition_pk>/exportar/<slug:format>/", catalog.export_bibliography, name="work_bibliography"),
    path("obra/<int:pk>/guardar/", catalog.save_work, name="save_work"),
    path("leituras/", catalog.library, name="library"),
    path("leituras/notas/", catalog.notebook, name="notebook"),
    path("emprestimo/<uuid:pk>/", loans.loan_page, name="loan_page"),
    path("emprestimo/<uuid:pk>/requisitar/", loans.borrow, name="loan_borrow"),
    path("emprestimo/<uuid:pk>/devolver/", loans.give_back, name="loan_return"),
    path("gestao-biblioteca/emprestimo/<uuid:pk>/", loans.configure, name="loan_configure"),
    path("ler/<uuid:pk>/", reading.reader, name="reader"),
    path("ler/<uuid:pk>/progresso/", reading.update, name="reading_update"),
    path("documento/<uuid:pk>/pdf/", document.pdf, name="pdf"),
    path("documento/<uuid:pk>/descarregar/", document.download, name="download"),
    path("gestao-biblioteca/palavra-passe/", account.LocalChange.as_view(management_area=True, success_url=reverse_lazy("management")), name="management_password"),
    path("gestao-biblioteca/entrar/", account.ManagementLogin.as_view(), name="management_login"),
    path("gestao-biblioteca/sair/", account.sign_out, {"destination": "management_login"}, name="management_logout"),
    path("gestao-biblioteca/pre-visualizar/<uuid:pk>/", reading.preview, name="reader_preview"),
    path("gestao-biblioteca/", management.dashboard, name="management"),
    path("gestao-biblioteca/documentos/", management.document_queue, name="document_queue"),
    path("gestao-biblioteca/obras/", catalog.collection, name="collection"),
    path("gestao-biblioteca/obras/metadados/", catalog.export_metadata, name="export_metadata"),
    path("gestao-biblioteca/obras/importar/", catalog.import_collection, name="import_collection"),
    path("gestao-biblioteca/obras/nova/", catalog.edit_work, name="new_work"),
    path("gestao-biblioteca/obras/nova/digital/", catalog.edit_work, {"upload_document": True}, name="new_digital_work"),
    path("gestao-biblioteca/obras/<int:pk>/", catalog.manage_work, name="manage_work"),
    path("gestao-biblioteca/obras/<int:pk>/editar/", catalog.edit_work, name="edit_work"),
    path("gestao-biblioteca/obras/<int:pk>/estado/", catalog.work_state, name="work_state"),
    path("gestao-biblioteca/coleccoes/", catalog.manage_collections, name="manage_collections"),
    path("gestao-biblioteca/coleccoes/nova/", catalog.edit_collection, name="new_collection"),
    path("gestao-biblioteca/coleccoes/<int:pk>/editar/", catalog.edit_collection, name="edit_collection"),
    path("gestao-biblioteca/exemplares/", catalog.inventory, name="inventory"),
    path("gestao-biblioteca/localizacoes/", catalog.locations, name="locations"),
    path("gestao-biblioteca/registo/<slug:kind>/", catalog.edit_related, name="new_location"),
    path("gestao-biblioteca/registo/<slug:kind>/editar/<int:pk>/", catalog.edit_related, name="edit_location"),
    path("gestao-biblioteca/registo/<slug:kind>/<int:parent>/", catalog.edit_related, name="new_related"),
    path("gestao-biblioteca/registo/<slug:kind>/<int:parent>/<int:pk>/", catalog.edit_related, name="edit_related"),
    path("gestao-biblioteca/carregar/<int:pk>/", document.upload_page, name="upload"),
    path("gestao-biblioteca/carregar/<int:pk>/iniciar/", document.start_upload, name="start_upload"),
    path("gestao-biblioteca/partes/<uuid:upload_id>/", document.chunks, name="upload_chunks"),
    path("gestao-biblioteca/documento/<uuid:pk>/", document.editorial, name="editorial"),
    path("gestao-biblioteca/estudantes/", account.students, name="students"),
    path("gestao-biblioteca/estudantes/<int:pk>/", account.credential, name="credential"),
    path("gestao-biblioteca/estudantes/<int:pk>/corrigir/", account.correct, name="correct"),
    path("gestao-biblioteca/importar/", account.imports, name="imports"),
    path("gestao-biblioteca/importar/<int:pk>/", account.import_preview, name="import_preview"),
    path("gestao-biblioteca/auditoria/", events, name="audit"),
    re_path(r"^gestao(?:/(?P<route>.*))?$", redirect_legacy_management),
]
