from django import forms
from django.core.paginator import Paginator
from django.db import transaction, IntegrityError
from django.db.models import Exists, OuterRef, Prefetch, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.utils import timezone
from django.views.decorators.http import require_POST
from accounts.access import permission, EDITOR, require
from accounts.models import User
from audit.models import record
from circulation import queue
from .availability import copies_with_availability
from .models import AcademicMembership, AcademicUnit, Copy, Edition, LocalConsultation, Work
from .views import allowed, with_formats


ACADEMIC_FORMATS = (
    ('digital', 'Digital'),
    ('fisico', 'Consulta local'),
    ('ambos', 'Digital e consulta local'),
)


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
    units, filters = academic_directory(request, AcademicUnit.objects.all(), AcademicUnit.objects.all())
    page = Paginator(units, 12).get_page(request.GET.get('pagina'))
    return render(request, 'academic.html', {'page': page, **filters})


def academic_directory(request, units, hierarchy):
    query = request.GET.get('q', '').strip()[:100]
    kind = request.GET.get('tipo', '')
    language = request.GET.get('idioma', '')
    year = request.GET.get('ano', '')
    format_ = request.GET.get('formato', '')
    kind = kind if kind in Work.Kind.values else ''
    format_ = format_ if format_ in dict(ACADEMIC_FORMATS) else ''

    published = Work.objects.filter(state=Work.State.PUBLISHED)
    accessible = published.filter(academic_units__in=units)
    languages = list(accessible.exclude(language='').order_by('language').values_list('language', flat=True).distinct())
    years = list(Edition.objects.filter(work__in=accessible, year__isnull=False).order_by('-year')
                 .values_list('year', flat=True).distinct())
    curricular_years = [
        (f'curricular-{unit.pk}', unit)
        for unit in hierarchy.filter(level=AcademicUnit.Level.YEAR).select_related('parent')
    ]
    language = language if language in languages else ''
    year_id = next((unit.pk for value, unit in curricular_years if year == value), None)
    publication_year = next((item for item in years if year == str(item)), None)
    year = year if year_id is not None or publication_year is not None else ''
    if year_id is not None:
        units = units.filter(pk__in=descendant_scope([year_id]))

    works = with_formats(published.only('id', 'title', 'kind', 'language'), edition_year=publication_year)
    works = works.order_by('title', 'pk')
    if kind:
        works = works.filter(kind=kind)
    if language:
        works = works.filter(language=language)
    if publication_year is not None:
        works = works.filter(pk__in=Edition.objects.filter(year=publication_year).values('work_id'))
    if format_ in ('digital', 'ambos'):
        works = works.filter(digital=True)
    if format_ in ('fisico', 'ambos'):
        works = works.filter(physical=True)

    if kind or language or publication_year is not None or format_:
        units = units.filter(Exists(works.filter(academic_units=OuterRef('pk'))))
    if query:
        title_matches = works.filter(academic_units=OuterRef('pk'), title__icontains=query)
        units = units.filter(Q(name__icontains=query) | Q(parent__name__icontains=query) | Exists(title_matches))

    units = units.select_related('parent').prefetch_related(Prefetch('works', queryset=works, to_attr='published_works'))
    return units, {
        'unit_query': query, 'selected_kind': kind, 'selected_language': language, 'selected_year': year,
        'selected_format': format_, 'kinds': Work.Kind.choices, 'languages': languages, 'years': years,
        'curricular_years': curricular_years, 'formats': ACADEMIC_FORMATS,
        'filters_active': bool(query or kind or language or year or format_),
    }


class ConsultationForm(forms.Form):
    inventory = forms.CharField(label='Número de inventário', max_length=100)
    number = forms.CharField(label='Número institucional', max_length=64)


@permission(EDITOR)
def consultations(request):
    form = ConsultationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                copy_id = Copy.objects.select_for_update().values_list('pk', flat=True).get(
                    inventory=form.cleaned_data['inventory'],
                )
                # Read again after acquiring the lock, including any newly committed consultation.
                copy = copies_with_availability().get(pk=copy_id, free_now=True)
                reader = User.objects.select_for_update().get(
                    institutional_number=form.cleaned_data['number'], state=User.State.ACTIVE,
                    is_active=True, credential_until__gte=timezone.localdate(),
                )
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
        entry = get_object_or_404(LocalConsultation.objects.select_related("copy"), pk=pk, closed__isnull=True)
        copy_id = entry.copy_id
        queue.lock_work(entry.copy.edition_id)
        Copy.objects.select_for_update().get(pk=copy_id)
        item = get_object_or_404(LocalConsultation.objects.select_for_update(), pk=pk, closed__isnull=True)
        item.closed = timezone.now()
        item.save(update_fields=['closed'])
        record(request.user, 'collection', 'Terminou consulta local', item.pk)
        queue.reconcile(entry.copy.edition_id)
    return redirect('consultations')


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
    memberships = AcademicMembership.objects.filter(user=request.user).select_related('unit').order_by('unit__name', 'role')
    # Academic memberships grant access to assigned units and their descendants.
    scope = descendant_scope(memberships.values_list('unit_id', flat=True))
    editable = descendant_scope(memberships.filter(role__in=['coordinator','head']).values_list('unit_id', flat=True))
    units = AcademicUnit.objects.filter(pk__in=scope)
    filters = {}
    if scope:
        hierarchy = AcademicUnit.objects.filter(pk__in=scope | ancestor_scope(scope))
        units, filters = academic_directory(request, units, hierarchy)
    return render(request, 'my_academic.html', {'memberships': memberships, 'units': units, 'editable': editable, **filters})


def descendant_scope(ids):
    scope = set(ids)
    pending = set(scope)
    while pending:
        children = set(AcademicUnit.objects.filter(parent_id__in=pending).values_list('pk', flat=True)) - scope
        scope.update(children)
        pending = children
    return scope


def ancestor_scope(ids):
    ancestors = set()
    pending = set(ids)
    while pending:
        parents = set(AcademicUnit.objects.filter(pk__in=pending, parent__isnull=False)
                      .values_list('parent_id', flat=True))
        pending = parents - ancestors
        ancestors.update(pending)
    return ancestors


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
