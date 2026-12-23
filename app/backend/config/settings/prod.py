import sys

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Production runs behind one reverse proxy. Set TRUSTED_PROXY_COUNT if there are
# more: with too few, all users look like one address and share its rate limits.
REST_FRAMEWORK["NUM_PROXIES"] = env.int("TRUSTED_PROXY_COUNT", default=1)  # noqa: F405


def _unsafe_settings() -> list[str]:
    """Values from the examples or defaults, which everyone knows."""
    problems = []
    if len(SECRET_KEY) < 50 or "change-me" in SECRET_KEY:  # noqa: F405
        problems.append("DJANGO_SECRET_KEY must be a random value of at least 50 characters.")
    if "*" in ALLOWED_HOSTS:  # noqa: F405
        problems.append("DJANGO_ALLOWED_HOSTS must name the site's addresses, not '*'.")
    if DATABASES["default"]["PASSWORD"] in ("", "spimis", "postgres"):  # noqa: F405
        problems.append("POSTGRES_PASSWORD is empty or a well-known value.")
    if S3_SECRET_KEY == "spimis-secret":  # noqa: F405
        problems.append("S3_SECRET_KEY is still the example value.")
    host, sslmode = DATABASES["default"]["HOST"], DATABASES["default"]["OPTIONS"]["sslmode"]  # noqa: F405
    if host not in ("db", "localhost", "127.0.0.1") and sslmode in ("disable", "allow", "prefer"):
        problems.append("POSTGRES_SSLMODE must be 'require' or stricter for a separate database server.")
    if CORS_ALLOW_ALL_ORIGINS:  # noqa: F405
        problems.append("CORS_ALLOW_ALL_ORIGINS must be off.")
    return problems


# collectstatic runs while the image is built, before there is a configuration.
if "collectstatic" not in sys.argv and (_problems := _unsafe_settings()):
    raise ImproperlyConfigured("Unsafe production settings:\n- " + "\n- ".join(_problems))
