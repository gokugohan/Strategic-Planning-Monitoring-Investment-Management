from datetime import timedelta
from pathlib import Path

import environ
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
)

SECRET_KEY = env("DJANGO_SECRET_KEY")
# Former keys, so that encrypted columns stay readable after a change of key.
SECRET_KEY_FALLBACKS = env.list("DJANGO_SECRET_KEY_FALLBACKS", default=[])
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
    "drf_spectacular_sidecar",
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
    "apps.official_data",
    "apps.backups",
]

MIDDLEWARE = [
    "apps.common.logs.RequestLogMiddleware",
    "apps.common.middleware.SecurityHeadersMiddleware",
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
# Hosted databases may not have PostGIS, so the default is the standard engine.)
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
        # Keep connections open between requests, and test them before use.
        "CONN_MAX_AGE": env.int("POSTGRES_CONN_MAX_AGE", default=60),
        "CONN_HEALTH_CHECKS": True,
        # "require" or "verify-full" when the database is on another server.
        "OPTIONS": {"sslmode": env("POSTGRES_SSLMODE", default="prefer")},
    }
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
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
S3_REGION = env("S3_REGION", default="us-east-1")
# "path" for a store of our own; hosted stores may need "virtual".
S3_ADDRESSING_STYLE = env("S3_ADDRESSING_STYLE", default="path")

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

# Bulk import of indicator values, and records sent at once by offline devices.
IMPORT_MAX_UPLOAD_MB = env.int("IMPORT_MAX_UPLOAD_MB", default=5)
IMPORT_MAX_ROWS = env.int("IMPORT_MAX_ROWS", default=5000)
SYNC_MAX_RECORDS = env.int("SYNC_MAX_RECORDS", default=500)

# "host:port" of a ClamAV service that checks every uploaded file. Empty: no check.
CLAMAV_ADDRESS = env("CLAMAV_ADDRESS", default="")

STORAGES = {
    "default": {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "endpoint_url": S3_ENDPOINT_URL,
            "access_key": S3_ACCESS_KEY,
            "secret_key": S3_SECRET_KEY,
            "region_name": S3_REGION,
            "addressing_style": S3_ADDRESSING_STYLE,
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
        "apps.common.ordering.StableOrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.common.pagination.StandardResultsSetPagination",
    "PAGE_SIZE": 10,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Reverse proxies in front of Django; used to find the real client address.
    "NUM_PROXIES": env.int("TRUSTED_PROXY_COUNT", default=0),
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "30/min",   # 30 requests / minute for unauthenticated callers
        "user": "300/min",  # 300 requests / minute for authenticated users
        # Per address, and an office may share one (see accounts/throttles.py).
        "portal_settings": env("PORTAL_SETTINGS_RATE", default="600/min"),
        "sign_in": env("SIGN_IN_RATE", default="120/min"),
        "failed_sign_in": env("FAILED_SIGN_IN_RATE", default="100/hour"),
    },
}

# A session ends after this long without use, and in any case this long after the
# person signed in. Data collection without a connection is limited to 7 days, so
# with shorter times people in the field have to sign in again to send their data.
SESSION_IDLE_HOURS = env.int("SESSION_IDLE_HOURS", default=7 * 24)
SESSION_MAX_HOURS = env.int("SESSION_MAX_HOURS", default=7 * 24)
# Everyone whose roles are not only field roles (accounts/sessions.py) works at a
# desk: a working day, and less when the account is not used.
OFFICE_SESSION_HOURS = env.int("OFFICE_SESSION_HOURS", default=12)
OFFICE_IDLE_MINUTES = env.int("OFFICE_IDLE_MINUTES", default=120)
# The Django console (/console/).
SESSION_COOKIE_AGE = OFFICE_IDLE_MINUTES * 60
SESSION_SAVE_EVERY_REQUEST = True

