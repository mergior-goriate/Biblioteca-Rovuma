from django import forms
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.access import permission, EDITOR, require
from accounts.models import User
from audit.models import record
from .models import AcademicUnit, Copy, LocalConsultation, Work
from .views import allowed


class UnitForm(forms.ModelForm):
    class Meta:
        model = AcademicUnit
        fields = ('name', 'level', 'parent', 'works')
        labels = {'name': 'Nome', 'level': 'Tipo', 'parent': 'Unidade superior', 'works': 'Obras associadas'}

    def clean(self):
        data = super().clean()
        node = data.get('parent')
        visited = set()
        while node:
            if node.pk == self.instance.pk or node.pk in visited:
                raise forms.ValidationError('Hierarquia circular.')
            visited.add(node.pk)
            node = node.parent
        return data


@permission(EDITOR)
def units(request, pk=None):
    unit = get_object_or_404(AcademicUnit, pk=pk) if pk else None
    form = UnitForm(request.POST or None, instance=unit)
    if request.method == 'POST' and form.is_valid():
        saved = form.save()
        record(request.user, 'collection', 'Guardou unidade académica', saved.pk)
        return redirect('academic_manage')
    return render(request, 'management/academic.html', {'form': form, 'units': AcademicUnit.objects.all()})


@require(allowed)
def academic_portal(request):
    units = AcademicUnit.objects.select_related('parent').prefetch_related('works')
    return render(request, 'academic.html', {'units': units})


class ConsultationForm(forms.Form):
    inventory = forms.CharField(label='Número de inventário', max_length=100)
    number = forms.CharField(label='Número institucional', max_length=64)


@permission(EDITOR)
def consultations(request):
    form = ConsultationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                copy = Copy.objects.select_for_update().get(inventory=form.cleaned_data['inventory'], state=Copy.State.LOCAL)
                reader = User.objects.get(institutional_number=form.cleaned_data['number'], state=User.State.ACTIVE, is_active=True, credential_until__gte=timezone.localdate())
                entry = LocalConsultation.objects.create(copy=copy, reader=reader)
                record(request.user, 'collection', 'Iniciou consulta local', entry.pk)
        except (Copy.DoesNotExist, User.DoesNotExist, IntegrityError):
            form.add_error(None, 'Exemplar indisponível, já em consulta, ou credencial inválida.')
        else:
            return redirect('consultations')
    entries = LocalConsultation.objects.select_related('reader', 'copy').filter(closed__isnull=True).order_by('opened')
    return render(request, 'management/consultations.html', {'form': form, 'entries': entries})


@permission(EDITOR)
@require_POST
def return_copy(request, pk):
    with transaction.atomic():
        item = get_object_or_404(LocalConsultation.objects.select_for_update(), pk=pk, closed__isnull=True)
        item.closed = timezone.now()
        item.save(update_fields=['closed'])
        record(request.user, 'collection', 'Terminou consulta local', item.pk)
    return redirect('consultations')
