from django.urls import path, re_path
from rest_framework.routers import DefaultRouter

from apps.rbac.role_permissions import RolePermissionsView, RolePermissionView

from .views import (
    AppraisalCriterionViewSet,
    FundingSourceAdminViewSet,
    MinistryAdminViewSet,
    MunicipalityAdminViewSet,
    RoleAdminViewSet,
    SectorAdminViewSet,
    SystemSettingsAdminView,
    SystemSettingsImageView,
    SystemSettingsPublicView,
    UserAdminViewSet,
    WorkflowAdminViewSet,
)

router = DefaultRouter()
router.register("users", UserAdminViewSet, basename="portal-user")
router.register("roles", RoleAdminViewSet, basename="portal-role")
router.register("ministries", MinistryAdminViewSet, basename="portal-ministry")
router.register("sectors", SectorAdminViewSet, basename="portal-sector")
router.register("municipalities", MunicipalityAdminViewSet, basename="portal-municipality")
router.register("funding-sources", FundingSourceAdminViewSet, basename="portal-funding-source")
router.register("appraisal-criteria", AppraisalCriterionViewSet, basename="portal-criterion")
router.register("workflows", WorkflowAdminViewSet, basename="portal-workflow")

urlpatterns = [
    path("role-permissions/", RolePermissionsView.as_view(), name="portal-role-permissions"),
    path("role-permissions/<slug:code>/", RolePermissionView.as_view(), name="portal-role-permission"),
    path("settings/", SystemSettingsAdminView.as_view(), name="portal-settings"),
    re_path(
        r"^settings/public/(?P<name>logo|favicon)/$",
        SystemSettingsImageView.as_view(),
        name="portal-settings-image",
    ),
    path("settings/public/", SystemSettingsPublicView.as_view(), name="portal-settings-public"),
] + router.urls
