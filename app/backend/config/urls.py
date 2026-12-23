from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

from apps.accounts.oidc_views import console_login
from apps.common.views import dashboard_sdg, dashboard_sdp, dashboard_summary, health
from apps.datacollection.views import dashboard_cross_cutting
from apps.planning.views import dashboard_programmes, dashboard_sectors

urlpatterns = [
    path("console/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/dashboard/summary/", dashboard_summary, name="dashboard-summary"),
    path("api/dashboard/sdp/", dashboard_sdp, name="dashboard-sdp"),
    path("api/dashboard/sdg/", dashboard_sdg, name="dashboard-sdg"),
    path("api/dashboard/programmes/", dashboard_programmes, name="dashboard-programmes"),
    path("api/dashboard/sectors/", dashboard_sectors, name="dashboard-sectors"),
    path("api/dashboard/cross-cutting/", dashboard_cross_cutting, name="dashboard-cross-cutting"),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/portal/", include("apps.portal.urls")),
    path("api/", include("apps.common.urls")),
    path("api/", include("apps.organization.urls")),
    path("api/", include("apps.planning.urls")),
    path("api/", include("apps.indicators.urls")),
    path("api/", include("apps.workflow.urls")),
    path("api/", include("apps.proposals.urls")),
    path("api/", include("apps.budget.urls")),
    path("api/", include("apps.datacollection.urls")),
    path("api/", include("apps.reporting.urls")),
    path("api/", include("apps.documents.urls")),
    path("api/", include("apps.notifications.urls")),
    path("api/", include("apps.admin_tools.urls")),
    path("api/", include("apps.backups.urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/schema/swagger-ui/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

if settings.OIDC_ENABLED and not settings.LOCAL_LOGIN_ENABLED:
    urlpatterns.insert(0, path("console/login/", console_login))
