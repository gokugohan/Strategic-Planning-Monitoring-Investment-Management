from .base import *  # noqa: F401,F403

DEBUG = True
ALLOWED_HOSTS = ["*"]
# Origins come from CORS_ALLOWED_ORIGINS (.env). Allow-all is not compatible
# with credentialed (cookie) requests and would let any site use your session.
