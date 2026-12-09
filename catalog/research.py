"""External scientific discovery. Fixed read-only provider endpoints; only bibliographic metadata."""
import json
import os
import re
from xml.etree.ElementTree import ParseError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from defusedxml.common import DefusedXmlException
from defusedxml.ElementTree import fromstring
from django.core.cache import cache
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from accounts.access import require
from accounts.throttling import admit
from .views import allowed


SOURCES = [
    ('pubmed', 'PubMed', 'Saúde e biomedicina', 'Índice bibliográfico da National Library of Medicine.', 'https://pubmed.ncbi.nlm.nih.gov/', 'API'),
    ('europepmc', 'Europe PMC', 'Saúde e biomedicina', 'Literatura biomédica e das ciências da vida.', 'https://europepmc.org/', 'API'),
    ('crossref', 'Crossref', 'Multidisciplinar', 'Metadados bibliográficos e identificadores DOI.', 'https://search.crossref.org/', 'API'),
    ('openalex', 'OpenAlex', 'Multidisciplinar', 'Publicações, autores e fontes científicas.', 'https://openalex.org/', 'API'),
    ('doaj', 'DOAJ', 'Multidisciplinar', 'Artigos e revistas de acesso aberto.', 'https://doaj.org/', 'API'),
    ('datacite', 'DataCite', 'Dados e repositórios', 'Metadados DOI de dados e outros produtos de investigação.', 'https://commons.datacite.org/', 'API'),
    ('eric', 'ERIC', 'Educação', 'Literatura sobre educação e ensino.', 'https://eric.ed.gov/', 'API'),
    ('scielo', 'SciELO', 'Multidisciplinar', 'Revistas científicas e colecções nacionais, incluindo literatura lusófona.', 'https://search.scielo.org/', 'Ligação externa'),
    ('ajol', 'African Journals Online', 'África', 'Revistas publicadas em África; nem todos os artigos são de acesso aberto.', 'https://www.ajol.info/', 'Ligação externa'),
    ('aim', 'African Index Medicus', 'África', 'Literatura africana de saúde, indexada pela OMS.', 'https://indexmedicus.afro.who.int/', 'Ligação externa'),
    ('scholar', 'Google Académico', 'Multidisciplinar', 'Motor de pesquisa de literatura académica.', 'https://scholar.google.com/', 'Ligação externa'),
    ('doab', 'DOAB', 'Livros', 'Directório de livros académicos de acesso aberto.', 'https://doabooks.org/', 'Ligação externa'),
    ('internet_archive', 'Internet Archive', 'Livros e documentos', 'Pesquisa de livros, manuais e outros textos digitalizados. Consulte as condições de acesso na fonte.', 'https://archive.org/', 'API'),
    ('arxiv', 'arXiv', 'Ciência e tecnologia', 'Preprints; nem todos foram revistos por pares.', 'https://arxiv.org/', 'API'),
    ('agris', 'AGRIS', 'Agricultura e ambiente', 'Literatura sobre alimentação e agricultura da FAO.', 'https://agris.fao.org/', 'Ligação externa'),
    ('scopus', 'Scopus', 'Multidisciplinar', 'Índice comercial; o acesso completo pode exigir subscrição.', 'https://www.scopus.com/', 'Subscrição'),
    ('wos', 'Web of Science', 'Multidisciplinar', 'Índice comercial; o acesso completo pode exigir subscrição.', 'https://www.webofscience.com/', 'Subscrição'),
    ('jstor', 'JSTOR', 'Ciências humanas e sociais', 'Revistas, livros e fontes primárias; acesso variável.', 'https://www.jstor.org/', 'Ligação externa'),
    ('cochrane', 'Cochrane Library', 'Saúde e biomedicina', 'Revisões sistemáticas e registos de ensaios; acesso integral variável.', 'https://www.cochranelibrary.com/', 'Ligação externa'),
    ('bvs', 'Biblioteca Virtual em Saúde (BVS)', 'Saúde e biomedicina', 'Portal regional de informação em saúde.', 'https://pesquisa.bvsalud.org/portal/', 'Ligação externa'),
    ('lilacs', 'LILACS', 'Saúde e biomedicina', 'Literatura latino-americana e das Caraíbas em ciências da saúde.', 'https://lilacs.bvsalud.org/', 'Ligação externa'),
    ('embase', 'Embase', 'Saúde e biomedicina', 'Índice biomédico e farmacológico da Elsevier; requer autorização.', 'https://www.embase.com/', 'Subscrição'),
    ('capes', 'Portal de Periódicos CAPES', 'Multidisciplinar', 'Portal brasileiro de periódicos; conteúdos restritos dependem da elegibilidade institucional.', 'https://www.periodicos.capes.gov.br/', 'Acesso variável'),
    ('bdtd', 'BDTD', 'Teses e dissertações', 'Biblioteca Digital Brasileira de Teses e Dissertações do IBICT.', 'https://bdtd.ibict.br/vufind/', 'Ligação externa'),
    ('researchgate', 'ResearchGate', 'Rede académica', 'Rede de investigadores e partilha académica; acesso às obras depende dos direitos.', 'https://www.researchgate.net/', 'Ligação externa'),
    ('psycinfo', 'APA PsycInfo', 'Psicologia', 'Índice bibliográfico de psicologia e ciências do comportamento; acesso licenciado.', 'https://www.apa.org/pubs/databases/psycinfo', 'Subscrição'),
    ('semantic', 'Semantic Scholar', 'Multidisciplinar', 'Pesquisa de literatura científica multidisciplinar.', 'https://www.semanticscholar.org/', 'Ligação externa'),
    ('science_direct', 'ScienceDirect', 'Multidisciplinar', 'Plataforma de artigos e livros; acesso variável.', 'https://www.sciencedirect.com/', 'Acesso variável'),
    ('ieee', 'IEEE Xplore', 'Engenharia e informática', 'Literatura de engenharia, informática e tecnologia.', 'https://ieeexplore.ieee.org/', 'Acesso variável'),
    ('acm', 'ACM Digital Library', 'Engenharia e informática', 'Literatura de informática e computação.', 'https://dl.acm.org/', 'Acesso variável'),
    ('redalyc', 'Redalyc', 'Multidisciplinar', 'Revistas científicas de acesso aberto.', 'https://www.redalyc.org/', 'Ligação externa'),
    ('rcaap', 'RCAAP', 'Repositórios', 'Repositórios científicos portugueses de acesso aberto.', 'https://www.rcaap.pt/', 'Ligação externa'),
    ('zenodo', 'Zenodo', 'Dados e repositórios', 'Repositório de resultados de investigação.', 'https://zenodo.org/', 'Ligação externa'),
    ('dimensions', 'Dimensions', 'Multidisciplinar', 'Índice de investigação e citações; acesso variável.', 'https://www.dimensions.ai/', 'Acesso variável'),
    ('hinari', 'Research4Life', 'Multidisciplinar', 'Acesso a literatura científica para instituições elegíveis.', 'https://www.research4life.org/', 'Acesso institucional'),

    ('unirovuma', 'Repositório Científico da Universidade Rovuma', 'Repositórios institucionais', 'Produção científica e revistas da UniRovuma.', 'https://revistacientifica.unirovuma.ac.mz/', 'Ligação externa'),
    ('uem', 'Universidade Eduardo Mondlane', 'Repositórios institucionais', 'Serviços de documentação e acesso ao repositório científico da UEM.', 'https://dsd.uem.mz/', 'Ligação externa'),

    ('ufjf', 'Repositório Institucional da UFJF', 'Repositórios institucionais', 'Produção científica da Universidade Federal de Juiz de Fora.', 'https://repositorio.ufjf.br/home', 'Ligação externa'),
    ('who', 'Biblioteca da OMS e IRIS', 'Saúde e biomedicina', 'Publicações e documentos técnicos da Organização Mundial da Saúde.', 'https://www.who.int/library/', 'Ligação externa'),
    ('paho', 'IRIS OPAS', 'Saúde e biomedicina', 'Repositório institucional da Organização Pan-Americana da Saúde.', 'https://iris.paho.org/', 'Ligação externa'),
    ('bvsms', 'Biblioteca Virtual em Saúde do Ministério da Saúde (Brasil)', 'Saúde e biomedicina', 'Publicações técnicas e institucionais em saúde.', 'https://bvsms.saude.gov.br/', 'Ligação externa'),

    ('road', 'ROAD – Directory of Open Access Scholarly Resources', 'Directórios científicos', 'Registos ISSN de revistas, séries, actas, repositórios e blogs académicos de acesso aberto.', 'https://road.issn.org/', 'Ligação externa'),
    ('issn', 'Portal ISSN', 'Directórios científicos', 'Identificação bibliográfica de publicações em série; parte dos registos tem acesso restrito.', 'https://portal.issn.org/', 'Acesso variável'),
    ('latindex', 'Latindex', 'Directórios científicos', 'Directório e catálogo de revistas científicas ibero-americanas, com pesquisa de artigos.', 'https://www.latindex.org/latindex/', 'Ligação externa'),
    ('opendoar', 'OpenDOAR', 'Directórios científicos', 'Directório internacional de repositórios de acesso aberto.', 'https://opendoar.ac.uk/', 'Ligação externa'),
    ('openaire', 'OpenAIRE Explore', 'Repositórios', 'Pesquisa de publicações, dados, software e outros produtos científicos.', 'https://explore.openaire.eu/', 'Ligação externa'),
    ('core', 'CORE', 'Repositórios', 'Agregador de literatura científica de repositórios e revistas de acesso aberto.', 'https://core.ac.uk/', 'Ligação externa'),
    ('base', 'BASE (Bielefeld Academic Search Engine)', 'Repositórios', 'Motor de pesquisa de recursos académicos e repositórios.', 'https://www.base-search.net/', 'Ligação externa'),
    ('lareferencia', 'LA Referencia', 'Repositórios', 'Rede de repositórios científicos da América Latina e Espanha.', 'https://www.lareferencia.info/', 'Ligação externa'),
    ('africarxiv', 'AfricArXiv', 'África', 'Repositório de produção científica africana; depósito não equivale a revisão por pares.', 'https://repository.africarxiv.org/', 'Ligação externa'),
    ('worldcat', 'WorldCat', 'Livros e catálogos', 'Catálogo colectivo internacional de bibliotecas.', 'https://search.worldcat.org/', 'Ligação externa'),
    ('repec', 'RePEc', 'Economia', 'Literatura de economia, incluindo artigos e documentos de trabalho.', 'https://repec.org/', 'Ligação externa'),
    ('oapen', 'OAPEN Library', 'Livros', 'Livros académicos de acesso aberto.', 'https://library.oapen.org/', 'Ligação externa'),

    ('trove', 'Trove – National Library of Australia', 'Bibliotecas internacionais', 'Pesquisa de livros, teses, artigos e colecções digitais de instituições australianas.', 'https://trove.nla.gov.au/', 'Ligação externa'),
    ('informit', 'Informit', 'Multidisciplinar', 'Revistas, livros e relatórios da Austrália e Nova Zelândia; inclui recursos abertos.', 'https://search.informit.org/', 'Acesso variável'),
    ('researchdataau', 'Research Data Australia', 'Dados e repositórios', 'Catálogo australiano de dados de investigação.', 'https://www.researchdata.ardc.edu.au/', 'Ligação externa'),

]
API_SOURCES = {key for key, _, _, _, _, mode in SOURCES if mode == 'API'}
ARCHIVE_PAGE_SIZE = 8
ARCHIVE_MAX_RESULTS = 10_000
ARCHIVE_IDENTIFIER = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}')
ARCHIVE_ORIGIN = 'https://archive.org'


