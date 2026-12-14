import csv
import hashlib
import logging
import secrets
from datetime import timedelta
from smtplib import SMTPException

from django import forms
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.contrib.auth.views import LoginView, PasswordChangeView, PasswordResetView, redirect_to_login
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import BooleanField, Case, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_http_methods
from django.views.csrf import csrf_failure as default_csrf_failure

from audit.models import record
from .access import administrative, student_login_allowed, can_manage, has, permission, require, student
from .importing import validate_number, validate_rows
from django.http import Http404, HttpResponse

from .appearance import AppearanceForm
from .models import ImportBatch, ProfileAppearance, User
from .throttling import admit

logger = logging.getLogger(__name__)


class LocalAuthenticationForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        if not user.is_active or user.state != User.State.ACTIVE or user.identity_source != User.Identity.LOCAL:
            raise self.get_invalid_login_error()


class ThrottledFormView:
    def post(self, request, *args, **kwargs):
        if not admit(request, self.rate_scope, self.rate_limit):
            form = self.get_form_class()()
            response = self.render_to_response(self.get_context_data(form=form, limited=True), status=429)
            response["Retry-After"] = "900"
            return response
        return super().post(request, *args, **kwargs)


class StudentAuthenticationForm(LocalAuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Número institucional"
        self.fields["username"].widget.attrs["autocomplete"] = "section-estudante username"
        self.fields["password"].widget.attrs["autocomplete"] = "section-estudante current-password"

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not student_login_allowed(user):
            raise self.get_invalid_login_error()


class AcademicAuthenticationForm(LocalAuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if administrative(user) or user.institutional_number:
            raise self.get_invalid_login_error()


class LocalLogin(ThrottledFormView, LoginView):
    template_name = "registration/login.html"
    authentication_form = StudentAuthenticationForm
    next_page = reverse_lazy("portal")
    rate_scope = "login"
    rate_limit = 20

    def get_redirect_url(self):
        return ""

    def form_valid(self, form):
        if self.request.user.is_authenticated:
            raise PermissionDenied
        return super().form_valid(form)


class StudentRegistrationForm(forms.Form):
    number = forms.CharField(label="Número de estudante", max_length=64)
    email = forms.EmailField(label="E-mail para receber a ligação de activação", max_length=254)

    def clean_number(self):
        number = User.normalize_username(self.cleaned_data["number"])
        validate_number(number)
        return number


@never_cache
@require_http_methods(["GET", "POST"])
def register_student(request):
    if request.user.is_authenticated:
        return redirect("portal")
    form = StudentRegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if not admit(request, "student_registration", 10):
            return render(request, "registration/register_student.html", {"form": form, "limited": True}, status=429)
        if form.is_valid():
            number = form.cleaned_data["number"]
            existing = User.objects.filter(Q(username=number) | Q(institutional_number=number))
            if not existing.exists():
                try:
                    with transaction.atomic():
                        User.objects.create_user(
                            username=number, institutional_number=number,
                            email=form.cleaned_data["email"],
                            state=User.State.PENDING, is_active=False,
                        )
                except IntegrityError:
                    if not existing.exists():
                        raise
            messages.info(request, "Se o pedido for aprovado após a confirmação da matrícula, receberá uma ligação de activação no e-mail indicado.")
            return redirect("login")
    return render(request, "registration/register_student.html", {"form": form})


class AcademicLogin(LocalLogin):
    template_name = "registration/academic_login.html"
    authentication_form = AcademicAuthenticationForm


class ManagementAuthenticationForm(LocalAuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not can_manage(user):
            raise self.get_invalid_login_error()


class ManagementLogin(ThrottledFormView, LoginView):
    rate_scope = "management-login"
    rate_limit = 20
    template_name = "management/login.html"
    authentication_form = ManagementAuthenticationForm
    next_page = reverse_lazy("management")

    def get_redirect_url(self):
        from django.urls import Resolver404, resolve
        target = super().get_redirect_url()
        path = target.partition("?")[0]
        if path.startswith("/gestao-biblioteca/"):
            try:
                if resolve(path).url_name != "management_login":
                    return target
            except Resolver404:
                pass
        return ""

    def get(self, request, *args, **kwargs):
        if can_manage(request.user):
            destination = self.get_success_url()
            if destination.split("?", 1)[0].rstrip("/") == request.path.rstrip("/"):
                destination = self.get_default_redirect_url()
            return redirect(destination)
        return super().get(request, *args, **kwargs)


@require_POST
def sign_out(request, *, destination="login"):
    logout(request)
    return redirect(destination)


class ResetToken(PasswordResetTokenGenerator):
    def _make_hash_value(self, user, timestamp):
        return f"{super()._make_hash_value(user, timestamp)}:{user.session_version}:{user.verified_email}"


class VerifiedEmailResetForm(PasswordResetForm):
    def get_users(self, email):
        users = User.objects.filter(
            verified_email__iexact=email,
            is_active=True,
            state=User.State.ACTIVE,
            identity_source=User.Identity.LOCAL,
        ).exclude(password="")
        return (user for user in users.iterator() if user.has_usable_password())

    def send_mail(self, subject_template_name, email_template_name, context,
                  from_email, to_email, html_email_template_name=None):
        verified_email = context["user"].verified_email
        return super().send_mail(
            subject_template_name, email_template_name,
            {**context, "email": verified_email}, from_email, verified_email,
            html_email_template_name=html_email_template_name,
        )


class LocalReset(ThrottledFormView, PasswordResetView):
    rate_scope = "reset"
    rate_limit = 12
    template_name = "registration/password_reset_form.html"
    subject_template_name = "registration/reset_subject.txt"
    email_template_name = "registration/password_reset_email.html"
    success_url = reverse_lazy("password_reset_done")
    token_generator = ResetToken()
    form_class = VerifiedEmailResetForm


class LocalChange(PasswordChangeView):
    def form_valid(self, form):
        from circulation.queue import notify
        response = super().form_valid(form)
        notify(self.request.user.pk, f"account:password:{secrets.token_hex(16)}",
               "A palavra-passe da sua conta foi alterada.")
        return response

    template_name = "registration/password_change_form.html"
    management_area = False
    success_url = reverse_lazy("password_change_done")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.management_area:
            context["layout"] = "management/base.html"
        return context

    def dispatch(self, request, *args, **kwargs):
        if self.management_area and not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), login_url=reverse_lazy("management_login"))
        if self.management_area and not can_manage(request.user):
            raise PermissionDenied
        if request.user.is_authenticated and request.user.identity_source != User.Identity.LOCAL:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


@require(lambda u: student(u) or has(u, "catalog.manage_collection"))
@require_http_methods(["GET", "POST"])
def profile(request):
    user = request.user
    name = user.portal_identity["custom_name"]
    form = AppearanceForm(
        request.POST if request.method == "POST" else None,
        request.FILES or None, initial={"display_name": name},
    )
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        changes = {"display_name": data["display_name"]}
        if data["photo"] or data["remove_photo"]:
            changes["photo"] = data["photo"] or b""
        ProfileAppearance.objects.update_or_create(user=user, defaults=changes)
        messages.success(request, "Perfil actualizado.")
        return redirect("profile")
    return render(request, "profile.html", {
        "profile_form": form,
        **user.portal_identity,
    })


@require(lambda u: student(u) or has(u, "catalog.manage_collection"))
@require_http_methods(["GET", "HEAD"])
def profile_photo(request):
    photo = ProfileAppearance.objects.filter(user=request.user).values_list("photo", flat=True).first()
    if not photo:
        raise Http404
    return HttpResponse(bytes(photo), content_type="image/jpeg", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })


