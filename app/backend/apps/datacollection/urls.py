from django.urls import path
from rest_framework.routers import DefaultRouter

from .period_views import ReportingPeriodViewSet
from .views import (
    IndicatorValueViewSet,
    import_template,
    import_values,
    me_progress,
    sync,
)

router = DefaultRouter()
router.register("indicator-values", IndicatorValueViewSet, basename="indicator-value")
router.register("reporting-periods", ReportingPeriodViewSet, basename="reporting-period")

urlpatterns = [
    path("me-progress/", me_progress, name="me-progress"),
    path("data-collection/sync/", sync, name="dc-sync"),
    path("data-collection/import/", import_values, name="dc-import"),
    path("data-collection/template/", import_template, name="dc-template"),
    *router.urls,
]
