from datetime import timedelta
from pathlib import Path

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
)

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "django_celery_beat",
    # Revocable refresh tokens: logout / password change invalidate sessions.
    "rest_framework_simplejwt.token_blacklist",
]

LOCAL_APPS = [
    "apps.common",
    "apps.accounts",
    "apps.rbac",
    "apps.organization",
    "apps.planning",
    "apps.indicators",
    "apps.workflow",
    "apps.proposals",
    "apps.budget",
    "apps.datacollection",
    "apps.reporting",
    "apps.documents",
    "apps.notifications",
    "apps.portal",
    "apps.admin_tools",
    "apps.backups",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.common.middleware.AuditMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database  (Supports both standard PostgreSQL and PostGIS.
# Set DB_ENGINE=django.contrib.gis.db.backends.postgis in environments where
# PostGIS is installed (e.g. local Docker with postgis/postgis image).
# Railway's managed Postgres does NOT have PostGIS, so we default to standard.)
# ---------------------------------------------------------------------------
_db_engine = env("DB_ENGINE", default="django.db.backends.postgresql")

# Only include django.contrib.gis when using the postgis backend
if _db_engine == "django.contrib.gis.db.backends.postgis":
    DJANGO_APPS.append("django.contrib.gis")

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

DATABASES = {
    "default": {
        "ENGINE": _db_engine,
        "NAME": env("POSTGRES_DB", default="spimis"),
        "USER": env("POSTGRES_USER", default="spimis"),
        "PASSWORD": env("POSTGRES_PASSWORD", default="spimis"),
        "HOST": env("POSTGRES_HOST", default="db"),
        "PORT": env("POSTGRES_PORT", default="5432"),
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Internationalization  (English, Portuguese, Tetum)
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en"
TIME_ZONE = "Asia/Dili"
USE_I18N = True
USE_TZ = True

LANGUAGES = [
    ("en", "English"),
    ("pt", "Português"),
    ("tet", "Tetun"),
]
LOCALE_PATHS = [BASE_DIR / "locale"]

# ---------------------------------------------------------------------------
# Static / media / object storage (SeaweedFS / any S3-compatible store for documents)
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

S3_BUCKET = env("S3_BUCKET", default="spimis-documents")
S3_ENDPOINT_URL = env("S3_ENDPOINT_URL", default="http://seaweedfs:8333")
S3_ACCESS_KEY = env("S3_ACCESS_KEY", default="spimis")
S3_SECRET_KEY = env("S3_SECRET_KEY", default="spimis-secret")

# Automated backups (apps.backups): database dump + document copies under
# BACKUP_DIR, which should be separate (and ideally off-site) storage.
BACKUP_DIR = env("BACKUP_DIR", default="/backups")
BACKUP_HOUR = env.int("BACKUP_HOUR", default=1)  # local time (TIME_ZONE)
BACKUP_MINUTE = env.int("BACKUP_MINUTE", default=30)
BACKUP_KEEP_DAILY = env.int("BACKUP_KEEP_DAILY", default=14)
BACKUP_KEEP_WEEKLY = env.int("BACKUP_KEEP_WEEKLY", default=8)
BACKUP_KEEP_MONTHLY = env.int("BACKUP_KEEP_MONTHLY", default=12)
BACKUP_TIMEOUT = env.int("BACKUP_TIMEOUT", default=3600)  # seconds per dump or restore
BACKUP_MAX_AGE_HOURS = env.int("BACKUP_MAX_AGE_HOURS", default=26)  # older = unhealthy

# Uploaded documents: size limit and allowed file types (evidence, reports, maps).
DOCUMENT_MAX_UPLOAD_MB = env.int("DOCUMENT_MAX_UPLOAD_MB", default=25)
DOCUMENT_ALLOWED_EXTENSIONS = set(
    env.list(
        "DOCUMENT_ALLOWED_EXTENSIONS",
        default=[
            "pdf", "doc", "docx", "xls", "xlsx", "csv", "ppt", "pptx", "odt", "ods",
            "txt", "png", "jpg", "jpeg", "geojson", "kml", "kmz", "zip",
        ],
    )
)

STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "endpoint_url": S3_ENDPOINT_URL,
            "access_key": S3_ACCESS_KEY,
            "secret_key": S3_SECRET_KEY,
            "region_name": "us-east-1",
            "addressing_style": "path",  # self-hosted S3 stores use path-style addressing
            "file_overwrite": False,
            "querystring_auth": True,       # signed URLs — documents are not public
            "querystring_expire": 3600,     # URL expires after 1 hour
        },
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        # httpOnly cookie (browser) or Bearer header (API clients)
        "apps.accounts.cookies.JWTCookieAuthentication",
    ),
    # Any authenticated user with an internal role; public_user gets nothing
    # here (public dashboards will have their own endpoints).
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
        "apps.rbac.access.HasInternalAccess",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Rate-limit anonymous callers (e.g. login brute-force protection).
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "30/min",   # 30 requests / minute for unauthenticated callers
        "user": "300/min",  # 300 requests / minute for authenticated users
    },
}

