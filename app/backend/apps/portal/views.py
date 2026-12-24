"""Admin portal — all system-administration management endpoints in one place,
gated to system admins (Spec §8.1/§7.1). Public read endpoints live in their
own apps; this app owns the write/management surface for admins."""

from django.http import FileResponse, Http404
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import mfa
from apps.accounts.models import User
from apps.accounts.notices import security_notice
from apps.accounts.sessions import end_all_sessions
from apps.accounts.throttles import PortalSettingsThrottle
from apps.budget.models import FundingSource
from apps.budget.serializers import FundingSourceSerializer
from apps.organization.models import Ministry, Municipality, Sector
from apps.organization.serializers import (
    MinistrySerializer,
    MunicipalitySerializer,
    SectorSerializer,
)
from apps.proposals.appraisal import CriterionSerializer, propose_criteria
from apps.proposals.models import AppraisalCriterion
from apps.rbac.models import Role
from apps.rbac.permissions import IsSystemAdmin
from apps.workflow import design
from apps.workflow.models import WorkflowDefinition
from apps.workflow.serializers import WorkflowAdminSerializer

from .models import SystemSettings
from .serializers import AdminUserSerializer, RoleSerializer, SystemSettingsSerializer


class AdminViewSet(viewsets.ModelViewSet):
    """Base: system-admin only."""

    permission_classes = [IsSystemAdmin]


class UserAdminViewSet(AdminViewSet):
    """Accounts are deactivated, not deleted: the audit log and every record
    they made must keep naming them."""

    http_method_names = ["get", "post", "put", "patch", "head", "options"]
    queryset = (
        User.objects.select_related("ministry", "region")
        .prefetch_related("roles", "funding_sources")
        .order_by("email")
    )
    serializer_class = AdminUserSerializer
    filterset_fields = ["is_active", "ministry"]
    search_fields = ["email", "full_name"]
    ordering_fields = ["email", "full_name", "ministry__name", "is_active", "created_at"]

    def perform_update(self, serializer):
        user = serializer.save()
        new_password = bool(serializer.validated_data.get("password"))
        must_enrol = mfa.mfa_required_for(user) and not user.mfa_enabled
        if new_password or not user.is_active or must_enrol:
            # The old password may be known to someone else: sign out every device.
            # Or the new role needs two-factor sign-in, which is set up at sign-in.
            end_all_sessions(user)
        if new_password:
            security_notice(user, "password_reset")

    @action(detail=True, methods=["post"], url_path="mfa-reset")
    def mfa_reset(self, request, pk=None):
        """Remove a user's 2FA (lost device). They re-enrol at next login if
        2FA is mandatory for them. All their sessions are ended."""
        user = self.get_object()
        if user.is_superuser and not request.user.is_superuser:
            raise PermissionDenied("Only a superuser can change a superuser's account.")
        mfa.disable(user)
        end_all_sessions(user)
        security_notice(user, "mfa_reset")
        return Response(self.get_serializer(user).data)


class MinistryAdminViewSet(AdminViewSet):
    queryset = Ministry.objects.select_related("sector").all()
    serializer_class = MinistrySerializer
    filterset_fields = ["sector", "is_active"]
    search_fields = ["name", "code"]


class SectorAdminViewSet(AdminViewSet):
    queryset = Sector.objects.all()
    serializer_class = SectorSerializer
    search_fields = ["name", "code"]


class MunicipalityAdminViewSet(AdminViewSet):
    queryset = Municipality.objects.all()
    serializer_class = MunicipalitySerializer
    search_fields = ["name", "code"]


class FundingSourceAdminViewSet(AdminViewSet):
    queryset = FundingSource.objects.all()
    serializer_class = FundingSourceSerializer
    filterset_fields = ["source_type"]
    search_fields = ["name", "code"]


class AppraisalCriterionViewSet(AdminViewSet):
    """The scoring matrix of proposals. Scores already given keep the criteria
    and weights they were given with."""

    queryset = AppraisalCriterion.objects.all()
    serializer_class = CriterionSerializer
    search_fields = ["name"]

    @extend_schema(request=None, responses=CriterionSerializer(many=True))
    @action(detail=False, methods=["post"])
    def propose(self, request):
        """Start from the minimum dimensions of the specification, equal weights."""
        return Response(CriterionSerializer(propose_criteria(), many=True).data, status=201)


class RoleAdminViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSystemAdmin]
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    search_fields = ["name", "code"]


class WorkflowAdminViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSystemAdmin]
    queryset = WorkflowDefinition.objects.prefetch_related("states", "transitions").all()
    serializer_class = WorkflowAdminSerializer
    filterset_fields = ["entity_type", "is_active"]
    search_fields = ["name", "code"]

    @extend_schema(request=design.DesignInput, responses={200: dict})
    @action(detail=True, methods=["put"])
    def design(self, request, pk=None):
        """Save the statuses and steps as a whole, or with ``check_only`` say
        what is wrong with them."""
        definition = self.get_object()
        data = design.DesignInput(data=request.data)
        data.is_valid(raise_exception=True)
        problems = design.save_design(definition.pk, data.validated_data)
        if data.validated_data["check_only"]:
            return Response({"problems": problems})
        return Response(self.get_serializer(self.get_queryset().get(pk=definition.pk)).data)


class SystemSettingsPublicView(APIView):
    """Public read-only endpoint for portal branding/settings."""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PortalSettingsThrottle]

    @extend_schema(responses=SystemSettingsSerializer)
    def get(self, request, *args, **kwargs):
        settings = SystemSettings.load()
        serializer = SystemSettingsSerializer(settings, context={"request": request})
        return Response(serializer.data)


class SystemSettingsImageView(APIView):
    """The portal's logo or browser icon, shown before anyone signs in."""
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PortalSettingsThrottle]

    @extend_schema(
        operation_id="portal_settings_image", responses={(200, "image/*"): bytes}
    )
    def get(self, request, name):
        image = getattr(SystemSettings.load(), name)
        if not image:
            raise Http404
        response = FileResponse(image.open("rb"))
        response["Cache-Control"] = "public, max-age=86400"
        return response


class SystemSettingsAdminView(APIView):
    """Admin read/write endpoint for portal branding/settings."""
    permission_classes = [IsSystemAdmin]

    @extend_schema(responses=SystemSettingsSerializer)
    def get(self, request, *args, **kwargs):
        settings = SystemSettings.load()
        serializer = SystemSettingsSerializer(settings, context={"request": request})
        return Response(serializer.data)

    @extend_schema(request=SystemSettingsSerializer, responses=SystemSettingsSerializer)
    def put(self, request, *args, **kwargs):
        settings = SystemSettings.load()
        serializer = SystemSettingsSerializer(settings, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(request=SystemSettingsSerializer, responses=SystemSettingsSerializer)
    def patch(self, request, *args, **kwargs):
        return self.put(request, *args, **kwargs)

