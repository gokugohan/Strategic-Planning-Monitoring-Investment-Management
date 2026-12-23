"""Authentication endpoints.

Login is two-step when two-factor authentication applies:

  POST /api/auth/login/        email + password
     -> {"user": ...} and session cookies            (no 2FA)
     -> {"mfa_required": true, "mfa_token": ...}       (2FA enabled: send a code)
     -> {"mfa_setup_required": true, "mfa_token": ...} (2FA mandatory, not enrolled)
  POST /api/auth/mfa/verify/   mfa_token + code (authenticator or recovery code)
  POST /api/auth/mfa/setup/    start enrolment (logged in, or with a setup mfa_token)
  POST /api/auth/mfa/enable/   confirm enrolment with a code -> recovery codes

Session tokens are only ever sent as httpOnly cookies (see cookies.py).
"""

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.exceptions import ValidationError as DjangoValidationError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from . import lockout, mfa, oidc
from .cookies import REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies, set_oidc_cookies
from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    MFACodeSerializer,
    MFADisableSerializer,
    MFAPendingCodeSerializer,
    MFAPendingSerializer,
    UserSerializer,
    raise_if_locked,
    register_failure_or_lock,
)


def start_session(request, user, payload: dict | None = None, http_status=status.HTTP_200_OK):
    """Issue session cookies, reset lockout, write the login to the audit log."""
    lockout.clear(user.email)
    user_logged_in.send(sender=user.__class__, request=request, user=user)
    body = {"user": UserSerializer(user).data, **(payload or {})}
    return set_auth_cookies(Response(body, status=http_status), RefreshToken.for_user(user))


def _invalid_code(request, user):
    user_login_failed.send(
        sender=user.__class__,
        credentials={"email": user.email, "reason": "invalid 2FA code"},
        request=request,
    )
    register_failure_or_lock(user.email)
    return Response({"code": ["Invalid or already used code."]}, status=status.HTTP_400_BAD_REQUEST)