@never_cache
def csrf_failure(request, reason=""):
    if request.resolver_match and request.resolver_match.url_name == "activate":
        return render(request, "registration/activation_retry.html", status=403)
    return default_csrf_failure(request, reason=reason)


@never_cache
@require_http_methods(["GET", "POST"])
def activate(request, token):
    digest = hashlib.sha256(token.encode()).hexdigest()
    eligible = User.objects.filter(activation_token_hash=digest, activation_expires__gt=timezone.now(),
                                   state=User.State.PENDING, is_active=False, identity_source=User.Identity.LOCAL)
    with transaction.atomic():
        user = get_object_or_404(eligible.select_for_update() if request.method == "POST" else eligible)
        form = SetPasswordForm(user, request.POST if request.method == "POST" else None)
        if request.method == "POST" and form.is_valid():
            user = form.save(commit=False)
            user.state = User.State.ACTIVE
            user.is_active = True
            user.activation_token_hash = ""
            user.activation_expires = None
            user.session_version += 1
            user.save()
            destination = "management_login" if administrative(user) else ("login" if user.institutional_number else "academic_login")
            messages.success(request, "Palavra-passe guardada. Já pode iniciar sessão.")
            return redirect(destination)
    return render(request, "registration/activate.html", {"account": user, "form": form})


