"""Importação conservadora de exemplares: cada linha cria uma obra em rascunho."""
import csv
from io import StringIO

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.models import record
from .metadata import check_classification, normalize_identifier
from .models import Author, Copy, Edition, Identifier, Location, Work

FIELDS = ('titulo', 'idioma', 'edicao', 'ano', 'editora', 'autores', 'inventario', 'localizacao')
OPTIONAL = ('tipo', 'sistema', 'classificacao', 'instituicao', 'esquema', 'identificador')


def preview(content):
    rows, errors, seen, identifiers = [], [], set(), {}
    try:
        reader = csv.DictReader(StringIO(content), strict=True)
        headers = set(reader.fieldnames or ())
        if not set(FIELDS) <= headers <= set(FIELDS + OPTIONAL) or len(reader.fieldnames) != len(headers):
            return [], ['Cabeçalho esperado: ' + ','.join(FIELDS)]
        for number, raw in enumerate(reader, 2):
            if number > 501:
                return [], ['Limite de 500 linhas por importação.']
            if None in raw or any(v is None for v in raw.values()):
                errors.append(f'Linha {number}: número de campos incorrecto.'); continue
            row = {k: v.strip() for k, v in raw.items()}
            for key in OPTIONAL:
                row.setdefault(key, '')
            try:
                if row['tipo'] and row['tipo'] not in Work.Kind.values:
                    raise ValidationError('Tipo documental desconhecido.')
                if row['sistema'] and row['sistema'] not in Work.Classification.values:
                    raise ValidationError('Sistema de classificação desconhecido.')
                check_classification(row['sistema'], row['classificacao'])
                if row['esquema'] or row['identificador']:
                    pair = normalize_identifier(row['esquema'], row['identificador'])
                    row['esquema'], row['identificador'] = pair
                    signature = tuple(row[k] for k in ('titulo', 'idioma', 'edicao', 'ano', 'editora', 'tipo'))
                    if identifiers.setdefault(pair, signature) != signature:
                        raise ValidationError('O identificador pertence a outra edição no CSV.')
                    if Identifier.objects.filter(scheme=pair[0], value=pair[1]).exists():
                        raise ValidationError('Identificador já registado. Para acrescentar exemplares, omita-o.')
            except ValidationError as error:
                errors.append(f'Linha {number}: {error.messages[0]}')
                continue
            limits = {'titulo': 300, 'idioma': 80, 'edicao': 150, 'editora': 200, 'inventario': 100, 'localizacao': 200}
            limits.update(classificacao=80, instituicao=200)
            required = ('titulo', 'idioma', 'edicao', 'inventario', 'localizacao')
            if any(not row[k] for k in required) or any(len(row[k]) > n for k,n in limits.items()) or any(len(a.strip()) > 200 for a in row['autores'].split(';')):
                errors.append(f'Linha {number}: campos obrigatórios ou comprimento inválido.'); continue
            year = row['ano']
            if year and (not year.isascii() or not year.isdigit() or len(year) != 4 or int(year) < 1):
                errors.append(f'Linha {number}: ano inválido.'); continue
            inventory = row['inventario']
            if inventory in seen or Copy.objects.filter(inventory=inventory).exists():
                errors.append(f'Linha {number}: inventário duplicado.'); continue
            if not Location.objects.filter(name=row['localizacao']).exists():
                errors.append(f'Linha {number}: localização não registada.'); continue
            seen.add(inventory)
            rows.append(row)
    except csv.Error:
        errors.append('CSV inválido.')
    if not rows and not errors:
        errors.append('Nenhuma linha para importar.')
    return rows, errors


@transaction.atomic
def import_rows(rows, actor):
    for row in rows:
        # Reutilização exacta, sem alterar metadados de obras existentes.
        defaults = {}
        if row.get('tipo'):
            defaults['kind'] = row['tipo']
        if row.get('sistema'):
            defaults.update(classification=row['sistema'], class_code=row['classificacao'])
        work, created = Work.objects.get_or_create(
            title=row['titulo'], language=row['idioma'], state=Work.State.DRAFT, defaults=defaults,
        )
        if not created and any(getattr(work, key) != value for key, value in defaults.items()):
            raise ValidationError('Tipo ou classificação em conflito com outro rascunho.')
        for name in filter(None, (a.strip() for a in row['autores'].split(';'))):
            author, _ = Author.objects.get_or_create(name=name)
            work.authors.add(author)
        edition, _ = Edition.objects.get_or_create(
            work=work, label=row['edicao'], year=int(row['ano']) if row['ano'] else None,
            publisher=row['editora'], defaults={'institution': row.get('instituicao', '')},
        )
        if row.get('instituicao') and edition.institution != row['instituicao']:
            raise ValidationError('Instituição em conflito com outra edição.')
        if row.get('identificador'):
            Identifier.objects.get_or_create(edition=edition, scheme=row['esquema'], value=row['identificador'])
        Copy.objects.create(edition=edition, location=Location.objects.get(name=row['localizacao']), inventory=row['inventario'])
    record(actor, 'collection', 'Importou exemplares por CSV', 'csv', count=len(rows))
