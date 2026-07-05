from rest_framework.routers import DefaultRouter

from .views import ProjectProposalViewSet

router = DefaultRouter()
router.register("project-proposals", ProjectProposalViewSet, basename="project-proposal")

urlpatterns = router.urls