class PublicAuthView(APIView):
    """Login-flow endpoint: no session needed. Keeps 401 (not 403) for bad
    credentials, which DRF only sends when a WWW-Authenticate value exists."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'


def _expired_token():
    return Response(
        {"detail": "Your sign-in step has expired. Please sign in again."},
        status=status.HTTP_401_UNAUTHORIZED,
    )


class LocalLoginOnly(BasePermission):
    """Django's own password and 2FA steps: only while local login is enabled,
    and never for a session that came from Keycloak, which then owns both."""

    message = "Passwords and two-factor authentication are managed in Keycloak."

    def has_permission(self, request, view):
        return settings.LOCAL_LOGIN_ENABLED and not isinstance(request.auth, oidc.KeycloakClaims)


class LoginView(PublicAuthView):
    permission_classes = [LocalLoginOnly]

    @extend_schema(request=LoginSerializer)
    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        if user.mfa_enabled:
            return Response(
                {"mfa_required": True, "mfa_token": mfa.make_pending_token(user, mfa.PURPOSE_VERIFY)}
            )
        if mfa.mfa_required_for(user):
            return Response(
                {"mfa_setup_required": True, "mfa_token": mfa.make_pending_token(user, mfa.PURPOSE_SETUP)}
            )
        return start_session(request, user)


class MFAVerifyView(PublicAuthView):
    """Second login step: authenticator code or a recovery code."""

    permission_classes = [LocalLoginOnly]

    @extend_schema(request=MFAPendingCodeSerializer)
    def post(self, request):
        s = MFAPendingCodeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = mfa.read_pending_token(s.validated_data["mfa_token"], mfa.PURPOSE_VERIFY)
        if user is None or not user.mfa_enabled:
            return _expired_token()
        raise_if_locked(user.email)
        if not mfa.verify_second_factor(user, s.validated_data["code"]):
            return _invalid_code(request, user)
        return start_session(
            request, user, {"recovery_codes_remaining": mfa.remaining_recovery_codes(user)}
        )


def _enrolment_user(request, mfa_token: str | None):
    """The logged-in user, or the user named by a setup token during login."""
    if request.user and request.user.is_authenticated:
        return request.user, False
    user = mfa.read_pending_token(mfa_token or "", mfa.PURPOSE_SETUP)
    return user, True


class MFASetupView(APIView):
    permission_classes = [LocalLoginOnly]  # logged-in user, or a valid setup token

    @extend_schema(request=MFAPendingSerializer)
    def post(self, request):
        s = MFAPendingSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user, _ = _enrolment_user(request, s.validated_data.get("mfa_token"))
        if user is None:
            return _expired_token()
        if user.mfa_enabled:
            return Response(
                {"detail": "Two-factor authentication is already enabled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        secret = mfa.start_enrolment(user)
        return Response({"secret": secret, "otpauth_uri": mfa.provisioning_uri(user, secret)})


class MFAEnableView(APIView):
    permission_classes = [LocalLoginOnly]  # logged-in user, or a valid setup token

    @extend_schema(request=MFAPendingCodeSerializer)
    def post(self, request):
        s = MFAPendingSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        code_s = MFACodeSerializer(data=request.data)
        code_s.is_valid(raise_exception=True)
        user, during_login = _enrolment_user(request, s.validated_data.get("mfa_token"))
        if user is None:
            return _expired_token()
        raise_if_locked(user.email)
        codes = mfa.confirm_enrolment(user, code_s.validated_data["code"])
        if codes is None:
            return _invalid_code(request, user)
        payload = {"recovery_codes": codes}
        if during_login:
            return start_session(request, user, payload)
        return Response({"user": UserSerializer(user).data, **payload})


class MFADisableView(APIView):
    # Own-account endpoint: open to every signed-in user, including external
    # roles that the default HasInternalAccess would refuse.
    permission_classes = [IsAuthenticated]
    """Turn 2FA off (password + current code). Not allowed where 2FA is mandatory."""

    @extend_schema(request=MFADisableSerializer)
    def post(self, request):
        user = request.user
        # A Keycloak session of a user with 2FA has already passed the second
        # factor (cookies.py), and SPIMIS cannot check a Keycloak password.
        via_keycloak = isinstance(request.auth, oidc.KeycloakClaims)
        s = MFADisableSerializer(data=request.data)
        if not via_keycloak:
            s.is_valid(raise_exception=True)
        if mfa.mfa_required_for(user):
            return Response(
                {"detail": "Two-factor authentication is mandatory for your role."},
                status=status.HTTP_403_FORBIDDEN,
            )
        if not user.mfa_enabled:
            return Response({"detail": "Two-factor authentication is not enabled."}, status=400)
        if via_keycloak:
            mfa.disable(user)
            return Response({"user": UserSerializer(user).data})
        if not user.check_password(s.validated_data["password"]):
            return Response({"password": ["Wrong password."]}, status=status.HTTP_400_BAD_REQUEST)
        raise_if_locked(user.email)
        if not mfa.verify_second_factor(user, s.validated_data["code"]):
            return _invalid_code(request, user)
        mfa.disable(user)
        return Response({"user": UserSerializer(user).data})


class MFARecoveryCodesView(APIView):
    # Own-account endpoint: open to every signed-in user, including external
    # roles that the default HasInternalAccess would refuse.
    permission_classes = [IsAuthenticated, LocalLoginOnly]
    """Replace all recovery codes (requires a current code)."""

    @extend_schema(request=MFACodeSerializer)
    def post(self, request):
        s = MFACodeSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        user = request.user
        if not user.mfa_enabled:
            return Response({"detail": "Two-factor authentication is not enabled."}, status=400)
        raise_if_locked(user.email)
        if not mfa.verify_totp(user, s.validated_data["code"]):
            return _invalid_code(request, user)
        return Response({"recovery_codes": mfa.regenerate_recovery_codes(user)})


class CookieTokenRefreshView(PublicAuthView):
    """Rotate the session using the httpOnly refresh cookie."""

    # Checks no password; a per-address limit would sign out shared offices.
    throttle_classes = []

    def post(self, request):
        raw = request.COOKIES.get(REFRESH_COOKIE) or request.data.get("refresh")
        if not raw:
            return Response({"detail": "Not signed in."}, status=status.HTTP_401_UNAUTHORIZED)
        if oidc.issued_by_keycloak(raw):
            return self._refresh_keycloak(raw)
        if not settings.LOCAL_LOGIN_ENABLED:
            return self._expired()
        s = TokenRefreshSerializer(data={"refresh": raw})
        try:
            s.is_valid(raise_exception=True)
        except (TokenError, AuthenticationFailed):  # expired, revoked, or user disabled
            return self._expired()
        data = s.validated_data
        response = Response({"detail": "ok"})
        return set_auth_cookies(response, data.get("refresh", raw), data["access"])

    @staticmethod
    def _expired():
        return clear_auth_cookies(
            Response({"detail": "Session expired."}, status=status.HTTP_401_UNAUTHORIZED)
        )

    def _refresh_keycloak(self, raw):
        try:
            tokens = oidc.refresh(raw)
            # Also refuses users disabled in SPIMIS since the last refresh.
            oidc.authenticate_access_token(tokens["access_token"])
        except oidc.OIDCUnavailable:
            # Not the user's fault: keep the cookies so the session can resume.
            return Response(
                {"detail": "The sign-in service is unavailable."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (oidc.OIDCRejected, AuthenticationFailed, KeyError):
            return self._expired()
        return set_oidc_cookies(Response({"detail": "ok"}), tokens)


class LogoutView(PublicAuthView):
    """Revoke the refresh token and clear the session cookies."""

    # Checks no password; a per-address limit would sign out shared offices.
    throttle_classes = []

    def post(self, request):
        raw = request.COOKIES.get(REFRESH_COOKIE)
        if raw and oidc.issued_by_keycloak(raw):
            oidc.end_session(raw)
        elif raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass
        return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))


class MeView(RetrieveUpdateAPIView):
    # Own-account endpoint: open to every signed-in user, including external
    # roles that the default HasInternalAccess would refuse.
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    @extend_schema(responses=UserSerializer)
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(responses=UserSerializer)
    def put(self, request, *args, **kwargs):
        return super().put(request, *args, **kwargs)

    @extend_schema(responses=UserSerializer)
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated, LocalLoginOnly]

    @extend_schema(request=ChangePasswordSerializer, responses={200: None, 400: None})
    def post(self, request, *args, **kwargs):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = self.request.user
        if not user.check_password(serializer.validated_data["old_password"]):
            return Response({"old_password": ["Wrong password."]}, status=status.HTTP_400_BAD_REQUEST)

        new_password = serializer.validated_data["new_password"]
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            return Response({"new_password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save()
        # End every session, then give this device a fresh one.
        revoke_all_refresh_tokens(user)
        response = Response(
            {"detail": "Password updated successfully. Please sign in again on your other devices."},
            status=status.HTTP_200_OK,
        )
        return set_auth_cookies(response, RefreshToken.for_user(user))


def revoke_all_refresh_tokens(user):
    """Blacklist every outstanding refresh token, ending the user's sessions."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)
