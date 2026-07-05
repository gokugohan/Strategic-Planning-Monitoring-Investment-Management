from django.urls import path

from .views import report_export, report_list

urlpatterns = [
    path("reports/", report_list, name="report-list"),
    path("reports/<str:key>/export/", report_export, name="report-export"),
]
