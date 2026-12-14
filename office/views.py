import csv
from datetime import timedelta

from django import forms
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Sum
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from reportlab.pdfgen.canvas import Canvas

from accounts.access import EDITOR, permission
from audit.models import record
from catalog.models import AcademicUnit, Copy, LocalConsultation, ScientificHarvest, Work
from circulation.models import PhysicalLoan, Reservation
from documents.models import DigitalLoan, Job, Version
from repository.models import Revision
from .models import Activity, Operation


class Period(forms.Form):
    start = forms.DateField(label="Desde", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}))
    end = forms.DateField(label="Até", widget=forms.DateInput(format="%Y-%m-%d", attrs={"type":"date"}))

    def clean(self):
        data = super().clean()
        if "start" in data and "end" in data and not 0 <= (data["end"]-data["start"]).days <= 365:
            raise forms.ValidationError("Seleccione entre 1 e 366 dias consecutivos.")
        return data


class OperationForm(forms.ModelForm):
    inventory = forms.CharField(label="Número de inventário", max_length=100, required=False)

    class Meta:
        model = Operation
        fields = ["kind", "unit", "title", "inventory", "amount", "notes"]
        widgets = {"notes":forms.Textarea(attrs={"rows":2})}

    def clean(self):
        data = super().clean()
        code = data.get("inventory")
        if code:
            self.instance.copy = Copy.objects.filter(inventory=code).first()
            if not self.instance.copy:
                self.add_error("inventory", "Exemplar desconhecido.")
        if data.get("kind") in ("care","inventory"):
            if not code:
                self.add_error("inventory", "Indique o exemplar.")
            if not data.get("notes"):
                self.add_error("notes", "Descreva a verificação ou intervenção.")
        if data.get("amount", 0) < 0:
            self.add_error("amount", "Valor inválido.")
        return data


def report(start, end):
    today = timezone.localdate()
    live = Revision.objects.filter(state="live")
    loans = PhysicalLoan.objects.filter(returned_at=None)
    window = (start, end)
    activity = Activity.objects.filter(day__range=window)
    totals = activity.aggregate(opens=Sum("opens"), downloads=Sum("downloads"), requests=Sum("requests"),
                                users=Count("visitor", distinct=True))
    operations = Operation.objects.filter(created__date__range=window)
    stock = [
        ("Obras", Work.objects.count()), ("Exemplares", Copy.objects.count()),
        ("Documentos digitais publicados", Version.objects.filter(state="published").count()),
        ("Publicações no repositório", live.count()),
        ("Teses e dissertações no repositório", live.filter(kind__in=["Tese","Dissertação"]).count()),
        ("Teses e dissertações no catálogo", Work.objects.filter(kind__in=["masters","doctorate"]).count()),
        ("Empréstimos físicos activos", loans.count()),
        ("Empréstimos digitais activos", DigitalLoan.objects.filter(returned=None, expires__gt=timezone.now()).count()),
        ("Reservas pendentes", Reservation.objects.filter(state__in=["waiting","ready"]).count()),
        ("Devoluções atrasadas", loans.filter(due__lt=today).count())]
    period = [
        ("Consultas presenciais", LocalConsultation.objects.filter(opened__date__range=window).count()),
        ("Aberturas do leitor", totals["opens"] or 0), ("Pedidos GET de PDF", totals["requests"] or 0),
        ("Descarregamentos autorizados", totals["downloads"] or 0),
        ("Utilizadores digitais únicos", totals["users"]),
        ("Novas versões recebidas", Version.objects.filter(created__date__range=window).count()),
        ("Publicações do período", Revision.objects.filter(published__date__range=window).count()),
        ("Aquisições e doações recebidas", Operation.objects.filter(closed__date__range=window,
            state="done", kind__in=["gift","purchase"]).count()),
        ("Operações abertas no período", operations.count())]
    trend = list(activity.values_list("day").annotate(n=Sum("opens")).order_by("day"))
    docs = activity.filter(opens__gt=0).values_list("version__document__edition__work__title","version_id").annotate(
        n=Sum("opens")).order_by("-n")[:10]
    demand = Reservation.objects.filter(created__date__range=window).values_list(
        "edition__work__title","edition__work_id").annotate(n=Count("pk")).order_by("-n")[:10]
    units = AcademicUnit.objects.filter(level__in=["faculty","department"]).values_list("pk","name","parent_id","level")
    parents = dict(AcademicUnit.objects.values_list("pk","parent_id"))
    hits = {}
    for work, n in activity.values_list("version__document__edition__work_id").annotate(n=Sum("opens")):
        hits[work] = n
    groups = {}
    for unit, work in AcademicUnit.works.through.objects.filter(work_id__in=hits).values_list("academicunit_id","work_id"):
        seen = set()
        while unit and unit not in seen:
            seen.add(unit)
            groups.setdefault(unit, set()).add(work)
            unit = parents.get(unit)
    usage = [(name, sum(hits[w] for w in groups.get(pk, ()))) for pk,name,parent,level in units]
    jobs = list(Job.objects.values_list("state").annotate(n=Count("pk")).order_by("state"))
    feeds = [(f.source, f.completed_through or "Em curso") for f in ScientificHarvest.objects.all()]
    return [("Situação actual",stock), ("No período",period), ("Aberturas por dia",trend),
            ("Aberturas por faculdade e departamento",usage),
            ("Documentos mais abertos",[(t,n) for t,k,n in docs]),
            ("Obras mais reservadas",[(t,n) for t,k,n in demand]),
            ("Processamento",jobs), ("Integrações · última cobertura",feeds)]


