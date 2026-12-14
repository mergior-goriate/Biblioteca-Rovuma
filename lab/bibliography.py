"""Import/export metadata only. Never export private notes or paths."""
from io import StringIO
import json
import re

from citeproc import CitationStylesStyle, CitationStylesBibliography, Citation, CitationItem, formatter
from citeproc.source.json import CiteProcJSON
from citeproc.source.bibtex.bibparse import BibTeXParser
from citeproc_styles import get_style_filepath


STYLES = {"apa": "APA 7", "elsevier-vancouver": "Vancouver", "harvard-cite-them-right": "Harvard",
          "ieee": "IEEE", "chicago-author-date": "Chicago"}
TYPES = {"article-journal": ("JOUR", "article"), "book": ("BOOK", "book"), "chapter": ("CHAP", "incollection"),
         "report": ("RPRT", "techreport"), "paper-conference": ("CONF", "inproceedings"),
         "thesis": ("THES", "misc"), "webpage": ("ELEC", "misc"), "document": ("GEN", "misc")}
FIELDS = {"title": ("TI", "title"), "year": ("PY", "year"), "journal": ("JO", "journal"),
          "publisher": ("PB", "publisher"), "volume": ("VL", "volume"), "issue": ("IS", "number"),
          "pages": ("SP", "pages"), "url": ("UR", "url"), "doi": ("DO", "doi")}


def authors(ref):
    return [a.strip() for a in ref.authors.splitlines() if a.strip()]


def csl(ref):
    data = {"id": str(ref.pk), "type": ref.kind, "title": ref.title}
    if ref.year:
        data["issued"] = {"date-parts": [[ref.year]]}
    people = []
    for line in authors(ref):
        family, _, given = line.partition(",")
        people.append({"family": family.strip(), "given": given.strip()} if given else {"literal": line})
    if people:
        data["author"] = people
    for name, key in [("doi", "DOI"), ("journal", "container-title"), ("pages", "page"), ("url", "URL"),
                      ("publisher", "publisher"), ("volume", "volume"), ("issue", "issue")]:
        if getattr(ref, name):
            data[key] = getattr(ref, name)
    return data


def render_list(rows, style):
    rows = [row for row in rows if row.authors.strip() and row.year]
    if not rows:
        return []
    processor = CitationStylesStyle(get_style_filepath(style), validate=False)
    bib = CitationStylesBibliography(processor, CiteProcJSON([csl(ref) for ref in rows]), formatter.plain)
    for ref in rows:
        bib.register(Citation([CitationItem(str(ref.pk))]))
    bib.sort()
    return [re.sub(r"^(\[\d+\])(?=\S)", r"\1 ", str(s)) for s in bib.bibliography()]


def clean(value):
    return " ".join(str(value or "").split())


def bib_escape(value):
    return re.sub(r'([#$%&_{}])', r'\\\1', clean(value).replace("\\", " "))


def serialize(rows, fmt):
    if fmt in STYLES:
        return "\n\n".join(render_list(rows, fmt))
    if fmt == "json":
        return json.dumps([{k: getattr(r, k) for k in (*FIELDS, "authors", "kind")} for r in rows],
                          ensure_ascii=False, indent=2)
    blocks = []
    for r in rows:
        if fmt == "ris":
            lines = ["TY  - " + TYPES[r.kind][0], *["AU  - " + clean(a) for a in authors(r)]]
            lines.extend(f"{t[0]}  - {clean(getattr(r, k))}" for k, t in FIELDS.items() if getattr(r, k))
            lines.append("ER  - ")
        else:
            lines = ["@" + TYPES[r.kind][1] + "{rovuma" + str(r.pk) + ","]
            if r.authors:
                lines.append("  author = {" + " and ".join(map(bib_escape, authors(r))) + "},")
            for k, t in FIELDS.items():
                if getattr(r, k):
                    label = "booktitle" if k == "journal" and r.kind in ("chapter", "paper-conference") else t[1]
                    lines.append("  " + label + " = {" + bib_escape(getattr(r, k)) + "},")
            lines.append("}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"


class BoundedInput(StringIO):
    """Stop a parser waiting for missing delimiters after end of input."""
    empty_reads = 0

    def read(self, size=-1):
        value = super().read(size)
        if not value:
            self.empty_reads += 1
            if self.empty_reads > 4:
                raise ValueError("BibTeX incompleto")
        return value


def parse(text):
    text = text.strip()
    if text.startswith("["):
        rows = json.loads(text)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError
        return [{k: row.get(k, "") for k in (*FIELDS, "authors", "kind")} for row in rows]
    entries = []
    if text.startswith("@"):
        if re.search(r"@(string|preamble)\b", text, re.I):
            raise ValueError
        for r in BibTeXParser(BoundedInput(text)).values():
            row = {k: r.get(tags[1], "") for k, tags in FIELDS.items()}
            row["journal"] = row["journal"] or r.get("booktitle", "")
            row["authors"] = "\n".join(re.split(r"\s+and\s+", r.get("author", "")))
            row["kind"] = next((k for k, t in TYPES.items() if r.document_type == t[1] and t[1] != "misc"), "document")
            entries.append(row)
        return entries
    current = None
    tags = {t[0]: k for k, t in FIELDS.items()}
    tags.update(T1="title", JF="journal", T2="journal", Y1="year")
    for line in text.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition("  -")
        value = value.strip()
        if not sep:
            raise ValueError
        if key == "TY" and current is None:
            current = {"kind": next((k for k, t in TYPES.items() if t[0] == value), "document")}
        elif current is None or key == "TY":
            raise ValueError
        elif key == "ER":
            entries.append(current)
            current = None
        elif key in ("AU", "A1"):
            current["authors"] = (current.get("authors", "") + "\n" + value).strip()
        elif key == "EP" and current.get("pages"):
            current["pages"] += "-" + value
        elif key in tags:
            current[tags[key]] = value.split("/")[0] if tags[key] == "year" else value
    if current is not None:
        raise ValueError
    return entries
