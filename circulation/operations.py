from io import BytesIO

from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_GET

from accounts.access import require, has
from audit.models import record
from catalog.models import Copy, Work
from .models import LendingRule, Reservation
from .services import desk_loans, is_operator


def manager(user):
    return is_operator(user) and has(user, "circulation.add_lendingrule") and has(user, "circulation.change_lendingrule")


class RuleForm(forms.ModelForm):
    kind = forms.ChoiceField(choices=Work.Kind.choices, label="Tipo de material")

    class Meta:
        model = LendingRule
        fields = ("reference", "location", "kind", "copies", "readers", "operators", "days",
                  "max_open", "max_renewals", "pickup_hours", "reminder_days")
        labels = dict(reference="Referência da decisão", location="Local", copies="Exemplares",
                      readers="Grupo de leitores", operators="Grupo de operadores", days="Prazo em dias",
                      max_open="Limite de empréstimos", max_renewals="Renovações",
                      pickup_hours="Horas para levantamento", reminder_days="Dias de antecedência do aviso")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["copies"]
        field.required = True
        field.queryset = Copy.objects.filter(state=Copy.State.LOCAL).select_related("edition__work")
        field.label_from_instance = lambda c: f"{c.inventory} · {c.edition.work.title}"

    def clean(self):
        data = super().clean()
        for copy in data.get("copies", []):
            if copy.location != data.get("location") or copy.edition.work.kind != data.get("kind"):
                raise forms.ValidationError("Confirme o local e o tipo de todos os exemplares.")
        return data


@require(manager, login_url="management_login")
@never_cache
@require_http_methods(["GET", "POST"])
@transaction.atomic
def policies(request):
    form = RuleForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        if "toggle" in request.POST:
            rule = get_object_or_404(LendingRule.objects.select_for_update(), pk=request.POST["toggle"])
            if rule.enabled and Reservation.objects.filter(rule=rule, closed=None).exists():
                messages.error(request, "Resolva as reservas em aberto antes de suspender.")
            elif not rule.enabled and LendingRule.objects.filter(
                    enabled=True, readers=rule.readers, copies__in=rule.copies.all()).exists():
                messages.error(request, "Já existe uma regra activa para este grupo e exemplar.")
            else:
                rule.enabled = not rule.enabled
                rule.save(update_fields=["enabled"])
                record(request.user, "collection", "Alterou política de circulação", rule.pk, enabled=rule.enabled)
            return redirect("policies")
        if form.is_valid():
            rule = form.save()
            record(request.user, "collection", "Criou política de circulação", rule.pk)
            return redirect("policies")
    return render(request, "circulation/policies.html", {"form": form, "rules": LendingRule.objects.order_by("reference")})


@require(is_operator, login_url="management_login")
@never_cache
@require_GET
def receipt(request, pk):
    loan = get_object_or_404(desk_loans(request.user).select_related("reader"), pk=pk)
    record(request.user, "collection", "Consultou comprovativo", pk)
    return render(request, "circulation/receipt.html", {"loan": loan})


def export(fmt, rows):
    stream = BytesIO()
    if fmt == "xlsx":
        import xlsxwriter
        with xlsxwriter.Workbook(stream, {"in_memory": True, "strings_to_formulas": False}) as book:
            sheet = book.add_worksheet("Circulação")
            sheet.set_column(0, 5, 24)
            sheet.set_column(4, 4, 36)
            sheet.freeze_panes(1, 0)
            heading = book.add_format({"bold": True, "bg_color": "#19365C", "font_color": "white"})
            for index, row in enumerate(rows):
                sheet.write_row(index, 0, [v if isinstance(v, int) else str(v) for v in row], heading if not index else None)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        from reportlab.pdfgen.canvas import Canvas
        pdf = Canvas(stream, pagesize=(842, 595))
        pdf.setTitle("Relatório de circulação")
        pdf.setFillColorRGB(.09, .2, .36)
        pdf.setFont("Helvetica-Bold", 19)
        pdf.drawString(36, 545, "Biblioteca Rovuma FC  /  Circulação")
        for i, row in enumerate(rows):
            pdf.setFont("Helvetica" if i else "Helvetica-Bold", 11)
            for x, value in zip((36, 130, 230, 330, 488, 770), row):
                pdf.drawString(x, 497 - i * 30, str(value))
        pdf.save()
        mime = "application/pdf"
    return HttpResponse(stream.getvalue(), content_type=mime,
                        headers={"Content-Disposition": f'attachment; filename="circulacao.{fmt}"'})
