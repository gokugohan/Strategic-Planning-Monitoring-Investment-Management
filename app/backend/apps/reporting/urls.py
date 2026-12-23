from django.urls import path
from rest_framework.routers import DefaultRouter

from . import open_data
from .builder import SavedReportViewSet
from .views import (
    comparison,
    comparison_export,
    indicator_sheets,
    programme_report,
    report_export,
    report_list,
    report_preview,
    years,
)

router = DefaultRouter()
router.register("saved-reports", SavedReportViewSet, basename="saved-report")

urlpatterns = [
    *router.urls,
    path("years/", years, name="years"),
    path("compare-years/", comparison, name="compare-years"),
    path("compare-years/export/", comparison_export, name="compare-years-export"),
    path("reports/", report_list, name="report-list"),
    path("reports/indicator-sheets/", indicator_sheets, name="indicator-sheets"),
    path("reports/programmes/<int:pk>/", programme_report, name="programme-report"),
    path("reports/<str:key>/preview/", report_preview, name="report-preview"),
    path("reports/<str:key>/export/", report_export, name="report-export"),
    # Public, no login: published indicators only (TOR open data formats).
    path("open-data/", open_data.catalogue, name="open-data"),
    path("open-data/indicators/", open_data.indicators, name="open-data-indicators"),
    path("open-data/projects/", open_data.projects, name="open-data-projects"),
    path("open-data/values/", open_data.values, name="open-data-values"),
    path("open-data/dashboard/", open_data.dashboard, name="open-data-dashboard"),
    path(
        "open-data/indicators/<slug:code>/",
        open_data.indicator_detail,
        name="open-data-indicator",
    ),
]