def get_json(endpoint, params=None, headers=None):
    url = endpoint + ('?' + urlencode(params, doseq=True) if params else '')
    req = Request(url, headers={'Accept': 'application/json', 'User-Agent': 'BibliotecaRovuma/1.0', **(headers or {})})
    with urlopen(req, timeout=7) as res:
        data = res.read(2_000_001)
    if len(data) > 2_000_000:
        raise ValueError('Resposta demasiado grande')
    return json.loads(data)


def row(title, authors='', year='', url='', doi=''):
    if isinstance(title, list):
        title = title[0] if title else ''
    title = str(title or '').strip()[:400]
    if not title:
        return None
    # URLs are generated from provider identifiers, not arbitrary upstream link fields.
    if not url and isinstance(doi, str) and doi.startswith('10.') and '/' in doi:
        url = 'https://doi.org/' + quote(doi, safe='/')
    return {'title': title, 'authors': str(authors or '')[:500], 'year': str(year or '')[:20], 'url': url}


def archive_query(term):
    phrase = term.replace('\\', '\\\\').replace('"', '\\"')
    return f'mediatype:texts AND (title:"{phrase}" OR creator:"{phrase}" OR subject:"{phrase}")'


def archive_results(term, page):
    response = get_json('https://archive.org/advancedsearch.php', {
        'q': archive_query(term),
        'output': 'json',
        'rows': ARCHIVE_PAGE_SIZE,
        'page': page,
        'fl[]': ['identifier', 'title', 'creator', 'year'],
    })['response']
    results = []
    for item in response['docs'][:ARCHIVE_PAGE_SIZE]:
        identifier = item.get('identifier', '')
        if not isinstance(identifier, str) or not ARCHIVE_IDENTIFIER.fullmatch(identifier):
            continue
        creators = item.get('creator', '')
        if isinstance(creators, list):
            creators = ', '.join(name for name in creators[:8] if isinstance(name, str))
        year = item.get('year', '')
        if isinstance(year, list):
            year = year[0] if year else ''
        result = row(item.get('title'), creators, year, 'https://archive.org/details/' + identifier)
        if result:
            result['cover_url'] = 'https://archive.org/services/img/' + identifier
            result['kind'] = 'Texto digitalizado'
            result['archive_identifier'] = identifier
            results.append(result)
    total = min(int(response['numFound']), ARCHIVE_MAX_RESULTS)
    return results, total


