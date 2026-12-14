"""Optional OAuth authorization code adapter for one configured university."""
import base64
import hashlib
import json
import secrets
import time
from urllib.parse import quote_plus, urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

from django.conf import settings
from django.contrib.auth import login
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from accounts.models import User
from accounts.access import student_login_allowed
from accounts.throttling import admit
from audit.models import record


class FixedEndpoint(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def configured():
    cfg = settings.INSTITUTION
    if not settings.INSTITUTION_ENABLED or not all(cfg.values()):
        raise Http404
    for field in ("AUTHORIZE","TOKEN","PROFILE","CALLBACK"):
        url = urlsplit(cfg[field])
        if url.scheme != "https" or not url.hostname or url.username or url.fragment or url.query:
            raise Http404
    return cfg


def exchange(cfg, code, verifier):
    client = base64.b64encode((quote_plus(cfg["CLIENT"])+":"+quote_plus(cfg["SECRET"])).encode()).decode()
    opener = build_opener(FixedEndpoint())
    payload = urlencode(dict(code=code,grant_type="authorization_code",redirect_uri=cfg["CALLBACK"],
                             code_verifier=verifier)).encode()
    def fetch(url, auth, data=None):
        request = Request(url,data=data,headers={"Authorization":auth,"Accept":"application/json"})
        with opener.open(request, timeout=5) as response:
            body = response.read(65537)
            if response.status != 200 or len(body)>65536:
                raise ValueError
            return json.loads(body)
    token = fetch(cfg["TOKEN"],"Basic "+client,payload)
    if token["token_type"].lower()!="bearer" or not token["access_token"]:
        raise ValueError
    return fetch(cfg["PROFILE"],"Bearer "+token["access_token"])["sub"]


@never_cache
@require_POST
def start(request):
    cfg = configured()
    if not admit(request,"sso-start",20):
        return HttpResponse(status=429)
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    request.session["university"] = [state,verifier,time.time()]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return redirect(cfg["AUTHORIZE"]+"?"+urlencode(dict(client_id=cfg["CLIENT"],state=state,
        response_type="code",redirect_uri=cfg["CALLBACK"],scope=cfg["SCOPE"],
        code_challenge=challenge,code_challenge_method="S256")))


@never_cache
@require_GET
def callback(request):
    cfg = configured()
    pending = request.session.pop("university",None)
    state = request.GET.get("state","")
    code = request.GET.get("code","")
    if "error" in request.GET or not pending or not state.isascii() or not secrets.compare_digest(state,pending[0]) or not code or len(code)>2048 or not 0 <= time.time()-pending[2] <= 300:
        return HttpResponse("Sessão expirada ou inválida. Inicie novamente.", status=400)
    try:
        subject = exchange(cfg,code,pending[1])
        if not isinstance(subject,str) or not subject.strip() or len(subject)>255:
            raise ValueError
        user = User.objects.get(identity_source="institutional",identity_subject=subject)
        if not user.is_active or user.state!="active" or not student_login_allowed(user):
            raise ValueError
    except (ValueError,OSError,KeyError,TypeError,AttributeError,User.DoesNotExist,User.MultipleObjectsReturned):
        record(None,"credential","Entrada institucional recusada","sso")
        return HttpResponse("Não foi possível validar a conta institucional.", status=403)
    login(request,user,backend="django.contrib.auth.backends.ModelBackend")
    record(user,"credential","Entrada institucional",user.pk)
    return redirect("portal")
