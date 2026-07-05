from rest_framework.routers import DefaultRouter

from .views import MinistryViewSet, MunicipalityViewSet, SectorViewSet

router = DefaultRouter()
router.register("sectors", SectorViewSet, basename="sector")
router.register("ministries", MinistryViewSet, basename="ministry")
router.register("municipalities", MunicipalityViewSet, basename="municipality")

urlpatterns = router.urls
