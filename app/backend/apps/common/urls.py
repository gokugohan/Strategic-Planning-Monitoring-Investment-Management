from rest_framework.routers import DefaultRouter

from .audit_views import AuditLogViewSet
from .recycle_bin import RecycleBinViewSet

router = DefaultRouter()
router.register('audit-logs', AuditLogViewSet, basename='auditlog')
router.register('recycle-bin', RecycleBinViewSet, basename='recyclebin')

urlpatterns = router.urls
