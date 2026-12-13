"""Cataloguing rules shared by the editor, the CSV importer and catalogue search."""
import json
import re
from datetime import timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q

from .models import Author, Edition, Identifier, Work


def edition_metadata(edition):
    work = edition.work
    return {
        "title": work.title, "subtitle": work.subtitle, "kind": work.kind, "language": work.language,
        "classification": work.classification, "class_code": work.class_code, "summary": work.summary,
        "keywords": work.keywords, "terms": work.terms,
        "authors": [{"name": a.name, "apa_name": a.apa_name, "orcid": a.orcid} for a in work.authors.all()],
        "subjects": [s.name for s in work.subjects.all()],
        "edition": {field: getattr(edition, field) for field in (
            "label", "year", "publisher", "institution", "edition_number", "source_url", "journal", "volume",
            "issue", "pages", "thesis_type", "programme", "advisor", "event", "scale", "duration", "series", "extent",
        )},
        "identifiers": [{"scheme": item.scheme, "value": item.value} for item in edition.identifiers.all()],
    }


def as_metadata(edition):
    return json.dumps(edition_metadata(edition), cls=DjangoJSONEncoder, ensure_ascii=False, indent=2) + "\n"


def normalize_orcid(value):
    if not value:
        return None
    digits = re.sub(r"^https?://orcid\.org/", "", value.strip(), flags=re.I).replace("-", "").upper()
    if re.fullmatch(r"[0-9]{15}[0-9X]", digits):
        total = 0
        for digit in digits[:-1]:
            total = (total + int(digit)) * 2
        if digits[-1] == "0123456789X"[(12 - total % 11) % 11]:
            return "-".join(digits[i:i + 4] for i in range(0, 16, 4))
    raise ValidationError("ORCID inválido. Confirme os 16 caracteres e o dígito de controlo.")


def valid_number(digits, lengths):
    if len(digits) not in lengths or not re.fullmatch(r"[0-9]+[0-9X]", digits):
        return False
    if len(digits) == 13:
        return (digits.startswith(("978", "979")) and digits.isdigit()
                and sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(digits)) % 10 == 0)
    total = sum(int(d) * (len(digits) - i) for i, d in enumerate(digits[:-1]))
    return digits[-1] == "0123456789X"[-total % 11]


def normalize_identifier(scheme, value):
    scheme, value = scheme.strip(), value.strip()
    key = scheme.upper()
    if not scheme or not value or len(scheme) > 30 or len(value) > 150:
        raise ValidationError("Preencha o sistema e o valor do identificador dentro dos limites indicados.")
    if key in ("ISBN", "ISSN"):
        digits = re.sub(r"[\s-]", "", value.upper())
        if not valid_number(digits, (10, 13) if key == "ISBN" else (8,)):
            raise ValidationError(f"{key} inválido. Confirme o número e o dígito de controlo.")
        return key, digits if key == "ISBN" else f"{digits[:4]}-{digits[4:]}"
    if key == "DOI":
        doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value, flags=re.I)
        if not re.fullmatch(r"10\.[0-9]{4,9}/\S+", doi):
            raise ValidationError("Indique um DOI válido, com prefixo e sufixo separados por uma barra.")
        return key, doi.lower()
    if key == "HANDLE":
        handle = re.sub(r"^(?:https?://hdl\.handle\.net/|hdl:)", "", value, flags=re.I)
        if not re.fullmatch(r"[^/\s]+/\S+", handle):
            raise ValidationError("Indique o prefixo e o sufixo do Handle.")
        return "Handle", handle
    if key == "URI":
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9+.-]*:\S+", value):
            raise ValidationError("Indique um URI absoluto, incluindo o esquema.")
        return key, value
    return scheme, value


def check_classification(system, code):
    if bool(system) != bool(code):
        raise ValidationError("Indique o sistema e o código de classificação em conjunto.")


