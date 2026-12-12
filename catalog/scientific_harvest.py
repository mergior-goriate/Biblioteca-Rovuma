"""Collect public OAI-PMH metadata and search it locally."""
import re
import unicodedata
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from defusedxml.ElementTree import fromstring
from django.db import transaction
from django.utils import timezone

from .models import ScientificHarvest, ScientificRecord
from .scientific_sources import LIMIT, PREPRINT, InvalidSearch, https_link, result

FEEDS = {
    'scielo_preprints': ('https://preprints.scielo.org/index.php/scielo/oai/', '/index.php/scielo/preprint/view/', PREPRINT),
    'oapen': ('https://library.oapen.org/oai/request', '/handle/', 'Livro ou capítulo'),
    'doab': ('https://directory.doabooks.org/oai/request', '/handle/', 'Livro ou capítulo'),
}
OAI = '{http://www.openarchives.org/OAI/2.0/}'
DC = '{http://purl.org/dc/elements/1.1/}'


def search_text(value):
    return ''.join(char for char in unicodedata.normalize('NFKD', value.casefold())
                   if not unicodedata.combining(char))


def index_ready(source):
    return ScientificHarvest.objects.filter(source=source, completed_through__isnull=False).exists()


def search(source, term):
    matches = ScientificRecord.objects.filter(source=source)
    if not index_ready(source) and not matches.exists():
        raise InvalidSearch('A primeira sincronização desta fonte está pendente. Pode consultar o sítio oficial.')
    words = re.findall(r'[^\W_]+', search_text(term))
    if not words:
        return []
    for word in dict.fromkeys(words):
        matches = matches.filter(search_text__contains=word)
    return [result(item.title, item.authors, item.year, item.url, kind=FEEDS[source][2])
            for item in matches.order_by('-year', 'title', 'id')[:LIMIT]]


def fetch_page(endpoint, token, since):
    params = {'verb': 'ListRecords'}
    if token:
        params['resumptionToken'] = token
    else:
        params['metadataPrefix'] = 'oai_dc'
        if since:
            params['from'] = since.isoformat()
    request = Request(endpoint + '?' + urlencode(params), headers={
        'Accept': 'application/xml', 'User-Agent': 'BibliotecaRovuma/1.0',
    })
    with urlopen(request, timeout=20) as response:
        data = response.read(4_000_001)
    if len(data) > 4_000_000:
        raise ValueError('Resposta OAI-PMH demasiado grande.')
    return fromstring(data)


def records(source, root):
    endpoint, prefix, _ = FEEDS[source]
    host = urlsplit(endpoint).hostname
    for entry in root.findall(f'{OAI}ListRecords/{OAI}record'):
        header = entry.find(f'{OAI}header')
        identifier = header.findtext(f'{OAI}identifier', '').strip()
        if not identifier or len(identifier) > 512:
            continue
        if header.get('status') == 'deleted':
            yield identifier, None
            continue
        metadata = entry.find(f'{OAI}metadata/{{http://www.openarchives.org/OAI/2.0/oai_dc/}}dc')
        if metadata is None:
            raise ValueError('Registo OAI-PMH sem metadados Dublin Core.')

        def fields(name):
            return [element.text.strip() for element in metadata.findall(DC + name)
                    if element.text and element.text.strip()]

        url = next((value for value in fields('identifier')
                    if https_link(value, host)
                    and re.fullmatch(re.escape(prefix) + r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?',
                                     urlsplit(value).path)), '')
        title = next(iter(fields('title')), '')[:400]
        if not title or not url:
            yield identifier, None
            continue
        dates = fields('date')
        year = next((value for value in reversed(dates) if re.fullmatch(r'[0-9]{4}', value)),
                    dates[0][:4] if dates and re.match(r'[0-9]{4}', dates[0]) else '')
        authors = ', '.join(fields('creator'))[:500]
        terms = ' '.join([title, authors, *fields('subject'), *fields('description')])[:16000]
        yield identifier, dict(title=title, authors=authors, year=year, url=url, search_text=search_text(terms))


def harvest_page(source):
    state, _ = ScientificHarvest.objects.get_or_create(source=source)
    started_on = state.started_on or timezone.now().date()
    root = fetch_page(FEEDS[source][0], state.token, state.completed_through)
    error = root.find(f'{OAI}error')
    if error is not None and error.get('code') == 'badResumptionToken' and state.token:
        ScientificHarvest.objects.filter(source=source, token=state.token, started_on=state.started_on,
                                         completed_through=state.completed_through).update(token='')
        return 0, True
    if error is not None and error.get('code') != 'noRecordsMatch':
        raise ValueError(f"Erro OAI-PMH: {error.get('code')}")
    if error is None and root.find(f'{OAI}ListRecords') is None:
        raise ValueError('Resposta OAI-PMH sem a lista de registos.')
    token = root.findtext(f'{OAI}ListRecords/{OAI}resumptionToken', '').strip()
    if token and token == state.token:
        raise ValueError('A fonte devolveu o mesmo cursor.')
    items = dict(records(source, root))
    with transaction.atomic():
        current = ScientificHarvest.objects.select_for_update().get(source=source)
        if (current.token, current.started_on, current.completed_through) != (
            state.token, state.started_on, state.completed_through
        ):
            return 0, True

        ScientificRecord.objects.filter(source=source, identifier__in=[
            identifier for identifier, data in items.items() if data is None
        ]).delete()
        ScientificRecord.objects.bulk_create(
            [ScientificRecord(source=source, identifier=identifier, **data)
             for identifier, data in items.items() if data is not None],
            update_conflicts=True, unique_fields=['source', 'identifier'],
            update_fields=['title', 'authors', 'year', 'url', 'search_text'],
        )
        current.token = token
        current.started_on = started_on if token else None
        if not token:
            current.completed_through = started_on
        current.save(update_fields=['token', 'started_on', 'completed_through'])
    return len(items), bool(token)
