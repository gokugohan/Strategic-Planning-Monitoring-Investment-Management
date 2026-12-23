"""Describes the sign-in methods in the API documentation."""

from drf_spectacular.extensions import OpenApiAuthenticationExtension

from .cookies import ACCESS_COOKIE


class JWTCookieScheme(OpenApiAuthenticationExtension):
    target_class = "apps.accounts.cookies.JWTCookieAuthentication"
    name = ["sessionCookie", "bearerToken"]

    def get_security_definition(self, auto_schema):
        return [
            {"type": "apiKey", "in": "cookie", "name": ACCESS_COOKIE},
            {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"},
        ]
