from io import BytesIO
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from accounts.access import has, require, student
from audit.models import record
from catalog.models import Work
from discovery.views import member
from lab.models import Project, Reference, SearchHistory
from .forms import CourseForm, LessonForm, ModuleForm, QuestionForm, SettingsForm, available_materials
from .models import Certificate, Completion, Course, Enrollment, Lesson, Preferences, Question


def coordinator(user):
    return has(user, "learning.coordinate")


def school(user):
    return member(user) or coordinator(user) or has(user, "learning.teach")


def instructor(user, course):
    return coordinator(user) or (has(user, "learning.teach") and course.instructors.filter(pk=user.pk).exists())


def verifier(user):
    return coordinator(user) and has(user, "learning.certify")


@require(member)
@never_cache
@require_http_methods(["GET", "POST"])
def dashboard(request):
    user = request.user
    if request.method == "POST" and "notice" in request.POST:
        if not request.POST["notice"].isdecimal() or len(request.POST["notice"]) > 18:
            return HttpResponseBadRequest()
        row = get_object_or_404(user.circulation_notices, pk=request.POST["notice"])
        if not row.read_at:
            row.read_at = timezone.now()
            row.save(update_fields=["read_at"])
        return redirect("dashboard")
    settings = Preferences.objects.filter(user=user).first() or Preferences(user=user)
    form = SettingsForm(request.POST if request.method == "POST" else None, instance=settings)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Preferências guardadas.")
        return redirect("dashboard")
    courses = user.enrollments.filter(active=True, course__published=True).select_related("course__subject")
    references = Reference.objects.filter(project__owner=user)
    suggestions = []
    if settings.recommendations and (has(user, "catalog.manage_collection") or student(user)):
        topics = [e.course.subject.name for e in courses[:12]]
        if topics:
            suggestions = Work.objects.filter(state="published", subjects__name__in=topics).distinct().order_by("title")[:5]
    return render(request, "learning/dashboard.html", {
        "unread": user.circulation_notices.filter(read_at=None)[:8],
        "form": form, "courses": courses, "suggestions": suggestions,
        "projects": Project.objects.filter(owner=user).order_by("-created"),
        "documents": references.filter(attachment__isnull=False).order_by("-pk")[:10],
        "history": SearchHistory.objects.filter(owner=user).order_by("-created")[:5],
    })


@require(school)
@never_cache
@require_GET
def courses(request):
    user = request.user
    query = request.GET.get("q", "").strip()[:150]
    rows = Course.objects.select_related("department", "subject")
    if not coordinator(user):
        visible = Q(published=True)
        if has(user, "learning.teach"):
            visible |= Q(instructors=user)
        rows = rows.filter(visible).distinct()
    if request.GET.get("meus"):
        rows = rows.filter(enrollments__learner=user, enrollments__active=True)
    if query:
        rows = rows.filter(Q(title__icontains=query) | Q(faculty__icontains=query) | Q(department__name__icontains=query)
                           | Q(subject__name__icontains=query) | Q(level__icontains=query))
    return render(request, "learning/index.html", {
        "courses": rows.order_by("title"), "query": query, "manager": coordinator(user),
    })


@require(school)
@never_cache
@require_GET
def course(request, pk):
    item = get_object_or_404(Course, pk=pk)
    staff = instructor(request.user, item)
    if not staff and not item.published:
        raise PermissionDenied
    signup = item.enrollments.filter(learner=request.user).first()
    passed = set(signup.progress.filter(passed=True).values_list("lesson_id", flat=True)) if signup else set()
    return render(request, "learning/course.html", {
        "course": item, "modules": item.modules.prefetch_related("lessons"), "staff": staff, "signup": signup,
        "passed": passed, "total": Lesson.objects.filter(module__course=item).count(),
        "can_join": member(request.user) and not staff and not signup,
    })


