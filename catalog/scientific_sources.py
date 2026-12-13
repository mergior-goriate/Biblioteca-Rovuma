"""Search adapters for public scientific repositories."""
import os
import re
from datetime import date, datetime, timezone
from urllib.parse import quote, urlsplit

LIMIT = 8
PREPRINT = 'Preprint · revisão por pares não confirmada'
DATASET = 'Conjunto de dados'
DOI = re.compile(r'10\.[0-9]{4,9}/[^\s<>]+', re.IGNORECASE)


def https_link(value, host=None):
    if not isinstance(value, str) or not value or len(value) > 2048:
        return ''
    if '\\' in value or any(ord(char) <= 32 for char in value):
        return ''
    try:
        url = urlsplit(value)
        if (url.scheme == 'https' and url.hostname and (host is None or url.hostname == host)
                and url.username is None and url.password is None and url.port in (None, 443)):
            return value
    except ValueError:
        pass
    return ''


def doi_link(value):
    if isinstance(value, str) and DOI.fullmatch(value):
        return 'https://doi.org/' + quote(value, safe='/')
    return ''


def names(values):
    return ', '.join(value for value in (values or [])[:8] if isinstance(value, str))


def person(item, first, last):
    return ' '.join(value for value in (item.get(first), item.get(last)) if isinstance(value, str))


def result(title, authors='', year='', url='', *, kind='', doi='', full_text='', published=''):
    from .research import row

    entry = row(title, authors, str(year or '')[:4], https_link(url) or doi_link(doi))
    if entry and entry['url']:
        entry.update(doi=doi if doi_link(doi) else "", kind=kind, full_text_url=https_link(full_text), published_url=doi_link(published))
        return entry
    return None


def hal(term, fetch):
    data = fetch('https://api.archives-ouvertes.fr/search/', {
        'q': term, 'rows': LIMIT, 'fl': 'title_s,authFullName_s,producedDateY_i,uri_s,docType_s,fileMain_s',
    })
    kinds = {'ART': 'Artigo depositado', 'THESE': 'Tese', 'HDR': 'Habilitação',
             'UNDEFINED': 'Manuscrito depositado', 'REPORT': 'Relatório', 'COUV': 'Capítulo', 'OUV': 'Livro'}
    return [result(i.get('title_s'), names(i.get('authFullName_s')), i.get('producedDateY_i'),
                   https_link(i.get('uri_s'), 'hal.science'), kind=kinds.get(i.get('docType_s'), 'Registo HAL'),
                   full_text=https_link(i.get('fileMain_s'), 'hal.science'))
            for i in data['response']['docs'][:LIMIT]]


def bdtd(term, fetch):
    data = fetch('https://bdtd.ibict.br/vufind/api/v1/search', {'lookfor': term, 'type': 'AllFields', 'limit': LIMIT})
    rows = []
    for item in data['records'][:LIMIT]:
        identifier = str(item.get('id', ''))
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,200}', identifier):
            continue
        authors = item.get('authors') or {}
        primary = list(authors.get('primary') or [])
        kind = 'Tese' if 'doctoralThesis' in (item.get('formats') or []) else 'Tese ou dissertação'
        years = item.get('publicationDates') or []
        rows.append(result(item.get('title'), names(primary), next(iter(years), ''),
                           'https://bdtd.ibict.br/vufind/Record/' + identifier, kind=kind))
    return rows


def zenodo(term, fetch, *, african=False):
    path = 'communities/africarxiv/records' if african else 'records'
    data = fetch('https://zenodo.org/api/' + path, {'q': term, 'size': LIMIT})
    kinds = {'preprint': PREPRINT, 'dataset': DATASET, 'thesis': 'Tese', 'publication': 'Publicação',
             'article': 'Artigo depositado', 'report': 'Relatório', 'software': 'Software', 'book': 'Livro'}
    rows = []
    for item in data['hits']['hits'][:LIMIT]:
        metadata = item['metadata']
        creators = metadata.get('creators') or []
        resource = metadata.get('resource_type') or {}
        identifier = str(item.get('id', ''))
        url = 'https://zenodo.org/records/' + identifier if re.fullmatch(r'[0-9]+', identifier) else ''
        rows.append(result(metadata.get('title'), names([c.get('name') for c in creators[:8]]),
                           metadata.get('publication_date'), url, doi=item.get('doi'),
                           kind=kinds.get(resource.get('subtype') or resource.get('type'), 'Registo científico')))
    return rows


def osf(term, fetch):
    data = fetch('https://api.osf.io/v2/preprints/', {
        'filter[title]': term, 'page[size]': 16, 'include': 'bibliographic_contributors',
    })
    people = {item['id']: item for item in data.get('included', []) if item.get('type') == 'users'}
    rows = []
    for item in data['data']:
        attributes = item['attributes']
        if attributes.get('date_withdrawn') or attributes.get('public') is False or attributes.get('is_latest_version') is False:
            continue
        url = https_link((item.get('links') or {}).get('html'), 'osf.io')
        identifier = item.get('id', '')
        if not url and re.fullmatch(r'[a-z0-9]+(?:_v[0-9]+)?', identifier):
            url = 'https://osf.io/' + identifier.split('_')[0] + '/'
        contributors = item.get('relationships', {}).get('bibliographic_contributors', {}).get('data') or []
        authors = names([people.get(c.get('id'), {}).get('attributes', {}).get('full_name') for c in contributors[:8]])
        rows.append(result(attributes.get('title'), authors, attributes.get('date_published'), url, kind=PREPRINT))
    return rows


