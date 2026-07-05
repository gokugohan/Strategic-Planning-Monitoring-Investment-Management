from rest_framework.routers import DefaultRouter
from .views import AuditLogViewSet, RecycleBinViewSet

router = DefaultRouter()
router.register('audit-logs', AuditLogViewSet, basename='auditlog')
router.register('recycle-bin', RecycleBinViewSet, basename='recyclebin')

urlpatterns = router.urls