def archive_full_text_title(record):
    metadata = record.get('metadata', {})
    false_flags = (None, False, '', 'false', '0')
    if (metadata.get('mediatype') != 'texts'
            or record.get('is_dark') not in false_flags
            or metadata.get('access-restricted-item') not in false_flags
            or metadata.get('source') == 'lendinglibrary'):
        return ''

    collections = metadata.get('collection') or []
    if isinstance(collections, str):
        collections = [collections]
    if {'inlibrary', 'printdisabled'} & set(collections):
        return ''

    for file in record.get('files', []):
        name = file.get('name', '')
        if (file.get('private') in false_flags
                and file.get('format') in {'PDF', 'Text PDF', 'Grayscale PDF', 'Image Container PDF'}
                and name.lower().endswith('.pdf')
                and not name.lower().endswith(('_preview.pdf', '_sample.pdf'))):
            title = metadata.get('title', '')
            if isinstance(title, list):
                title = next((part for part in title if isinstance(part, str) and part.strip()), '')
            return title.strip()[:400] if isinstance(title, str) else ''
    return ''


@require(allowed)
@require_safe
@never_cache
def archive_reader(request, identifier):
    if not ARCHIVE_IDENTIFIER.fullmatch(identifier):
        raise Http404
    source_url = f'{ARCHIVE_ORIGIN}/details/{identifier}'
    cache_key = f'archive-embed-title:{identifier}'
    title = cache.get(cache_key)
    if title is None:
        if not admit(request, 'research', 30):
            return redirect(source_url)
        try:
            title = archive_full_text_title(get_json(f'{ARCHIVE_ORIGIN}/metadata/{identifier}'))
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            return redirect(source_url)
        cache.set(cache_key, title, 300)
    if not title:
        return redirect(source_url)

    params = {'fonte': 'internet_archive'}
    term = request.GET.get('q', '').strip()[:150]
    if term:
        params['q'] = term
        page = request.GET.get('pagina', '')
        if re.fullmatch(r'[0-9]{1,4}', page):
            params['pagina'] = page
    return render(request, 'archive_reader.html', {
        'title': title,
        'embed_url': f'{ARCHIVE_ORIGIN}/embed/{identifier}',
        'source_url': source_url,
        'search_url': reverse('research') + '?' + urlencode(params),
    })