def openreview(term, fetch):
    data = fetch('https://api2.openreview.net/notes/search', payload={'term': term, 'limit': 25})
    rows = []
    for item in data['notes']:
        identifier = item.get('id', '')
        if (identifier != item.get('forum') or 'everyone' not in (item.get('readers') or [])
                or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', identifier)):
            continue
        content = item['content']
        year = datetime.fromtimestamp((item.get('pdate') or item.get('cdate') or 0) / 1000, timezone.utc).year
        rows.append(result(content.get('title', {}).get('value'), names(content.get('authors', {}).get('value')),
                           year if year > 1970 else '', 'https://openreview.net/forum?id=' + identifier,
                           kind='Manuscrito ou artigo · consultar pareceres públicos na fonte'))
    return rows


def core(term, fetch):
    data = fetch('https://api.core.ac.uk/v3/search/works', {'q': term, 'limit': LIMIT},
                 {'Authorization': 'Bearer ' + os.environ['CORE_API_KEY']})
    return [result(i.get('title'), names([a.get('name') for a in (i.get('authors') or [])[:8]]),
                   i.get('yearPublished'), 'https://core.ac.uk/works/' + str(i['id']) if isinstance(i.get('id'), int) else '',
                   doi=i.get('doi'), full_text=i.get('downloadUrl')) for i in data['results'][:LIMIT]]


def dataverse(term, fetch):
    data = fetch('https://dataverse.harvard.edu/api/search', {'q': term, 'type': 'dataset', 'per_page': LIMIT})
    return [result(i.get('name'), names(i.get('authors')), i.get('published_at'), i.get('url'),
                   doi=str(i.get('global_id') or '').removeprefix('doi:'), kind=DATASET)
            for i in data['data']['items'][:LIMIT]]


def figshare(term, fetch):
    data = fetch('https://api.figshare.com/v2/articles/search', payload={'search_for': term, 'limit': LIMIT})
    kinds = {'dataset': DATASET, 'preprint': PREPRINT, 'figure': 'Figura', 'thesis': 'Tese',
             'journal contribution': 'Material de publicação', 'software': 'Software'}
    return [result(i.get('title'), year=i.get('published_date'), url=i.get('url_public_html'), doi=i.get('doi'),
                   kind=kinds.get(i.get('defined_type_name'), 'Material de investigação')) for i in data[:LIMIT]]


def dryad(term, fetch):
    data = fetch('https://datadryad.org/api/v2/search', {'q': term, 'per_page': LIMIT})
    return [result(i.get('title'), names([person(a, 'firstName', 'lastName') for a in (i.get('authors') or [])[:8]]),
                   i.get('publicationDate'), doi=str(i.get('identifier') or '').removeprefix('doi:'), kind=DATASET)
            for i in data['_embedded']['stash:datasets'][:LIMIT]]


class InvalidSearch(ValueError):
    pass


def rxiv(provider, term, fetch):
    if DOI.fullmatch(term):
        path = quote(term, safe='/') + '/na'
    else:
        dates = term.split('/')
        if len(dates) != 2 or any(not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', day) for day in dates):
            raise InvalidSearch('Indique um DOI ou duas datas no formato AAAA-MM-DD/AAAA-MM-DD.')
        try:
            start, end = map(date.fromisoformat, dates)
        except ValueError as exc:
            raise InvalidSearch('Indique datas válidas no formato AAAA-MM-DD/AAAA-MM-DD.') from exc
        if not 0 <= (end - start).days <= 31:
            raise InvalidSearch('Indique um intervalo de até 31 dias, com a data inicial primeiro.')
        path = f'{start}/{end}/0'
    data = fetch(f'https://api.biorxiv.org/details/{provider}/{path}')
    rows, seen = [], set()
    for item in reversed(data['collection']):
        doi = item.get('doi')
        if not doi_link(doi) or doi in seen:
            continue
        seen.add(doi)
        rows.append(result(item.get('title'), item.get('authors'), item.get('date'), kind=PREPRINT, doi=doi,
                           published=item.get('published')))
    return rows


def europe_pmc(term, fetch):
    data = fetch('https://www.ebi.ac.uk/europepmc/webservices/rest/search',
                 {'query': term, 'format': 'json', 'pageSize': LIMIT, 'resultType': 'lite'})
    rows = []
    for item in data['resultList']['result'][:LIMIT]:
        source, identifier, pmcid = (str(item.get(field) or '') for field in ('source', 'id', 'pmcid'))
        url = 'https://europepmc.org/article/' + source + '/' + identifier if (
            re.fullmatch(r'[A-Z]{2,8}', source) and re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', identifier)
        ) else ''
        full_text = ('https://europepmc.org/articles/' + pmcid
                     if item.get('isOpenAccess') == 'Y' and re.fullmatch(r'PMC[0-9]+', pmcid) else '')
        rows.append(result(item.get('title'), item.get('authorString'), item.get('pubYear'), url, doi=item.get('doi'),
                           kind=PREPRINT if source == 'PPR' else 'Publicação científica', full_text=full_text))
    return rows


ADAPTERS = {'hal': hal, 'bdtd': bdtd, 'zenodo': zenodo, 'africarxiv': lambda term, fetch: zenodo(term, fetch, african=True),
            'osf': osf, 'openreview': openreview, 'core': core, 'dataverse': dataverse, 'figshare': figshare,
            'dryad': dryad, 'europepmc': europe_pmc}
