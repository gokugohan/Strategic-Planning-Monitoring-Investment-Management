from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import IndicatorTargetViewSet, IndicatorViewSet, disaggregation_dimensions

router = DefaultRouter()
router.register("indicators", IndicatorViewSet, basename="indicator")
router.register("indicator-targets", IndicatorTargetViewSet, basename="indicator-target")

urlpatterns = [
    path("disaggregation-dimensions/", disaggregation_dimensions, name="disaggregation-dimensions"),
    *router.urls,
]