def search(provider, term):
    if provider == 'arxiv':
        # The public API asks clients to space requests at least three seconds apart.
        if not cache.add('research:arxiv:request', True, 3):
            raise ValueError('Intervalo mínimo entre pedidos ao arXiv')
        params = urlencode({'search_query': 'all:' + term, 'max_results': 8})
        req = Request(
            'https://export.arxiv.org/api/query?' + params,
            headers={'Accept': 'application/atom+xml', 'User-Agent': 'BibliotecaRovuma/1.0'},
        )
        with urlopen(req, timeout=7) as response:
            data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError('Resposta demasiado grande')
        atom = {'a': 'http://www.w3.org/2005/Atom'}
        feed = fromstring(data)
        results = []
        for entry in feed.findall('a:entry', atom)[:8]:
            identifier = entry.findtext('a:id', '', atom).partition('/abs/')[2]
            if not re.fullmatch(r'(?:[0-9]{4}\.[0-9]{4,5}|[A-Za-z.-]+/[0-9]{7})(?:v[0-9]+)?', identifier):
                raise ValueError('Identificador inesperado na resposta do arXiv')
            title = ' '.join(entry.findtext('a:title', '', atom).split())
            authors = ', '.join(a.findtext('a:name', '', atom) for a in entry.findall('a:author', atom)[:8])
            year = entry.findtext('a:published', '', atom)[:4]
            result = row(title, authors, year, 'https://arxiv.org/abs/' + identifier)
            if result:
                result['kind'] = 'Preprint'
                results.append(result)
        return results
    if provider == 'scopus' and os.getenv('SCOPUS_API_KEY'):
        headers = {'X-ELS-APIKey': os.environ['SCOPUS_API_KEY']}
        if os.getenv('SCOPUS_INST_TOKEN'):
            headers['X-ELS-Insttoken'] = os.environ['SCOPUS_INST_TOKEN']
        items = get_json('https://api.elsevier.com/content/search/scopus',
                         {'query': term, 'count': 8, 'view': 'STANDARD'}, headers).get('search-results', {}).get('entry', [])
        return [row(i.get('dc:title'), i.get('dc:creator'), str(i.get('prism:coverDate', ''))[:4], doi=i.get('prism:doi')) for i in items]
    if provider == 'wos' and os.getenv('WOS_API_KEY'):
        items = get_json('https://api.clarivate.com/apis/wos-starter/v1/documents',
                         {'db': 'WOS', 'q': term, 'limit': 8, 'page': 1},
                         {'X-ApiKey': os.environ['WOS_API_KEY']}).get('hits', [])
        return [row(i.get('title'), ', '.join(a.get('displayName', '') for a in i.get('names', {}).get('authors', [])[:8]),
                    i.get('source', {}).get('publishYear'), doi=i.get('identifiers', {}).get('doi')) for i in items]
    if provider == 'crossref':
        params = {'query.bibliographic': term, 'rows': 8, 'select': 'title,author,published,DOI'}
        if os.getenv('RESEARCH_CONTACT_EMAIL'):
            params['mailto'] = os.environ['RESEARCH_CONTACT_EMAIL']
        items = get_json('https://api.crossref.org/works', params).get('message', {}).get('items', [])
        return [row(i.get('title'), ', '.join(' '.join(filter(None,(a.get('given'),a.get('family')))) for a in i.get('author', [])[:8]), (i.get('published', {}).get('date-parts') or [['']])[0][0], doi=i.get('DOI')) for i in items]
    if provider == 'openalex':
        params = {'search': term, 'per-page': 8, 'select': 'id,display_name,publication_year,authorships,doi'}
        if os.getenv('OPENALEX_API_KEY'):
            params['api_key'] = os.environ['OPENALEX_API_KEY']
        items = get_json('https://api.openalex.org/works', params).get('results', [])
        return [row(i.get('display_name'), ', '.join(a.get('author',{}).get('display_name','') or '' for a in i.get('authorships',[])[:8]), i.get('publication_year'), doi=(i.get('doi') or '').removeprefix('https://doi.org/')) for i in items]
    if provider == 'pubmed':
        root = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
        params = {'db': 'pubmed', 'retmode': 'json', 'tool': 'BibliotecaRovuma'}
        if os.getenv('NCBI_API_KEY'):
            params['api_key'] = os.environ['NCBI_API_KEY']
        if os.getenv('RESEARCH_CONTACT_EMAIL'):
            params['email'] = os.environ['RESEARCH_CONTACT_EMAIL']
        ids = get_json(root+'esearch.fcgi', dict(params, term=term, retmax=8)).get('esearchresult', {}).get('idlist', [])
        ids = [str(i) for i in ids if str(i).isascii() and str(i).isdigit()][:8]
        if not ids:
            return []
        result = get_json(root+'esummary.fcgi', dict(params, id=','.join(ids))).get('result', {})
        return [row(result.get(i, {}).get('title'), ', '.join(a.get('name','') for a in result.get(i,{}).get('authors',[])[:8]), str(result.get(i,{}).get('pubdate',''))[:4], 'https://pubmed.ncbi.nlm.nih.gov/'+i+'/') for i in ids]
    if provider == 'europepmc':
        items = get_json('https://www.ebi.ac.uk/europepmc/webservices/rest/search', {'query': term, 'format':'json','pageSize':8,'resultType':'lite'}).get('resultList',{}).get('result',[])
        return [row(i.get('title'),i.get('authorString'),i.get('pubYear'),doi=i.get('doi')) for i in items]
    if provider == 'datacite':
        items = get_json('https://api.datacite.org/dois', {'query':term,'page[size]':8}).get('data',[])
        attrs = [i.get('attributes',{}) for i in items]
        return [row((i.get('titles') or [{}])[0].get('title'), ', '.join(a.get('name','') or '' for a in i.get('creators',[])[:8]), i.get('publicationYear'), doi=i.get('doi')) for i in attrs]
    if provider == 'doaj':
        items = get_json('https://doaj.org/api/search/articles/'+quote(term,safe=''), {'pageSize':8}).get('results',[])
        articles = [i.get('bibjson',{}) for i in items]
        return [row(i.get('title'), ', '.join(a.get('name','') or '' for a in i.get('author',[])[:8]), i.get('year'), doi=next((x.get('id','') for x in i.get('identifier',[]) if x.get('type')=='doi'), '')) for i in articles]
    if provider == 'eric':
        items = get_json('https://api.ies.ed.gov/eric/', {'search':term,'rows':20,'format':'json','fields':'id,title,author,publicationdateyear'}).get('response',{}).get('docs',[])
        return [row(i.get('title'), ', '.join(i.get('author',[])[:8]), i.get('publicationdateyear'), 'https://eric.ed.gov/?id='+quote(str(i.get('id','')),safe='')) for i in items[:8]]
    return []