SIMPLE_JWT = {
    # Short-lived access token; the browser renews it silently via the
    # httpOnly refresh cookie.
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(hours=min(SESSION_IDLE_HOURS, SESSION_MAX_HOURS)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}

# Account lockout: after this many consecutive failed logins for one email,
# that account is locked for ACCOUNT_LOCKOUT_SECONDS (counts kept in the cache).
ACCOUNT_LOCKOUT_MAX_ATTEMPTS = env.int("ACCOUNT_LOCKOUT_MAX_ATTEMPTS", default=5)
ACCOUNT_LOCKOUT_SECONDS = env.int("ACCOUNT_LOCKOUT_SECONDS", default=15 * 60)

# Two-factor authentication is mandatory for system administrators unless this
# is set to false (e.g. a local demo), which also turns it off for the roles
# below: they decide or read for the whole country. Other users can opt in.
MFA_REQUIRED_FOR_ADMINS = env.bool("MFA_REQUIRED_FOR_ADMINS", default=True)
MFA_REQUIRED_ROLES = env.list(
    "MFA_REQUIRED_ROLES", default=["approver", "mpie_planner", "auditor"]
)

SPECTACULAR_SETTINGS = {
    "TITLE": "SPIMIS API",
    "DESCRIPTION": "Strategic Planning, Monitoring & Investment Management Information System",
    "VERSION": "1.9.2",
    "SERVE_INCLUDE_SCHEMA": False,
    # The description of the API is for people with an account.
    "SERVE_PERMISSIONS": ["apps.rbac.access.HasInternalAccess"],
    # Swagger UI from this server, not from a public CDN.
    "SWAGGER_UI_DIST": "SIDECAR",
    "SWAGGER_UI_FAVICON_HREF": "SIDECAR",
    "ENUM_NAME_OVERRIDES": {
        "PlanStatusEnum": "apps.planning.models.PlanStatus",
        "MilestoneStatusEnum": "apps.planning.models.MilestoneStatus",
        "IndicatorStatusEnum": "apps.indicators.models.IndicatorStatus",
        "ReviewStatusEnum": "apps.datacollection.models.ReviewStatus",
        "ProjectStageEnum": "apps.proposals.models.ProjectStage",
        "CommitmentStageEnum": "apps.budget.models.Commitment.Stage",
        "AuditActionEnum": "apps.common.models.AuditLog.Action",
    },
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
SERVER_EMAIL = env("SERVER_EMAIL", default=DEFAULT_FROM_EMAIL)
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)  # STARTTLS, port 587
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)  # port 465; then set TLS to false
EMAIL_TIMEOUT = 20
# Comma-separated addresses that receive an e-mail about every server error.
ADMINS = [(address, address) for address in env.list("ERROR_EMAILS", default=[])]

# ---------------------------------------------------------------------------
# Logs: to standard output, for the container platform to collect.
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "apps.common.logs.JsonFormatter"},
        "plain": {"format": "%(levelname)s %(name)s: %(message)s"},
    },
    "filters": {"not_debug": {"()": "django.utils.log.RequireDebugFalse"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": env("LOG_FORMAT", default="plain" if DEBUG else "json"),
        },
        "mail_admins": {
            "class": "django.utils.log.AdminEmailHandler",
            "level": "ERROR",
            "filters": ["not_debug"],
        },
    },
    "root": {"handlers": ["console", "mail_admins"], "level": env("LOG_LEVEL", default="INFO")},
    "loggers": {
        "django": {"handlers": [], "level": "INFO", "propagate": True},
        # The development server's own request lines; RequestLogMiddleware writes ours.
        "django.server": {"handlers": [], "level": "WARNING", "propagate": True},
        # 4xx answers are already in the access log.
        "django.request": {"handlers": [], "level": "ERROR", "propagate": True},
    },
}

# ---------------------------------------------------------------------------
# Celery (async tasks + scheduled jobs) — broker/result backend on Redis.
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default=REDIS_URL)
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TIME_LIMIT = 300
CELERY_WORKER_HIJACK_ROOT_LOGGER = False  # use LOGGING
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True

# Use the DB as the beat schedule backend (django-celery-beat) so the schedule
# is admin-configurable and there is no pickle file committed to the repo.
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# The only place schedules are defined. Use fixed clock times (crontab), not
# intervals: an interval starts over whenever beat restarts, so it may never fire.
CELERY_BEAT_SCHEDULE = {
    # Shown on the system health page.
    "heartbeat": {"task": "apps.common.tasks.heartbeat", "schedule": crontab(minute="*/5")},
    "daily-session-cleanup": {
        "task": "apps.common.tasks.remove_expired_sessions",
        "schedule": crontab(hour=3, minute=0),
    },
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
