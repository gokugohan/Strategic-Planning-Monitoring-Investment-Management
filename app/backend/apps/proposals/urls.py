from rest_framework.routers import DefaultRouter

from .project_views import ProgressReportViewSet, ProjectMilestoneViewSet, ProjectViewSet
from .views import ProjectProposalViewSet

router = DefaultRouter()
router.register("project-proposals", ProjectProposalViewSet, basename="project-proposal")
router.register("projects", ProjectViewSet, basename="project")
router.register("project-milestones", ProjectMilestoneViewSet, basename="project-milestone")
router.register("progress-reports", ProgressReportViewSet, basename="progress-report")

urlpatterns = router.urls
