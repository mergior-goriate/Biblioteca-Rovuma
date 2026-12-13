from .models import Work


RIS_TYPES = {
    Work.Kind.BOOK: "BOOK",
    Work.Kind.MANUAL: "MANUAL",
    Work.Kind.MANUSCRIPT: "MANSCPT",
    Work.Kind.THESIS: "THES",
    Work.Kind.ARTICLE: "JOUR",
    Work.Kind.EBOOK: "EBOOK",
    Work.Kind.SCIENTIFIC_ARTICLE: "JOUR",
    Work.Kind.DOCTORATE: "THES",
    Work.Kind.MASTERS: "THES",
    Work.Kind.REPORT: "RPRT",
    Work.Kind.PROCEEDINGS: "CONF",
    Work.Kind.MAP: "MAP",
    Work.Kind.MONOGRAPH: "BOOK",
    Work.Kind.ENCYCLOPEDIA: "ENCYC",
    Work.Kind.DICTIONARY: "DICT",
    Work.Kind.MULTIMEDIA: "MULTI",
}

BIBTEX_TYPES = {
    Work.Kind.BOOK: "book", Work.Kind.EBOOK: "book", Work.Kind.MANUAL: "manual",
    Work.Kind.ARTICLE: "article", Work.Kind.SCIENTIFIC_ARTICLE: "article",
    Work.Kind.DOCTORATE: "phdthesis", Work.Kind.MASTERS: "mastersthesis",
    Work.Kind.REPORT: "techreport", Work.Kind.PROCEEDINGS: "proceedings",
    Work.Kind.MONOGRAPH: "book", Work.Kind.ATLAS: "book",
}
BIBTEX_ESCAPE = str.maketrans({
    "\\": r"\textbackslash{}", "{": r"\textbraceleft{}", "}": r"\textbraceright{}",
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}",
})


def single_line(value):
    return " ".join(str(value).split())


def identifiers(edition, scheme):
    for identifier in edition.identifiers.all():
        if identifier.scheme.strip().lower() == scheme and identifier.value.strip():
            yield single_line(identifier.value)


def bibliography_doi(edition):
    doi = next(identifiers(edition, "doi"), "")
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if doi.lower().startswith(prefix):
            return doi[len(prefix):].strip()
    return doi


def full_title(work):
    return f"{work.title}: {work.subtitle}" if work.subtitle else work.title


def as_ris(edition):
    work = edition.work
    fields = [
        ("TY", RIS_TYPES.get(work.kind, "GEN")),
        ("TI", full_title(work)),
        *(("AU", author.name) for author in work.authors.all()),
        ("PY", edition.year),
        ("ET", edition.label),
        ("PB", edition.publisher),
        ("JO", edition.journal),
        ("VL", edition.volume),
        ("IS", edition.issue),
        ("UR", edition.source_url),
        ("CN", work.class_code),
        ("LA", work.language),
        ("DO", bibliography_doi(edition)),
        *(("SN", value) for value in identifiers(edition, "isbn")),
        *(("SN", value) for value in identifiers(edition, "issn")),
    ]
    return "".join(f"{tag}  - {single_line(value)}\r\n" for tag, value in fields if value) + "ER  - \r\n"


def as_bibtex(edition):
    work = edition.work
    authors = [single_line(author.name).translate(BIBTEX_ESCAPE) for author in work.authors.all()]
    fields = {
        "title": full_title(work),
        "year": edition.year,
        "edition": edition.label,
        "publisher": edition.publisher,
        "journal": edition.journal,
        "volume": edition.volume,
        "number": edition.issue,
        "pages": edition.pages,
        "url": edition.source_url,
        "school" if work.kind in (Work.Kind.DOCTORATE, Work.Kind.MASTERS) else "institution": edition.institution,
        "language": work.language,
        "doi": bibliography_doi(edition),
        "isbn": next(identifiers(edition, "isbn"), ""),
        "issn": next(identifiers(edition, "issn"), ""),
    }
    lines = [f"@{BIBTEX_TYPES.get(work.kind, 'misc')}{{rovuma-{edition.pk},"]
    if authors:
        # Names are stored as display strings. Group names which contain BibTeX's separator.
        names = " and ".join(f"{{{name}}}" if " and " in name else name for name in authors)
        lines.append(f"  author = {{{names}}},")
    for key, value in fields.items():
        if value:
            escaped = single_line(value).translate(BIBTEX_ESCAPE)
            if key == "title":
                escaped = f"{{{escaped}}}"
            lines.append(f"  {key} = {{{escaped}}},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def as_apa(edition):
    """Texto simples; os nomes estruturados têm precedência, sem inferir apelidos."""
    work = edition.work
    names = [single_line(a.apa_name or a.name) for a in work.authors.all()]
    if len(names) > 20:
        author = ', '.join(names[:19]) + ', … ' + names[-1]
    elif len(names) > 1:
        author = ', '.join(names[:-1]) + ', & ' + names[-1]
    else:
        author = names[0] if names else ''
    title = single_line(full_title(work)).rstrip('.')
    year = edition.year or 's.d.'
    title_suffix = ''
    if work.kind in (Work.Kind.DOCTORATE, Work.Kind.MASTERS) or (work.kind == Work.Kind.THESIS and edition.thesis_type):
        description = ', '.join(filter(None, (edition.thesis_type or work.get_kind_display(), edition.institution)))
        title_suffix = f' [{description}]'
    elif work.kind in (Work.Kind.BOOK, Work.Kind.EBOOK, Work.Kind.MANUAL) and edition.edition_number and edition.edition_number > 1:
        title_suffix = f' ({edition.edition_number}.ª ed.)'
    start = f'{author.rstrip(".")}. ({year}). {title}{title_suffix}.' if author else f'{title}{title_suffix}. ({year}).'
    parts = [start]
    if work.kind in (Work.Kind.ARTICLE, Work.Kind.SCIENTIFIC_ARTICLE) and edition.journal:
        publication = edition.journal
        if edition.volume:
            publication += ', ' + edition.volume
        if edition.issue:
            publication += f'({edition.issue})'
        if edition.pages:
            publication += ', ' + edition.pages
        parts.append(publication.rstrip('.') + '.')
    elif edition.publisher:
        parts.append(single_line(edition.publisher).rstrip('.') + '.')
    doi = bibliography_doi(edition)
    if doi.startswith('10.') and '/' in doi:
        parts.append('https://doi.org/' + doi)
    elif edition.source_url:
        parts.append(edition.source_url)
    return ' '.join(parts) + '\n'
