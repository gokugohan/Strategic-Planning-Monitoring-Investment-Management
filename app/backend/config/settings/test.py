from .dev import *  # noqa: F401,F403

# Keep tests independent of S3 object storage — store uploaded files in memory.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# Capture emails in memory so tests can assert on mail.outbox.
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Run Celery tasks synchronously (no broker/worker needed in tests).
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Faster tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Disable throttling in tests so rate limits don't interfere with API assertions.
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # inherit all base settings  # noqa: F405
    "DEFAULT_THROTTLE_CLASSES": [],
    "DEFAULT_THROTTLE_RATES": {
        "user": None, "portal_settings": None, "sign_in": None, "failed_sign_in": None,
    },
}

# No Redis in unit tests.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# Tests assert the secure defaults, whatever a developer's local .env says.
MFA_REQUIRED_FOR_ADMINS = True
# The demo accounts of the browser tests sign in with a password only.
MFA_REQUIRED_ROLES = []
