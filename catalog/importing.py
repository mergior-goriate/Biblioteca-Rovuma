"""Importação conservadora de exemplares: cada linha cria uma obra em rascunho."""
import csv
from io import StringIO

from django.db import transaction

from audit.models import record
from .models import Author, Copy, Edition, Location, Work

FIELDS = ('titulo', 'idioma', 'edicao', 'ano', 'editora', 'autores', 'inventario', 'localizacao')


def preview(content):
    rows, errors, seen = [], [], set()
    try:
        reader = csv.DictReader(StringIO(content), strict=True)
        if not reader.fieldnames or set(reader.fieldnames) != set(FIELDS) or len(reader.fieldnames) != len(FIELDS):
            return [], ['Cabeçalho esperado: ' + ','.join(FIELDS)]
        for number, raw in enumerate(reader, 2):
            if number > 501:
                return [], ['Limite de 500 linhas por importação.']
            if None in raw or any(v is None for v in raw.values()):
                errors.append(f'Linha {number}: número de campos incorrecto.'); continue
            row = {k: v.strip() for k, v in raw.items()}
            limits = {'titulo': 300, 'idioma': 80, 'edicao': 150, 'editora': 200, 'inventario': 100, 'localizacao': 200}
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
        work, _ = Work.objects.get_or_create(title=row['titulo'], language=row['idioma'], state=Work.State.DRAFT)
        for name in filter(None, (a.strip() for a in row['autores'].split(';'))):
            author, _ = Author.objects.get_or_create(name=name)
            work.authors.add(author)
        edition, _ = Edition.objects.get_or_create(work=work, label=row['edicao'], year=int(row['ano']) if row['ano'] else None, publisher=row['editora'])
        Copy.objects.create(edition=edition, location=Location.objects.get(name=row['localizacao']), inventory=row['inventario'])
    record(actor, 'collection', 'Importou exemplares por CSV', 'csv', count=len(rows))
