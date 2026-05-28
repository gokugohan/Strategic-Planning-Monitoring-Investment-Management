from rest_framework.routers import DefaultRouter

from .views import WorkflowDefinitionViewSet

router = DefaultRouter()
router.register("workflows", WorkflowDefinitionViewSet, basename="workflow")

urlpatterns = router.urls
