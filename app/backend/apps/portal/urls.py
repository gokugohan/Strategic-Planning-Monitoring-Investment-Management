from rest_framework.routers import DefaultRouter

from .views import (
    FundingSourceAdminViewSet,
    MinistryAdminViewSet,
    MunicipalityAdminViewSet,
    RoleAdminViewSet,
    SectorAdminViewSet,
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
router.register("workflows", WorkflowAdminViewSet, basename="portal-workflow")

urlpatterns = router.urls
