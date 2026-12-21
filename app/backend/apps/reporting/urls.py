from django.urls import path

from .views import indicator_sheets, programme_report, report_export, report_list

urlpatterns = [
    path("reports/", report_list, name="report-list"),
    path("reports/indicator-sheets/", indicator_sheets, name="indicator-sheets"),
    path("reports/programmes/<int:pk>/", programme_report, name="programme-report"),
    path("reports/<str:key>/export/", report_export, name="report-export"),
]
