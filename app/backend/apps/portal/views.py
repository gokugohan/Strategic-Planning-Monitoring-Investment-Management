"""Admin portal — all system-administration management endpoints in one place,
gated to system admins (Spec §8.1/§7.1). Public read endpoints live in their
own apps; this app owns the write/management surface for admins."""

from rest_framework import viewsets

from apps.accounts.models import User
from apps.budget.models import FundingSource
from apps.budget.serializers import FundingSourceSerializer
from apps.organization.models import Ministry, Municipality, Sector
from apps.organization.serializers import (
    MinistrySerializer,
    MunicipalitySerializer,
    SectorSerializer,
)
from apps.rbac.models import Role
from apps.rbac.permissions import IsSystemAdmin
from apps.workflow.models import WorkflowDefinition
from apps.workflow.serializers import WorkflowDefinitionSerializer

from .serializers import AdminUserSerializer, RoleSerializer


class AdminViewSet(viewsets.ModelViewSet):
    """Base: system-admin only."""

    permission_classes = [IsSystemAdmin]


class UserAdminViewSet(AdminViewSet):
    queryset = User.objects.select_related("ministry").prefetch_related("roles").all()
    serializer_class = AdminUserSerializer
    filterset_fields = ["is_active", "ministry"]
    search_fields = ["email", "full_name"]
    ordering_fields = ["email", "created_at"]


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


class RoleAdminViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSystemAdmin]
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    search_fields = ["name", "code"]


class WorkflowAdminViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsSystemAdmin]
    queryset = WorkflowDefinition.objects.prefetch_related("states", "transitions").all()
    serializer_class = WorkflowDefinitionSerializer
    filterset_fields = ["entity_type", "is_active"]
    search_fields = ["name", "code"]
