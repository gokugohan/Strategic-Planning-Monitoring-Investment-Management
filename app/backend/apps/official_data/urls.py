from django.urls import path

from .views import (
    official_data,
    official_data_load,
    official_data_publish,
    official_data_purge,
    references,
)

urlpatterns = [
    path("references/", references, name="references"),
    path("admin/official-data/", official_data, name="official-data"),
    path("admin/official-data/load/", official_data_load, name="official-data-load"),
    path("admin/official-data/purge/", official_data_purge, name="official-data-purge"),
    path("admin/official-data/publish/", official_data_publish, name="official-data-publish"),
]