@require(member)
@require_POST
@transaction.atomic
def join(request, pk):
    item = get_object_or_404(Course.objects.select_for_update(), pk=pk, published=True)
    if instructor(request.user, item):
        raise PermissionDenied
    signup, created = item.enrollments.get_or_create(learner=request.user)
    if created:
        record(request.user, "learning", "Inscrição", signup.pk)
    return redirect("course", pk=pk)


@require(school)
@never_cache
@require_http_methods(["GET", "POST"])
def lesson(request, pk):
    unit = get_object_or_404(Lesson.objects.select_related("module__course"), pk=pk)
    item = unit.module.course
    staff = instructor(request.user, item)
    if not staff and (not item.published or not member(request.user)):
        raise PermissionDenied
    signup = item.enrollments.filter(learner=request.user, active=True).first()
    if not staff and not signup:
        raise PermissionDenied
    questions = list(unit.questions.order_by("pk"))
    if request.method == "POST":
        if staff or not signup:
            raise PermissionDenied
        with transaction.atomic():
            get_object_or_404(Course.objects.select_for_update(), pk=item.pk, published=True)
            signup = get_object_or_404(Enrollment.objects.select_for_update(), pk=signup.pk, active=True)
            score = 0
            for question in questions:
                value = request.POST.get(f"q{question.pk}")
                if value not in dict(question.options()):
                    return HttpResponseBadRequest("Responda a todas as perguntas.")
                score += value == question.answer
            done, _ = Completion.objects.get_or_create(enrollment=signup, lesson=unit)
            if not done.passed:
                done.attempts += 1
                done.score = score
                done.passed = score == len(questions)
                done.save()
                record(request.user, "learning", "Registou progresso", done.pk, passed=done.passed)
            if not done.passed:
                messages.info(request, f"Acertou {score} de {len(questions)}. Reveja a aula e tente novamente.")
        return redirect("lesson", pk=unit.pk)
    return render(request, "learning/lesson.html", {
        "unit": unit, "course": item, "questions": questions, "staff": staff,
        "done": signup and signup.progress.filter(lesson=unit, passed=True).exists(),
        "material": unit.material_id and available_materials().filter(pk=unit.material_id).exists(),
    })


@require(coordinator)
@never_cache
@require_http_methods(["GET", "POST"])
def create(request):
    form = CourseForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        record(request.user, "learning", "Criou curso", item.pk)
        return redirect("manage_course", pk=item.pk)
    return render(request, "learning/create.html", {"form": form})


@require(school)
@never_cache
@require_http_methods(["GET", "POST"])
@transaction.atomic
def manage(request, pk):
    item = get_object_or_404(Course.objects.select_for_update(), pk=pk)
    if not instructor(request.user, item):
        raise PermissionDenied
    manager = coordinator(request.user)
    can_certify = verifier(request.user)
    locked = item.published or item.enrollments.exists()
    forms = {}
    action = request.POST.get("action")
    if manager:
        forms["course"] = CourseForm(request.POST if action == "course" else None, instance=item)
    if not locked:
        for key, cls, qs in (
            ("module", ModuleForm, item.modules.all()),
            ("lesson", LessonForm, Lesson.objects.filter(module__course=item)),
            ("question", QuestionForm, Question.objects.filter(lesson__module__course=item)),
        ):
            target = request.POST.get("target") if action == key else request.GET.get(key)
            if target and (not target.isdecimal() or len(target) > 18):
                return HttpResponseBadRequest("Registo inválido.")
            instance = get_object_or_404(qs, pk=target) if target else None
            args = [] if key == "module" else [item]
            forms[key] = cls(*args, data=request.POST if action == key else None, instance=instance)
    if request.method == "POST":
        if action in forms:
            form = forms[action]
            if form.is_valid():
                if action == "module":
                    form.instance.course = item
                obj = form.save()
                record(request.user, "learning", "Actualizou curso", item.pk, part=action, object_id=obj.pk)
                return redirect("manage_course", pk=pk)
        elif action == "publish" and manager:
            lessons = Lesson.objects.filter(module__course=item)
            if not item.published and (not lessons.exists() or not item.instructors.exists()
                    or item.modules.filter(lessons=None).exists()
                    or lessons.filter(kind="Questionário", questions=None).exists()):
                messages.error(request, "Confirme instrutores, módulos, aulas e perguntas antes de publicar.")
            else:
                item.published = not item.published
                item.save(update_fields=["published"])
                record(request.user, "learning", "Alterou publicação", pk, published=item.published)
            return redirect("manage_course", pk=pk)
        elif action == "approval" and can_certify:
            item.approval = request.POST.get("approval", "").strip()[:200]
            item.save(update_fields=["approval"])
            record(request.user, "learning", "Actualizou autorização de certificados", pk, approval=item.approval)
            return redirect("manage_course", pk=pk)
        else:
            raise PermissionDenied
    return render(request, "learning/manage.html", {
        "course": item, "forms": forms, "manager": manager, "certify": can_certify, "locked": locked,
        "participants": item.enrollments.select_related("learner", "certificate").order_by("pk"),
    })


