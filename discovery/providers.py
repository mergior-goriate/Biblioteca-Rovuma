"""Read-only connectors. Only fixed endpoints may receive configured credentials."""
import logging
import os
import re
from hashlib import sha256
from urllib.parse import quote, unquote

from django.core.cache import cache
from django.utils.html import strip_tags
from catalog import research, scientific_harvest
from catalog.scientific_sources import DOI, doi_link, https_link, InvalidSearch

logger = logging.getLogger(__name__)
KEYS = {"core": "CORE_API_KEY", "base": "BASE_API_KEY", "openalex": "OPENALEX_API_KEY"}
SOURCES = {s[0]: s[1] for s in research.SOURCES if s[0] in (
    "pubmed", "crossref", "europepmc", "arxiv", "openalex", "openaire", "doaj", "semantic", "base",
    "africarxiv", "zenodo", "biorxiv", "medrxiv", "core", "scielo_preprints", "doab", "oapen",
)}
INTERVAL = {"zenodo": 2, "core": 10, "semantic": 1, "base": 1, "crossref": 1, "openaire": 2}


def values(value):
    return value if isinstance(value, list) else [value] if value else []


def plain(value, limit=500):
    return " ".join(strip_tags(str(value or "")[:limit * 3]).split())[:limit]


def first(value):
    return next(iter(values(value)), "")


def identifier(value):
    value = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", unquote(str(value or "")), flags=re.I).strip()
    return value if DOI.fullmatch(value) else ""


def semantic(term):
    key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
    data = research.get_json("https://api.semanticscholar.org/graph/v1/paper/search", {
        "query": term, "limit": 8,
        "fields": "title,authors,year,externalIds,url,abstract,citationCount,fieldsOfStudy,openAccessPdf,publicationTypes",
    }, headers={"x-api-key": key} if key else None)
    for item in data["data"][:8]:
        yield dict(title=item.get("title"), creators=[a["name"] for a in item.get("authors") or []],
                   year=item.get("year"), doi=(item.get("externalIds") or {}).get("DOI"), url=item.get("url"),
                   abstract=item.get("abstract"), citations=item.get("citationCount"),
                   area=item.get("fieldsOfStudy"), keywords=item.get("fieldsOfStudy"), kind=item.get("publicationTypes"),
                   full_text_url=(item.get("openAccessPdf") or {}).get("url"))


def openaire(term):
    data = research.get_json("https://api.openaire.eu/graph/v4/research-products", {"search": term, "page_size": 8})
    for item in data["results"][:8]:
        doi = next((p.get("value") for p in item.get("pids") or [] if p.get("scheme") == "doi"), "")
        yield dict(title=item.get("mainTitle"), creators=[a["fullName"] for a in item.get("authors") or []],
                   year=str(item.get("publicationDate") or "")[:4], doi=doi, kind=item.get("type"),
                   abstract=first(item.get("descriptions")), institution=[o.get("legalName") for o in item.get("organizations") or []],
                   url="https://explore.openaire.eu/search/result?id=" + quote(item["id"], safe=""))


def base(term):
    data = research.get_json("https://api.base-search.net/cgi-bin/BaseHttpSearchInterface.fcgi",
                             {"apikey": os.environ["BASE_API_KEY"], "func": "PerformSearch",
                              "query": term, "format": "json", "hits": 8}, headers={"Accept": "application/json"})
    for item in data["response"]["docs"][:8]:
        yield dict(title=first(item.get("dctitle")), creators=values(item.get("dccreator")),
                   year=first(item.get("dcyear")), doi=first(item.get("dcdoi")), url=item.get("dclink"),
                   abstract=first(item.get("dcdescription")), area=item.get("dcsubject"), keywords=item.get("dcsubject"), kind=item.get("dctype"),
                   isbn=item.get("dcisbn"), issn=item.get("dcissn"))


