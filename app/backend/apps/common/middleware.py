from django.utils.deprecation import MiddlewareMixin

from .signals import set_current_request_context


class AuditMiddleware(MiddlewareMixin):
    """
    Captures the raw request into thread-local storage.
    Since DRF evaluates authentication in the view layer (after middleware),
    we must store the request and extract the user later when a signal fires.
    """

    def process_request(self, request):
        set_current_request_context(request=request)

    def process_response(self, request, response):
        set_current_request_context(request=None)
        return response

    def process_exception(self, request, exception):
        set_current_request_context(request=None)


class SecurityHeadersMiddleware(MiddlewareMixin):
    """What the pages get from Next.js, for the answers of Django itself: a
    content policy, and no copies of anyone's data in browser or proxy caches."""

    POLICY = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'"
    )

    def process_response(self, request, response):
        policy = self.POLICY
        if request.path.startswith("/api/schema/"):
            policy += " 'unsafe-inline'"  # Swagger UI starts itself with a script in the page
        response.headers.setdefault("Content-Security-Policy", policy)
        if request.path.startswith(("/api/", "/console/")):
            response.headers.setdefault("Cache-Control", "no-store")
        return response
