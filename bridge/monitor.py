import logging
from time import monotonic

log = logging.getLogger("rovuma.performance")


class Timing:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = monotonic()
        response = self.get_response(request)
        elapsed = round((monotonic()-start)*1000)
        if elapsed >= 1000 or response.status_code >= 500:
            route = getattr(request.resolver_match, "url_name", None)
            log.warning("route=%s status=%d duration_ms=%d", route, response.status_code, elapsed)
        return response
