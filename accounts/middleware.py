from django.contrib.auth import logout
from .access import administrative
from django.shortcuts import redirect
from django.utils.cache import add_never_cache_headers


class SessionVersion:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        authenticated = user.is_authenticated
        if authenticated:
            management = administrative(user)
            if (not user.is_active or user.state != user.State.ACTIVE
                    or request.session.get("account_version") != user.session_version
                    or request.session.get("administrative", False) != management):
                logout(request)
                response = redirect("management_login" if request.path.startswith("/gestao-biblioteca/") else "login")
                add_never_cache_headers(response)
                return response
        response = self.get_response(request)
        if authenticated or request.user.is_authenticated:
            add_never_cache_headers(response)
        return response