def export(groups, fmt, window):
    response = HttpResponse(content_type="text/csv; charset=utf-8" if fmt=="csv" else "application/pdf")
    response["Content-Disposition"] = f'attachment; filename="biblioteca-{window[0]}.{fmt}"'
    rows = [(title, str(name), str(value)) for title, items in groups for name,value in items]
    if fmt == "csv":
        writer = csv.writer(response)
        writer.writerow(["Desde","Até","Secção","Indicador","Valor"])
        for row in rows:
            writer.writerow([*window, *[("'" if s.lstrip().startswith(("=","+","-","@")) else "")+s for s in row]])
    else:
        pdf = Canvas(response)
        y = 0
        for title,name,value in rows:
            if y < 50:
                if y:
                    pdf.showPage()
                pdf.setFont("Helvetica-Bold",14)
                pdf.drawString(32,800,f"Biblioteca Rovuma FC   /   {window[0]} a {window[1]}")
                pdf.setFont("Helvetica",9)
                y = 770
            pdf.drawString(32,y,title)
            while pdf.stringWidth(name,"Helvetica",9)>260:
                name = name[:-2]+"…"
            pdf.drawString(220,y,name)
            pdf.drawRightString(560,y,value)
            y -= 16
        pdf.save()
    return response


@never_cache
@permission(EDITOR)
@require_http_methods(["GET","POST"])
@transaction.atomic
def office(request):
    today = timezone.localdate()
    period = Period(request.GET if "start" in request.GET or "end" in request.GET else
                    {"start":today-timedelta(days=29),"end":today})
    form = OperationForm(request.POST if request.method=="POST" else None)
    if request.method == "POST":
        if "close" in request.POST:
            state = request.POST.get("state")
            if state not in ("done","cancel") or not request.POST["close"].isdecimal():
                return HttpResponseBadRequest()
            op = get_object_or_404(Operation.objects.select_for_update(), pk=request.POST["close"],state="open")
            op.state, op.closed = state, timezone.now()
            op.save()
            record(request.user,"office",op.get_state_display(),op.pk, kind=op.kind)
            return redirect("office")
        if form.is_valid():
            op = form.save(commit=False)
            op.actor = request.user
            op.save()
            record(request.user,"office",op.get_kind_display(),op.pk,unit=op.unit_id)
            return redirect("office")
    groups = []
    if period.is_valid():
        window = (period.cleaned_data["start"],period.cleaned_data["end"])
        groups = report(*window)
        fmt = request.GET.get("format")
        if request.method=="GET" and fmt in ("csv","pdf"):
            record(request.user,"office","Exportou indicadores",fmt,period=list(map(str,window)))
            return export(groups,fmt,window)
    rows = Operation.objects.select_related("unit","copy","actor").order_by("-pk")
    if request.GET.get("kind"):
        rows = rows.filter(kind=request.GET["kind"])
    charts = [(title,items,max([1]+[n for _,n in items if isinstance(n,int)])) for title,items in groups]
    return render(request,"management/office.html",dict(form=form,period=period,groups=charts,
        page=Paginator(rows,20).get_page(request.GET.get("page"))))
