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


from .models import AcademicMembership


class MembershipForm(forms.ModelForm):
    class Meta:
        model = AcademicMembership
        fields = ('user', 'unit', 'role')
        labels = {'user': 'Utilizador', 'unit': 'Unidade académica', 'role': 'Função'}


@permission(EDITOR)
def memberships(request):
    form = MembershipForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        entry = form.save()
        record(request.user, 'credential', 'Atribuiu função académica', entry.pk, role=entry.role, unit=entry.unit_id)
        return redirect('academic_memberships')
    return render(request, 'management/memberships.html', {'form': form, 'memberships': AcademicMembership.objects.select_related('unit', 'user')})


@permission(EDITOR)
@require_POST
def revoke_membership(request, pk):
    with transaction.atomic():
        obj = get_object_or_404(AcademicMembership, pk=pk)
        record(request.user, 'credential', 'Retirou função académica', obj.pk, role=obj.role, unit=obj.unit_id)
        obj.delete()
    return redirect('academic_memberships')


@require(allowed)
def my_academic(request):
    memberships = AcademicMembership.objects.filter(user=request.user).select_related('unit')
    # Academic memberships grant access to assigned units and their descendants.
    scope = descendant_scope(memberships.values_list('unit_id', flat=True))
    editable = descendant_scope(memberships.filter(role__in=['coordinator','head']).values_list('unit_id', flat=True))
    units = AcademicUnit.objects.filter(pk__in=scope).prefetch_related('works')
    return render(request, 'my_academic.html', {'memberships': memberships, 'units': units, 'editable': editable})


def descendant_scope(ids):
    scope = set(ids)
    pending = set(scope)
    while pending:
        children = set(AcademicUnit.objects.filter(parent_id__in=pending).values_list('pk', flat=True)) - scope
        scope.update(children)
        pending = children
    return scope


class UnitWorksForm(forms.Form):
    works = forms.ModelMultipleChoiceField(queryset=Work.objects.filter(state=Work.State.PUBLISHED), required=False, label='Obras publicadas')


@require(allowed)
def scoped_works(request, pk):
    from django.core.exceptions import PermissionDenied
    roots = AcademicMembership.objects.filter(user=request.user, role__in=['coordinator', 'head']).values_list('unit_id', flat=True)
    if pk not in descendant_scope(roots):
        raise PermissionDenied
    unit = get_object_or_404(AcademicUnit, pk=pk)
    form = UnitWorksForm(request.POST or None, initial={'works': unit.works.filter(state=Work.State.PUBLISHED)})
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            locked = AcademicUnit.objects.select_for_update().get(pk=pk)
            # Preserve existing unpublished associations invisible to this role.
            locked.works.remove(*locked.works.filter(state=Work.State.PUBLISHED).exclude(pk__in=form.cleaned_data['works'].values_list('pk', flat=True)))
            locked.works.add(*form.cleaned_data['works'])
            record(request.user, 'collection', 'Actualizou obras de unidade académica', pk)
        return redirect('my_academic')
    return render(request, 'academic_works.html', {'form': form, 'unit': unit})