@require(coordinator)
@require_POST
@transaction.atomic
def participant(request, pk, enrollment):
    item = get_object_or_404(Course.objects.select_for_update(), pk=pk)
    signup = get_object_or_404(Enrollment.objects.select_for_update(), pk=enrollment, course=item)
    action = request.POST.get("action")
    if action == "toggle":
        signup.active = not signup.active
        signup.save(update_fields=["active"])
    elif verifier(request.user) and action == "issue" and item.approval and item.published and signup.active:
        learner = signup.learner
        if learner == request.user or instructor(learner, item) or not member(learner) or not signup.finished():
            raise PermissionDenied
        cert, created = Certificate.objects.get_or_create(enrollment=signup, defaults={
            "signer": request.user, "approval": item.approval, "title": item.title,
            "recipient": learner.get_full_name().strip() or learner.institutional_number or learner.username,
        })
        if not created:
            return redirect("manage_course", pk=pk)
    elif verifier(request.user) and action == "revoke":
        cert = get_object_or_404(Certificate, enrollment=signup, revoked=None)
        cert.revoked = timezone.now()
        cert.save(update_fields=["revoked"])
    else:
        raise PermissionDenied
    record(request.user, "learning", "Gestão de participante", signup.pk, operation=action)
    return redirect("manage_course", pk=pk)


@require(school)
@never_cache
@require_GET
def certificate(request, pk):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.utils import simpleSplit
    cert = get_object_or_404(Certificate.objects.select_related("enrollment"), pk=pk, revoked=None)
    if not verifier(request.user) and cert.enrollment.learner_id != request.user.pk:
        raise PermissionDenied
    output = BytesIO()
    pdf = Canvas(output, pagesize=(842, 595))
    pdf.setTitle("Certificado de conclusão")
    pdf.setStrokeColorRGB(.08, .34, .35)
    pdf.setLineWidth(3)
    pdf.rect(25, 25, 792, 545)
    pdf.setFillColorRGB(.09, .20, .36)
    def line(y, text, size):
        while size > 8 and pdf.stringWidth(text, "Helvetica", size) > 730:
            size -= 1
        pdf.setFont("Helvetica", size)
        pdf.drawCentredString(421, y, text)
    line(508, "Universidade Rovuma   /   Biblioteca Rovuma FC", 16)
    line(437, "Certificado de conclusão", 37)
    line(377, cert.recipient, 25)
    line(328, "concluiu o curso", 15)
    for i, part in enumerate(simpleSplit(cert.title, "Helvetica", 20, 680)):
        line(287 - 25*i, part, 20)
    line(143, "Autorização institucional · " + cert.approval, 13)
    line(102, timezone.localtime(cert.issued).strftime("%d/%m/%Y"), 13)
    line(70, str(cert.pk), 10)
    pdf.save()
    return HttpResponse(output.getvalue(), content_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="certificado.pdf"'})