@require(allowed)
@require_safe
def research(request):
    from hashlib import sha256
    provider = request.GET.get('fonte','')
    term = request.GET.get('q','').strip()[:150]
    api_sources = API_SOURCES | {key for key, env in [('scopus', 'SCOPUS_API_KEY'), ('wos', 'WOS_API_KEY')] if os.getenv(env)}
    is_archive = provider == 'internet_archive'
    page_param = request.GET.get('pagina', '')
    page = int(page_param) if is_archive and re.fullmatch(r'[0-9]{1,4}', page_param) else 1
    page = max(1, min(page, ARCHIVE_MAX_RESULTS // ARCHIVE_PAGE_SIZE))
    results, total, error = [], 0, ''
    if term and provider in api_sources:
        key = 'research-results:' + sha256(f'{provider}\0{term}\0{page}'.encode()).hexdigest()
        cached = cache.get(key)
        if cached is None:
            if not admit(request, 'research', 30):
                error = 'Limite temporário de pesquisas atingido. Tente mais tarde.'
            else:
                try:
                    if is_archive:
                        results, total = archive_results(term, page)
                    else:
                        results = [r for r in search(provider, term) if r][:8]
                    cache.set(key, (results, total), 300)
                except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, ParseError, DefusedXmlException):
                    error = 'A fonte externa não respondeu ou retornou um formato inesperado. Use a ligação oficial e tente novamente mais tarde.'
        else:
            results, total = cached
    external_search = {
        'scholar': ('https://scholar.google.com/scholar', {'q': term}),
        'arxiv': ('https://arxiv.org/search/', {'query': term, 'searchtype': 'all'}),
        'internet_archive': ('https://archive.org/search', {'query': archive_query(term)}),
        'bvs': ('https://pesquisa.bvsalud.org/portal/', {'q': term}),
        'lilacs': ('https://pesquisa.bvsalud.org/portal/', {'q': term, 'filter[db][]': 'LILACS'}),
        'bdtd': ('https://bdtd.ibict.br/vufind/Search/Results', {'lookfor': term, 'type': 'AllFields'}),
        'scielo': ('https://search.scielo.org/', {'q': term}),
        'jstor': ('https://www.jstor.org/action/doBasicSearch', {'Query': term}),
    }
    sources = [{'key': key, 'name': name, 'area': area, 'description': desc,
                'url': url, 'mode': 'API' if key in api_sources else mode,
                'search_url': external_search[key][0] + '?' + urlencode(external_search[key][1]) if term and key in external_search else ''}
               for key,name,area,desc,url,mode in SOURCES]
    return render(request, 'research.html', {
        'sources': sources, 'provider': provider, 'term': term, 'results': results, 'error': error,
        'searched': bool(term and provider in api_sources),
        'selected_source': next((source for source in sources if source['key'] == provider), None),
        'archive_previous': page - 1 if is_archive and page > 1 else None,
        'archive_next': page + 1 if is_archive and page * ARCHIVE_PAGE_SIZE < total else None,
        'archive_page': page,
    })
