"""A text column that is encrypted in the database and its backups."""

import base64

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.conf import settings
from django.db import models

PREFIX = "enc1:"


def _cipher() -> MultiFernet:
    """Keys derived from DJANGO_SECRET_KEY; former keys can still read."""

    def fernet(secret):
        kdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"spimis.encrypted-field")
        return Fernet(base64.urlsafe_b64encode(kdf.derive(secret.encode())))

    return MultiFernet(
        [fernet(key) for key in (settings.SECRET_KEY, *settings.SECRET_KEY_FALLBACKS)]
    )


class EncryptedCharField(models.CharField):
    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if not value:
            return value
        return PREFIX + _cipher().encrypt(value.encode()).decode()

    def from_db_value(self, value, expression, connection):
        if not value or not value.startswith(PREFIX):
            return value  # empty, or stored before encryption
        try:
            return _cipher().decrypt(value.removeprefix(PREFIX).encode()).decode()
        except InvalidToken:
            # The key was replaced without keeping the former one: no code
            # will match, and an administrator has to reset the second factor.
            return ""
