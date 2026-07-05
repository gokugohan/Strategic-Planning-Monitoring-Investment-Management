from django.urls import path

from .views import purge_demo, seed_demo, seed_status

urlpatterns = [
    path("admin/seed-demo/", seed_status, name="admin-seed-status"),
    path("admin/seed-demo/seed/", seed_demo, name="admin-seed-demo"),
    path("admin/seed-demo/purge/", purge_demo, name="admin-purge-demo"),
]
