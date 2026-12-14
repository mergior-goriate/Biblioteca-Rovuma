from hashlib import sha256
from xml.etree import ElementTree as ET

from django import forms
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import cache_page, never_cache
from django.views.decorators.http import require_GET
from accounts.throttling import admit
from catalog.metadata import metadata_query
from catalog.views import allowed, visible
from .models import ApiKey


@never_cache
@require_GET
def guide(request):
    from django.shortcuts import render
    return render(request,"api.html")


class Filters(forms.Form):
    q = forms.CharField(max_length=150, required=False)
    after = forms.IntegerField(min_value=0,max_value=2**63-1,required=False)
    limit = forms.IntegerField(min_value=1,max_value=50,required=False)
    format = forms.ChoiceField(choices=[("json","JSON"),("dc","Dublin Core")],required=False)


def metadata(work):
    return dict(id=work.pk,title=work.title,language=work.language,type=work.get_kind_display(),
                creator=[a.name for a in work.authors.all()],subject=[s.name for s in work.subjects.all()],
                identifier=[f"{i.scheme} {i.value}" for e in work.editions.all() for i in e.identifiers.all()],
                url=reverse("work",args=[work.pk]))


def dublin(rows, cursor):
    root = ET.Element("records", {"next":str(cursor or "")})
    for data in rows:
        node = ET.SubElement(root,"record",{"id":str(data["id"])})
        for name in ("title","language","type","creator","subject","identifier","url"):
            for value in data[name] if isinstance(data[name],list) else [data[name]]:
                key = "relation" if name=="url" else name
                ET.SubElement(node,"{http://purl.org/dc/elements/1.1/}"+key).text = value
    return HttpResponse(ET.tostring(root,encoding="utf-8",xml_declaration=True),content_type="application/xml")


@never_cache
@require_GET
def works(request, pk=None):
    if not admit(request,"catalog-api",120):
        return JsonResponse({"error":"Limite de pedidos."},status=429,headers={"Retry-After":"900"})
    user = request.user
    if "Authorization" in request.headers:
        scheme, _, token = request.headers["Authorization"].partition(" ")
        key = ApiKey.objects.select_related("owner").filter(
            digest=sha256(token.encode()).hexdigest(),expires__gt=timezone.now()).first()
        user = key.owner if scheme.lower()=="bearer" and key and key.session_version==key.owner.session_version else None
    if not user or not user.is_authenticated:
        return JsonResponse({"error":"Autenticação necessária."},status=401,headers={"WWW-Authenticate":"Bearer"})
    if not allowed(user):
        return JsonResponse({"error":"Acesso recusado."},status=403)
    form = Filters(request.GET)
    if not form.is_valid():
        return JsonResponse({"errors":form.errors},status=400)
    data = form.cleaned_data
    qs = visible().only("id","title","kind","language").order_by("pk")
    cursor = None
    if pk is not None:
        result = qs.filter(pk=pk).first() if pk <= 2**63-1 else None
        if not result:
            return JsonResponse({"error":"Obra não encontrada."},status=404)
        rows = [metadata(result)]
    else:
        limit = data["limit"] or 20
        if data["q"]:
            qs = qs.filter(metadata_query(data["q"])).distinct()
        batch = list(qs.filter(pk__gt=data["after"] or 0)[:limit+1])
        rows = [metadata(w) for w in batch[:limit]]
        if len(batch)>limit:
            cursor = rows[-1]["id"]
    if data["format"]=="dc":
        return dublin(rows,cursor)
    return JsonResponse({"results":rows,"next":cursor})


@cache_page(3600)
@require_GET
def schema(request):
    fields = {k:{"type":"string"} for k in ("title","language","type","url")}
    fields.update({k:{"type":"array","items":{"type":"string"}} for k in ("creator","subject","identifier")})
    fields["id"] = {"type":"integer"}
    output = {"type":"object","properties":{"next":{"type":"integer","nullable":True},
        "results":{"type":"array","items":{"type":"object","properties":fields}}}}
    paths = {}
    for path, params in [
        ("/api/v1/obras/",[("q",{"type":"string","maxLength":150}),("after",{"type":"integer","minimum":0}),
                           ("limit",{"type":"integer","minimum":1,"maximum":50,"default":20})]),
        ("/api/v1/obras/{id}/",[("id",{"type":"integer"})])]:
        params.append(("format",{"type":"string","enum":["json","dc"]}))
        responses = {"200":{"description":"Metadados publicados","content":{"application/json":{"schema":output},
                     "application/xml":{"schema":{"type":"string"}}}}}
        for status in ("400","401","403","404","429"):
            responses[status] = {"description":"Pedido recusado"}
        paths[path] = {"get":{"parameters":[{"name":key,"in":"path" if key=="id" else "query",
                       "required":key=="id","schema":spec} for key,spec in params],"responses":responses}}
    return JsonResponse({"openapi":"3.0.3","info":{"title":"Biblioteca Rovuma FC","version":"1.0"},
        "paths":paths,"security":[{"bearer":[]},{"session":[]}],"components":{"securitySchemes":{
        "bearer":{"type":"http","scheme":"bearer"},
        "session":{"type":"apiKey","in":"cookie","name":settings.SESSION_COOKIE_NAME}}}})
