from datetime import date, timezone as utc
from uuid import UUID
from xml.etree import ElementTree as ET
import re

from django.conf import settings
from django.core import signing
from django.http import HttpResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from .models import Revision

OAI = "http://www.openarchives.org/OAI/2.0/"
DC = "http://purl.org/dc/elements/1.1/"
OAI_DC = OAI + "oai_dc/"
XSI = "http://www.w3.org/2001/XMLSchema-instance"
LIMIT = 50
OPTIONS = {
    "Identify": set(), "ListSets": set(), "ListMetadataFormats": {"identifier"},
    "GetRecord": {"identifier", "metadataPrefix"},
    "ListRecords": {"metadataPrefix", "from", "until", "set"},
    "ListIdentifiers": {"metadataPrefix", "from", "until", "set"},
}


def metadata(row):
    return {
        "title": [row.title], "creator": [s.strip() for s in row.authors.splitlines() if s.strip()],
        "description": [row.abstract], "type": [row.kind], "format": ["application/pdf"],
        "date": [str(row.year)], "language": [row.language],
        "subject": [s.strip() for s in row.keywords.split(",") if s.strip()],
        "publisher": ["Universidade Rovuma"], "contributor": [row.faculty, row.department.name],
        "identifier": [row.identifier] + ([row.pid] if row.pid else []),
        "rights": [row.licence, row.get_access_display()] + ([f"Embargo até {row.release}"] if row.release else []),
    }


def element(row):
    dc = ET.Element("oai_dc:dc", {"xmlns:oai_dc": OAI_DC, "xmlns:dc": DC, "xmlns:xsi": XSI,
                                   "xsi:schemaLocation": OAI_DC + " " + OAI + "oai_dc.xsd"})
    for key, values in metadata(row).items():
        for value in values:
            ET.SubElement(dc, "dc:" + key).text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", value)
    return dc


def dc_xml(row):
    return ET.tostring(element(row), encoding="utf-8", xml_declaration=True)


def add(parent, tag, value):
    ET.SubElement(parent, tag).text = str(value)


def header(parent, row):
    node = ET.SubElement(parent, "header")
    add(node, "identifier", row.identifier)
    add(node, "datestamp", row.published.astimezone(utc.utc).date())


def full(parent, row):
    node = ET.SubElement(parent, "record")
    header(node, row)
    ET.SubElement(node, "metadata").append(element(row))


@require_http_methods(["GET", "POST"])
def oai(request):
    params = request.POST if request.method == "POST" else request.GET
    verb = params.get("verb")
    base = request.build_absolute_uri(request.path)
    root = ET.Element("OAI-PMH", {"xmlns": OAI, "xmlns:xsi": XSI,
                                  "xsi:schemaLocation": OAI + " " + OAI + "OAI-PMH.xsd"})
    add(root, "responseDate", timezone.now().astimezone(utc.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    req = ET.SubElement(root, "request")
    req.text = base

    def response(code=None):
        if code:
            if code in ("badVerb", "badArgument"):
                req.attrib.clear()
            ET.SubElement(root, "error", code=code).text = code
        return HttpResponse(ET.tostring(root, encoding="utf-8", xml_declaration=True), content_type="application/xml")

    if verb not in OPTIONS or len(params.getlist("verb")) != 1:
        return response("badVerb")
    if any(len(params.getlist(k)) != 1 or not params[k] or not params[k].isprintable() for k in params):
        return response("badArgument")
    args = params.dict()
    args.pop("verb")
    offset = 0
    if "resumptionToken" in args:
        if len(args) != 1 or verb not in ("ListRecords", "ListIdentifiers"):
            return response("badArgument")
        try:
            token_verb, args, offset = signing.loads(args["resumptionToken"], salt="repo.oai", max_age=3600)
        except signing.BadSignature:
            return response("badResumptionToken")
        if token_verb != verb:
            return response("badResumptionToken")
    if set(args) - OPTIONS[verb]:
        return response("badArgument")
    req.attrib.update(params.dict())
    if "metadataPrefix" in OPTIONS[verb]:
        if "metadataPrefix" not in args:
            return response("badArgument")
        if args["metadataPrefix"] != "oai_dc":
            return response("cannotDisseminateFormat")
    if verb == "ListSets" or "set" in args:
        return response("noSetHierarchy")
    rows = Revision.objects.filter(state="live").select_related("department").order_by("published", "pk")
    if verb == "GetRecord" or "identifier" in args:
        if "identifier" not in args:
            return response("badArgument")
        try:
            row = rows.get(deposit_id=UUID(args["identifier"].removeprefix("urn:uuid:")))
        except (ValueError, Revision.DoesNotExist):
            return response("idDoesNotExist")
        if args["identifier"] != row.identifier:
            return response("idDoesNotExist")
    if verb == "Identify":
        node = ET.SubElement(root, verb)
        first = rows.first()
        add(node, "repositoryName", "Biblioteca Rovuma FC")
        add(node, "baseURL", base)
        add(node, "protocolVersion", "2.0")
        add(node, "adminEmail", settings.OAI_ADMIN_EMAIL)
        add(node, "earliestDatestamp", first.published.astimezone(utc.utc).date() if first else "1970-01-01")
        add(node, "deletedRecord", "no")
        add(node, "granularity", "YYYY-MM-DD")
    elif verb == "ListMetadataFormats":
        node = ET.SubElement(ET.SubElement(root, verb), "metadataFormat")
        add(node, "metadataPrefix", "oai_dc")
        add(node, "schema", OAI + "oai_dc.xsd")
        add(node, "metadataNamespace", OAI_DC)
    elif verb == "GetRecord":
        full(ET.SubElement(root, verb), row)
    else:
        with timezone.override(utc.utc):
            try:
                for key, lookup in (("from", "gte"), ("until", "lte")):
                    if key in args:
                        day = date.fromisoformat(args[key])
                        if day.isoformat() != args[key]:
                            return response("badArgument")
                        rows = rows.filter(**{"published__date__" + lookup: day})
                if args.get("from", "") > args.get("until", "9999-12-31"):
                    return response("badArgument")
            except ValueError:
                return response("badArgument")
            batch = list(rows[offset:offset + LIMIT + 1])
        if not batch:
            return response("badResumptionToken" if offset else "noRecordsMatch")
        node = ET.SubElement(root, verb)
        for row in batch[:LIMIT]:
            (full if verb == "ListRecords" else header)(node, row)
        if len(batch) > LIMIT:
            add(node, "resumptionToken", signing.dumps((verb, args, offset + LIMIT), salt="repo.oai"))
        elif offset:
            ET.SubElement(node, "resumptionToken")
    return response()
