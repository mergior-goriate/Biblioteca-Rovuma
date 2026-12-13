import csv
from datetime import timedelta

from django import forms
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from accounts.access import require
from audit.models import record
from catalog.models import LocalConsultation, Location
from .models import LendingRule, Renewal, Reservation
from .operations import export
from .services import desk_loans, is_operator


class ReportForm(forms.Form):
    inicio = forms.DateField(label="De", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    fim = forms.DateField(label="Até", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}))
    local = forms.ModelChoiceField(label="Localização", required=False, queryset=Location.objects.none(),
                                   empty_label="Todos os meus balcões")

    def clean(self):
        data = super().clean()
        if "inicio" in data and "fim" in data:
            if data["inicio"] > data["fim"] or data["fim"] > timezone.localdate():
                raise forms.ValidationError("Indique um período válido que termine até hoje.")
        return data


def metrics(actor, rules, inicio, fim):
    loans = desk_loans(actor).filter(rule__in=rules)
    reservations = Reservation.objects.filter(rule__in=rules)
    assigned = rules.filter(copies__location_id=F("location_id")).values("copies")
    consultations = LocalConsultation.objects.filter(copy__in=assigned)
    period = (inicio, fim)
    current = loans.filter(returned_at__isnull=True)
    activity = [
        ("Consultas locais iniciadas", consultations.filter(opened__date__range=period).count()),
        ("Entregas físicas", loans.filter(issued_at__date__range=period).count()),
        ("Devoluções físicas", loans.filter(returned_at__date__range=period).count()),
        ("Renovações", Renewal.objects.filter(loan__in=loans, recorded_at__date__range=period).count()),
        ("Reservas criadas", reservations.filter(created__date__range=period).count()),
    ]
    for state, label in (("cancelled", "Reservas canceladas"), ("expired", "Reservas expiradas"),
                         ("collected", "Reservas levantadas")):
        activity.append((label, reservations.filter(state=state, closed__date__range=period).count()))
    snapshot = [
        ("Empréstimos em curso", current.count()),
        ("Em atraso", current.filter(due__lt=timezone.localdate()).count()),
        ("Reservas em fila", reservations.filter(state="waiting").count()),
        ("Para levantamento", reservations.filter(state="ready").count()),
    ]
    return activity, snapshot


@require(is_operator, login_url="management_login")
@never_cache
@require_GET
def report(request):
    rules = LendingRule.objects.filter(operators__user=request.user)
    today = timezone.localdate()
    data = request.GET.copy()
    data.setdefault("inicio", (today - timedelta(days=29)).isoformat())
    data.setdefault("fim", today.isoformat())
    form = ReportForm(data)
    form.fields["local"].queryset = Location.objects.filter(pk__in=rules.values("location_id")).order_by("name")
    context = {"form": form}
    if form.is_valid():
        location = form.cleaned_data["local"]
        if location:
            rules = rules.filter(location=location)
        start, end = form.cleaned_data["inicio"], form.cleaned_data["fim"]
        activity, snapshot = metrics(request.user, rules, start, end)
        fmt = request.GET.get("formato")
        if fmt in ("csv", "pdf", "xlsx"):
            response = HttpResponse(content_type="text/csv; charset=utf-8")
            response["Content-Disposition"] = 'attachment; filename="circulacao.csv"'
            response.write("\ufeff")
            writer = csv.writer(response)
            rows = [["Âmbito", "Início", "Fim", "Localização (ID)", "Indicador", "Total"]]
            scope = location.pk if location else "Balcões autorizados"
            for label, count in activity:
                rows.append(["Período", start, end, scope, label, count])
            for label, count in snapshot:
                rows.append(["Actual", today, today, scope, label, count])
            record(request.user, "collection", "Exportou relatório de circulação", fmt,
                   start=start.isoformat(), end=end.isoformat(), location=scope)
            if fmt != "csv":
                return export(fmt, rows)
            writer.writerows(rows)
            return response
        context.update(activity=activity, snapshot=snapshot, peak=max(1, *(v for _, v in activity)))
    return render(request, "circulation/report.html", context, status=200 if form.is_valid() else 400)