SIMPLE_JWT = {
    # Short-lived access token; the browser renews it silently via the
    # httpOnly refresh cookie.
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# Account lockout: after this many consecutive failed logins for one email,
# that account is locked for ACCOUNT_LOCKOUT_SECONDS (counts kept in the cache).
ACCOUNT_LOCKOUT_MAX_ATTEMPTS = env.int("ACCOUNT_LOCKOUT_MAX_ATTEMPTS", default=5)
ACCOUNT_LOCKOUT_SECONDS = env.int("ACCOUNT_LOCKOUT_SECONDS", default=15 * 60)

# Two-factor authentication is mandatory for system administrators unless this
# is set to false (e.g. a local demo). Other users can always opt in.
MFA_REQUIRED_FOR_ADMINS = env.bool("MFA_REQUIRED_FOR_ADMINS", default=True)

# Keycloak sign-in (OpenID Connect; apps/accounts/oidc.py). Off by default.
OIDC_ENABLED = env.bool("OIDC_ENABLED", default=False)
# Realm URL exactly as browsers see it; it is also the expected token issuer.
OIDC_ISSUER = env("OIDC_ISSUER", default="http://localhost:8180/realms/spimis").rstrip("/")
# The same realm as this server reaches it (differs inside Docker).
OIDC_INTERNAL_ISSUER = env("OIDC_INTERNAL_ISSUER", default=OIDC_ISSUER).rstrip("/")
OIDC_CLIENT_ID = env("OIDC_CLIENT_ID", default="spimis")
OIDC_CLIENT_SECRET = env("OIDC_CLIENT_SECRET", default="")
OIDC_AUDIENCE = env("OIDC_AUDIENCE", default="spimis-api")
OIDC_REDIRECT_URI = env(
    "OIDC_REDIRECT_URI", default="http://localhost:8001/api/auth/oidc/callback/"
)
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000").rstrip("/")
# E-mail/password sign-in against Django. Turns off by itself with Keycloak on;
# set to true to allow both while moving over, or if Keycloak is down.
LOCAL_LOGIN_ENABLED = env.bool("LOCAL_LOGIN_ENABLED", default=not OIDC_ENABLED)

SPECTACULAR_SETTINGS = {
    "TITLE": "SPIMIS API",
    "DESCRIPTION": "Strategic Planning, Monitoring & Investment Management Information System",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:3000"])
CORS_ALLOW_ALL_ORIGINS = env.bool("CORS_ALLOW_ALL_ORIGINS", default=False)
# Session cookies are sent cross-origin (frontend :3000 -> API :8001), so CORS
# must allow credentials and therefore list origins explicitly.
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=CORS_ALLOWED_ORIGINS)
# Optional parent domain for the session cookies, e.g. ".spimis.gov.tl" when the
# frontend and API are on different subdomains.
AUTH_COOKIE_DOMAIN = env("AUTH_COOKIE_DOMAIN", default=None)

REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")

# Shared cache (Redis) so rate limits and login lockout are enforced across all
# gunicorn workers and containers, not per process.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("CACHE_URL", default=REDIS_URL.rsplit("/", 1)[0] + "/1"),
        "KEY_PREFIX": "spimis",
    }
}

# ---------------------------------------------------------------------------
# Email (notifications). Console backend in dev; configure SMTP via env in prod.
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@spimis.tl")

# ---------------------------------------------------------------------------
# Celery (async tasks + scheduled jobs) — broker/result backend on Redis.
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=REDIS_URL)
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TIME_LIMIT = 300
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# Use the DB as the beat schedule backend (django-celery-beat) so the schedule
# is admin-configurable and there is no pickle file committed to the repo.
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# The only place schedules are defined. Use fixed clock times (crontab), not
# intervals: an interval starts over whenever beat restarts, so it may never fire.
CELERY_BEAT_SCHEDULE = {
    # Monday 07:00: email digest of indicator progress to national planners.
    "weekly-indicator-progress-email": {
        "task": "apps.reporting.tasks.email_progress_report",
        "schedule": crontab(day_of_week=1, hour=7, minute=0),
    },
    # Daily 07:00: proposals stuck in review for more than 7 days.
    "daily-stalled-proposal-reminders": {
        "task": "apps.proposals.tasks.remind_stalled_proposals",
        "schedule": crontab(hour=7, minute=0),
        "kwargs": {"days": 7},
    },
    # Nightly backup of the database and documents.
    "nightly-backup": {
        "task": "apps.backups.tasks.scheduled_backup",
        "schedule": crontab(hour=BACKUP_HOUR, minute=BACKUP_MINUTE),
    },
}
