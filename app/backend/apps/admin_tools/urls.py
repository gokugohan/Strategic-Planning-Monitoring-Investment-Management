from django.urls import path

from .views import purge_demo, seed_demo, seed_status, system_health

urlpatterns = [
    path("admin/health/", system_health, name="admin-health"),
    path("admin/seed-demo/", seed_status, name="admin-seed-status"),
    path("admin/seed-demo/seed/", seed_demo, name="admin-seed-demo"),
    path("admin/seed-demo/purge/", purge_demo, name="admin-purge-demo"),
]
