"""Copy SPIMIS accounts into Keycloak, keeping passwords and 2FA devices.

Django's PBKDF2 hashes and TOTP secrets are handed over as they are, so people
sign in with the password they already have. Roles and ministries are not
copied: they stay in SPIMIS. Safe to run again: it only creates what is
missing and never changes an existing Keycloak account.
"""

import base64
import json
import os
from urllib.parse import quote

import urllib3
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User


def password_credential(encoded: str) -> dict | None:
    """Django "pbkdf2_sha256$iterations$salt$hash" as a Keycloak credential."""
    try:
        algorithm, iterations, salt, digest = encoded.split("$")
    except ValueError:
        return None
    if algorithm != "pbkdf2_sha256":
        return None
    return {
        "type": "password",
        "credentialData": json.dumps(
            {"algorithm": "pbkdf2-sha256", "hashIterations": int(iterations), "additionalParameters": {}}
        ),
        "secretData": json.dumps({
            "value": digest, "salt": base64.b64encode(salt.encode()).decode(), "additionalParameters": {},
        }),
    }


def otp_credential(secret: str) -> dict:
    return {
        "type": "otp",
        "userLabel": "SPIMIS",
        "credentialData": json.dumps({
            "subType": "totp", "digits": 6, "counter": 0, "period": 30,
            "algorithm": "HmacSHA1", "secretEncoding": "BASE32",
        }),
        "secretData": json.dumps({"value": secret}),
    }


def representation(user: User) -> dict:
    first, _, last = user.full_name.strip().partition(" ")
    rep = {
        "username": user.email.lower(),
        "email": user.email.lower(),
        "emailVerified": True,  # addresses were assigned by an administrator
        "enabled": True,
        "firstName": first,
        "lastName": last,
        "credentials": [],
        "requiredActions": [],
    }
    password = password_credential(user.password)
    if password:
        rep["credentials"].append(password)
    else:
        rep["requiredActions"].append("UPDATE_PASSWORD")
    if user.mfa_enabled and user.mfa_secret:
        rep["credentials"].append(otp_credential(user.mfa_secret))
    return rep


class Command(BaseCommand):
    help = (
        "Create SPIMIS's active users in Keycloak with their current passwords and 2FA devices. "
        "Reads KEYCLOAK_ADMIN and KEYCLOAK_ADMIN_PASSWORD from the environment."
    )

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show what would be created.")

        parser.add_argument(
            "--relink", action="store_true",
            help="Also handle users whose Keycloak account no longer exists (Keycloak was rebuilt).",
        )

    def handle(self, *args, dry_run=False, relink=False, **options):
        self.server, _, self.realm = settings.OIDC_INTERNAL_ISSUER.partition("/realms/")
        if not self.realm:
            raise CommandError("OIDC_INTERNAL_ISSUER must look like https://host/realms/NAME.")
        self.http = urllib3.PoolManager(timeout=urllib3.Timeout(connect=5, read=30))
        self.headers = {}
        self._sign_in()

        created = linked = no_password = failed = 0
        for user in User.objects.filter(is_active=True).order_by("email"):
            if user.keycloak_id:
                if not relink or self._call("GET", f"users/{user.keycloak_id}", expect=(200, 404)).status == 200:
                    continue
                if not dry_run:
                    User.objects.filter(pk=user.pk).update(keycloak_id=None)
            existing = self._call(
                "GET", f"users?exact=true&email={quote(user.email, safe='')}", expect=(200,)
            ).json()
            if existing:
                # Linked by e-mail at first sign-in, if Keycloak has verified it.
                self.stdout.write(f"  {user.email}: already in Keycloak, left as it is")
                linked += 1
                continue
            rep = representation(user)
            needs_password = "UPDATE_PASSWORD" in rep["requiredActions"]
            no_password += needs_password
            if not dry_run:
                try:
                    resp = self._call("POST", "users", body=rep, expect=(201,))
                except CommandError as exc:
                    failed += 1
                    self.stderr.write(f"  {user.email}: {exc}")
                    continue
                User.objects.filter(pk=user.pk).update(keycloak_id=resp.headers["Location"].rsplit("/", 1)[1])
            note = " (no usable password: set a temporary one in Keycloak)" if needs_password else ""
            self.stdout.write(f"  {user.email}: {'would create' if dry_run else 'created'}{note}")
            created += 1
        self.stdout.write(self.style.SUCCESS(
            f"{'Would create' if dry_run else 'Created'} {created}, already there {linked}, "
            f"without a password {no_password}."
        ))
        if failed:
            raise CommandError(f"{failed} account(s) could not be created; see above.")

    def _sign_in(self):
        username, password = os.environ.get("KEYCLOAK_ADMIN"), os.environ.get("KEYCLOAK_ADMIN_PASSWORD")
        if not username or not password:
            raise CommandError("Set KEYCLOAK_ADMIN and KEYCLOAK_ADMIN_PASSWORD.")
        try:
            resp = self.http.request(
                "POST", f"{self.server}/realms/master/protocol/openid-connect/token",
                fields={"grant_type": "password", "client_id": "admin-cli",
                        "username": username, "password": password},
                encode_multipart=False,
            )
        except urllib3.exceptions.HTTPError as exc:
            raise CommandError(f"Cannot reach Keycloak at {self.server}: {exc}") from exc
        if resp.status != 200:
            raise CommandError(f"Keycloak refused the administrator sign-in (HTTP {resp.status}).")
        self.headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    def _call(self, method, path, *, body=None, expect, retry=True):
        resp = self.http.request(
            method, f"{self.server}/admin/realms/{self.realm}/{path}", headers=self.headers, json=body
        )
        if resp.status == 401 and retry:  # admin tokens last a minute
            self._sign_in()
            return self._call(method, path, body=body, expect=expect, retry=False)
        if resp.status not in expect:
            raise CommandError(f"Keycloak: {method} users failed (HTTP {resp.status}): {resp.data[:300]!r}")
        return resp
