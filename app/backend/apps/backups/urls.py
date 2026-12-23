from django.urls import path

from .views import backup_list, backup_run, backup_verify

urlpatterns = [
    path("admin/backups/", backup_list, name="admin-backups"),
    path("admin/backups/run/", backup_run, name="admin-backups-run"),
    path("admin/backups/<int:pk>/verify/", backup_verify, name="admin-backups-verify"),
]