@require(lambda user: has(user, "accounts.manage_credential") or has(user, "accounts.correct_number"),
         login_url="management_login")
def students(request):
    q = request.GET.get("q", "").strip()[:64]
    state = request.GET.get("estado", "")
    qs = User.objects.filter(institutional_number__isnull=False)
    if q:
        qs = qs.filter(institutional_number__icontains=q)
    active = Q(state=User.State.ACTIVE, is_active=True)
    valid = Q(credential_until__gte=timezone.localdate())
    if state == "active":
        qs = qs.filter(active & valid)
    elif state == "expired":
        qs = qs.filter(active & ~valid)
    elif state in (User.State.PENDING, User.State.SUSPENDED):
        qs = qs.filter(state=state)
    else:
        state = ""
    states = (("active", "Credenciamento válido"), ("pending", "Pendentes de activação"),
              ("expired", "Sem credenciamento válido"), ("suspended", "Suspensas"))
    qs = qs.annotate(has_current_credential=Case(When(active & valid, then=Value(True)),
                                                default=Value(False), output_field=BooleanField()))
    page = Paginator(qs.order_by("username"), 30).get_page(request.GET.get("page"))
    return render(request, "students.html", {"page": page, "q": q, "state": state, "states": states})



class CredentialRenewalForm(forms.Form):
    validity = forms.DateField(label="Nova data de validade", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"), input_formats=["%Y-%m-%d"])
    reason = forms.CharField(label="Referência ou justificação da validação institucional", max_length=500, widget=forms.Textarea(attrs={"rows": 3}))
    confirmed = forms.BooleanField(label="Confirmo que a Universidade validou a situação académica e a data indicada.")

    def clean_validity(self):
        value = self.cleaned_data["validity"]
        if value < timezone.localdate():
            raise forms.ValidationError("A nova validade não pode ser anterior à data de hoje.")
        return value


def send_student_activation(request, email, link):
    try:
        sent = send_mail(
            "Active a sua conta na Biblioteca Rovuma FC",
            "A Biblioteca aprovou o seu pedido de cadastro. Abra a ligação para definir "
            f"a sua palavra-passe:\n\n{link}\n\n"
            "A ligação expira em 30 minutos e pode ser utilizada uma vez.",
            None,
            [email],
        )
    except (OSError, SMTPException):
        logger.warning("Falhou o envio de uma ligação de activação de estudante.")
        sent = 0
    if sent:
        messages.success(request, "Ligação de activação enviada para o e-mail do estudante.")
    else:
        messages.error(request, "Não foi possível enviar o e-mail. Pode voltar a emitir a activação para tentar novamente.")


@permission("accounts.manage_credential")
@never_cache
def credential(request, pk):
    accounts = User.objects.filter(institutional_number__isnull=False)
    account = get_object_or_404(accounts, pk=pk)
    activation_link = None
    renewal_form = CredentialRenewalForm()
    if request.method == "POST":
        action = request.POST.get("action")
        reason = request.POST.get("reason", "").strip()
        with transaction.atomic():
            account = get_object_or_404(accounts.select_for_update(), pk=pk)
            if action == "renew":
                renewal_form = CredentialRenewalForm(request.POST)
                if not account.is_active or account.state != User.State.ACTIVE or not account.institutional_number:
                    messages.error(request, "A renovação não activa nem reactiva contas. Confirme primeiro o estado do estudante.")
                elif renewal_form.is_valid():
                    expiry = renewal_form.cleaned_data["validity"]
                    previous = account.credential_until
                    if previous and expiry <= previous:
                        renewal_form.add_error("validity", "A nova validade deve ser posterior à validade actual.")
                    else:
                        account.credential_until = expiry
                        account.save(update_fields=["credential_until"])
                        from circulation.queue import notify
                        notify(account.pk, f"account:renew:{expiry}",
                               f"Credenciamento renovado até {expiry:%d/%m/%Y}.")
                        record(request.user, "credential", "Renovou credenciamento", account.pk,
                               previous_validity=previous.isoformat() if previous else None,
                               new_validity=expiry.isoformat(), reason=renewal_form.cleaned_data["reason"])
                        messages.success(request, "Credenciamento renovado. O estudante pode consultar o catálogo até à data indicada.")
                        return redirect("credential", pk=pk)
                return render(request, "credential_rebuilt.html", {"account": account, "renewal_form": renewal_form, "activation_link": None})
            transitions = {"suspend": (User.State.ACTIVE, User.State.SUSPENDED),
                           "resume": (User.State.SUSPENDED, User.State.ACTIVE)}
            if action in transitions and reason and account.is_active and account.state == transitions[action][0]:
                account.state = transitions[action][1]
                account.session_version += 1
                account.save(update_fields=["state", "session_version"])
                from circulation.queue import notify
                notify(account.pk, f"account:{account.session_version}", "O estado da sua conta foi alterado.")
                record(request.user, "credential", action, account.pk, reason=reason)
                return redirect("credential", pk=pk)
            if action == "activate" and reason and account.state == User.State.PENDING and not account.is_active and account.identity_source == User.Identity.LOCAL:
                if account.credential_until is None or account.email:
                    validity_form = CredentialRenewalForm(request.POST)
                    if not validity_form.is_valid():
                        return render(request, "credential_rebuilt.html", {
                            "account": account, "renewal_form": renewal_form,
                            "initial_validity_form": validity_form,
                        })
                    account.credential_until = validity_form.cleaned_data["validity"]
                token = secrets.token_urlsafe(32)
                account.activation_token_hash = hashlib.sha256(token.encode()).hexdigest()
                account.activation_expires = timezone.now() + timedelta(minutes=30)
                account.save(update_fields=["activation_token_hash", "activation_expires", "credential_until"])
                record(request.user, "credential", "Emitiu activação", account.pk, reason=reason)
                activation_link = request.build_absolute_uri(reverse_lazy("activate", kwargs={"token": token}))
                if account.email:
                    transaction.on_commit(lambda: send_student_activation(request, account.email, activation_link))
                    return redirect("credential", pk=pk)
            else:
                messages.error(request, "Confirme o estado da conta e indique a justificação para confirmar a identidade, suspender ou reactivar.")
    return render(request, "credential_rebuilt.html", {
        "account": account, "activation_link": activation_link, "renewal_form": renewal_form,
        "initial_validity_form": (
            CredentialRenewalForm(initial={"validity": account.credential_until})
            if account.credential_until is None or account.email else None
        ),
    })


@permission("accounts.correct_number")
def correct(request, pk):
    accounts = User.objects.filter(institutional_number__isnull=False)
    account = get_object_or_404(accounts, pk=pk)
    if request.method == "POST":
        number = request.POST.get("number", "").strip()
        reason = request.POST.get("reason", "").strip()
        try:
            validate_number(number)
            if not reason:
                raise ValidationError("Indique a justificação.")
            with transaction.atomic():
                account = get_object_or_404(accounts.select_for_update(), pk=pk)
                account.institutional_number = number
                account.username = number
                account.session_version += 1
                account.activation_token_hash = ""
                account.activation_expires = None
                account.save()
                from circulation.queue import notify
                notify(account.pk, f"account:{account.session_version}", "O seu número institucional foi corrigido.")
                record(request.user, "credential", "Corrigiu número", account.pk, reason=reason)
            return redirect("students")
        except IntegrityError:
            messages.error(request, "O número já está associado a outra conta.")
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
    return render(request, "correct_rebuilt.html", {"account": account})


@permission("accounts.manage_credential")
def imports(request):
    if request.method == "POST":
        source = request.POST.get("source", "").strip()
        uploaded = request.FILES.get("file")
        if not source or len(source) > 255 or not uploaded or uploaded.size > 2 * 1024 * 1024:
            messages.error(request, "Indique a origem e escolha um CSV de até 2 MiB.")
        else:
            try:
                payload = uploaded.read().decode("utf-8-sig")
                validate_rows(payload)
                batch = ImportBatch.objects.create(source=source, operator=request.user, payload=payload)
                return redirect("import_preview", pk=batch.pk)
            except (UnicodeError, csv.Error):
                messages.error(request, "O ficheiro deve ser um CSV válido em UTF-8.")
            except ValueError as exc:
                messages.error(request, str(exc))
    return render(request, "imports_rebuilt.html")


@permission("accounts.manage_credential")
def import_preview(request, pk):
    batch = get_object_or_404(ImportBatch, pk=pk)
    rows = []
    try:
        with transaction.atomic():
            if request.method == "POST":
                batch = get_object_or_404(ImportBatch.objects.select_for_update(), pk=pk)
            if batch.confirmed:
                return redirect("students")
            rows = validate_rows(batch.payload)
            if request.method == "POST" and not any(row["error"] for row in rows):
                for row in sorted(rows, key=lambda row: row["numero"]):
                    number = row["numero"]
                    user, _ = User.objects.select_for_update().get_or_create(username=number, defaults={
                        "institutional_number": number, "state": User.State.PENDING, "is_active": False, "password": "!",
                    })
                    if user.institutional_number != number:
                        raise IntegrityError("Número associado a outra conta")
                    user.credential_until = row["expiry"]
                    user.verified_email = row["email_validado"]
                    user.save(update_fields=["credential_until", "verified_email"])
                batch.confirmed = True
                batch.payload = ""
                batch.save(update_fields=["confirmed", "payload"])
                record(request.user, "credential", "Importou estudantes", batch.pk, total=len(rows))
                return redirect("students")
    except IntegrityError:
        messages.error(request, "A lista conflita com uma conta criada entretanto. Volte a verificar os registos.")
        rows = validate_rows(batch.payload)
    except (ValueError, csv.Error):
        messages.error(request, "O conteúdo desta importação é inválido. Carregue uma lista corrigida.")
    return render(request, "import_preview_rebuilt.html", {"batch": batch, "rows": rows,
                  "can_confirm": bool(rows) and not any(row["error"] for row in rows)})


@require_http_methods(["GET", "HEAD"])
@require(lambda u: student(u) or can_manage(u) or has(u, "repository.submit_research"))
def portal_info(request, topic):
    titles = {
        "sobre": "Sobre nós", "documentacao": "Documentação", "suporte": "Suporte",
        "blog": "Blog", "termos": "Termos de uso", "privacidade": "Política de privacidade",
        "cookies": "Política de cookies", "configuracoes": "Configurações de cookies",
    }
    if topic not in titles:
        raise Http404
    return render(request, "portal_info.html", {"topic": topic, "title": titles[topic]})