def crossref(term):
    doi = identifier(term)
    url = "https://api.crossref.org/works"
    params = {}
    if os.getenv("RESEARCH_CONTACT_EMAIL"):
        params["mailto"] = os.environ["RESEARCH_CONTACT_EMAIL"]
    if doi:
        url += "/" + quote(doi, safe="/")
    else:
        params.update({"query.bibliographic": term, "rows": 8})
    data = research.get_json(url, params)["message"]
    for item in ([data] if doi else data["items"][:8]):
        people = item.get("author") or []
        yield dict(title=first(item.get("title")), doi=item.get("DOI"),
                   creators=[a.get("name") or ", ".join(filter(None, [a.get("family"), a.get("given")])) for a in people],
                   institution=[v.get("name") for a in people for v in a.get("affiliation") or []],
                   year=first(first((item.get("published") or {}).get("date-parts"))),
                   isbn=item.get("ISBN"), issn=item.get("ISSN"), kind=item.get("type"), area=item.get("subject"), keywords=item.get("subject"),
                   citations=item.get("is-referenced-by-count"), journal=first(item.get("container-title")),
                   publisher=item.get("publisher"), volume=item.get("volume"), issue=item.get("issue"), pages=item.get("page"))


def openalex(term):
    data = research.get_json("https://api.openalex.org/works", {
        "search": term, "per_page": 8, "api_key": os.environ["OPENALEX_API_KEY"],
    }, headers={"Accept": "application/json"})
    for item in data["results"][:8]:
        people = item.get("authorships") or []
        source = (item.get("primary_location") or {}).get("source") or {}
        yield dict(title=item.get("display_name"), url=item.get("id"), doi=item.get("doi"),
                   year=item.get("publication_year"), kind=item.get("type"), issn=source.get("issn"),
                   journal=source.get("display_name"), citations=item.get("cited_by_count"),
                   creators=[a["author"]["display_name"] for a in people],
                   institution=[i.get("display_name") for a in people for i in a.get("institutions") or []],
                   area=[v.get("display_name") for v in item.get("topics") or []],
                   keywords=[v.get("display_name") for v in item.get("keywords") or []],
                   full_text_url=(item.get("open_access") or {}).get("oa_url"))


ADAPTERS = {"openalex": openalex, "base": base, "semantic": semantic, "openaire": openaire, "crossref": crossref}


def normalize(raw, source):
    title = plain(raw.get("title"), 400)
    doi = identifier(raw.get("doi")) or identifier(raw.get("url"))
    url = https_link(raw.get("url")) or doi_link(doi)
    if not title or not url:
        return None
    people = [plain(name, 200) for name in (raw.get("creators") or [])[:80] if name]
    data = {key: plain("; ".join(str(i) for i in values(raw.get(key)) if i))
            for key in ("kind", "institution", "area", "keywords", "isbn", "issn", "journal", "publisher", "pages", "volume", "issue")}
    citations = raw.get("citations")
    return dict(**data, title=title, url=url, doi=doi, year=plain(raw.get("year"), 4), creators=people,
                authors="; ".join(people) or plain(raw.get("authors"), 1500),
                citations=citations if isinstance(citations, int) and citations >= 0 else None,
                abstract=plain(raw.get("abstract"), 1200), full_text_url=https_link(raw.get("full_text_url")),
                source=source, origin=SOURCES[source])


def fetch(source, term):
    required = KEYS.get(source)
    if required and not os.getenv(required):
        return [], "Exige uma chave institucional."
    if source in scientific_harvest.FEEDS:
        try:
            return [r for item in scientific_harvest.search(source, term) if item and (r := normalize(item, source))], ""
        except InvalidSearch as exc:
            return [], str(exc)
    key = "discovery:v1:" + sha256((source + "\0" + term).encode()).hexdigest()
    cached = cache.get(key)
    if cached is not None:
        return cached
    group = "zenodo" if source == "africarxiv" else source
    if not cache.add("discovery:gate:" + group, True, INTERVAL.get(group, 1)):
        return [], "Intervalo de consulta em curso. Tente novamente."
    if not cache.add(key + ":busy", True, 20):
        return [], "Consulta já em curso."
    try:
        items = ADAPTERS[source](term) if source in ADAPTERS else research.search(source, term)
        rows = [r for item in items if item and (r := normalize(item, source))][:8]
        cache.set(key, (rows, ""), 300)
        return rows, ""
    except InvalidSearch as exc:
        return [], str(exc)
    except Exception as exc:
        logger.warning("Fonte %s indisponível (%s)", source, type(exc).__name__)
        result = ([], "Fonte temporariamente indisponível.")
        cache.set(key, result, 30)
        return result
    finally:
        cache.delete(key + ":busy")