def metadata_query(q):
    query = (Q(title__icontains=q) | Q(subtitle__icontains=q) | Q(authors__name__icontains=q)
             | Q(authors__apa_name__icontains=q) | Q(authors__orcid__icontains=q)
             | Q(subjects__name__icontains=q) | Q(keywords__icontains=q)
             | Q(class_code__icontains=q) | Q(editions__identifiers__value__icontains=q)
             | Q(editions__publisher__icontains=q) | Q(editions__institution__icontains=q)
             | Q(editions__journal__icontains=q) | Q(editions__programme__icontains=q)
             | Q(editions__advisor__icontains=q) | Q(editions__event__icontains=q)
             | Q(editions__series__icontains=q))
    try:
        orcid = normalize_orcid(q)
    except ValidationError:
        orcid = None
    if orcid and orcid != q:
        query |= Q(authors__orcid=orcid)
    for scheme in ("ISBN", "ISSN", "DOI", "Handle"):
        try:
            _, normalized = normalize_identifier(scheme, q)
        except ValidationError:
            continue
        if normalized != q:
            query |= Q(editions__identifiers__value__iexact=normalized)
    return query


class AuthorForm(forms.ModelForm):
    orcid = forms.CharField(label="ORCID", required=False, max_length=60,
                            help_text="Identificador individual ou endereço orcid.org. Deixe em branco para entidades.")

    class Meta:
        model = Author
        fields = ("name", "apa_name", "orcid", "affiliation")
        labels = {"name": "Nome completo ou entidade"}

    def clean_orcid(self):
        return normalize_orcid(self.cleaned_data["orcid"])


class IdentifierForm(forms.ModelForm):
    class Meta:
        model = Identifier
        fields = ("scheme", "value")
        labels = {"scheme": "Sistema", "value": "Identificador"}
        widgets = {"scheme": forms.TextInput(attrs={"list": "identifier-schemes"})}

    suggestions = {"identifier-schemes": ("ISBN", "ISSN", "DOI", "Handle", "URI")}

    def clean(self):
        data = super().clean()
        if "scheme" in data and "value" in data and self.has_changed():
            data["scheme"], data["value"] = normalize_identifier(data["scheme"], data["value"])
            if Identifier.objects.filter(scheme=data["scheme"], value=data["value"]).exclude(pk=self.instance.pk).exists():
                raise ValidationError("Este identificador já está registado.")
        return data


class EditionForm(forms.ModelForm):
    def sections(self):
        groups = (
            ("Publicação", (), ("label", "edition_number", "year", "publisher", "institution", "source_url")),
            ("Periódicos e artigos", ("article", "scientific_article", "journal", "periodical", "newspaper"),
             ("journal", "volume", "issue", "pages")),
            ("Formação académica", ("thesis", "doctorate", "masters", "monograph", "teaching"),
             ("thesis_type", "programme", "advisor")),
            ("Congressos", ("proceedings",), ("event",)),
            ("Cartografia", ("map", "atlas"), ("scale",)),
            ("Multimédia", ("multimedia",), ("duration",)),
            ("Série e descrição física", ("archive", "special_collection", "report", "institutional"),
             ("series", "extent")),
        )
        for title, kinds, names in groups:
            fields = [self[key] for key in names]
            opened = (not kinds or self.instance.work.kind in kinds
                      or any(field.errors or field.value() for field in fields))
            yield title, fields, opened

    class Meta:
        model = Edition
        fields = ("label", "edition_number", "year", "publisher", "institution", "source_url",
                  "journal", "volume", "issue", "pages", "thesis_type", "programme", "advisor",
                  "event", "scale", "duration", "series", "extent")
        labels = {"label": "Designação da edição", "year": "Ano", "publisher": "Editora"}
        widgets = {key: forms.TextInput(attrs={"list": key}) for key in ("publisher", "institution")}

    @property
    def suggestions(self):
        return {key: Edition.objects.exclude(**{key: ""}).order_by(key).values_list(key, flat=True).distinct()[:200]
                for key in ("publisher", "institution")}

    def clean_duration(self):
        duration = self.cleaned_data["duration"]
        if duration is not None and duration <= timedelta(0):
            raise ValidationError("A duração deve ser positiva.")
        return duration

    def clean_year(self):
        year = self.cleaned_data["year"]
        if year is not None and not 1 <= year <= 9999:
            raise ValidationError("Indique um ano válido entre 1 e 9999.")
        return year
