from django.urls import path
from rest_framework.routers import DefaultRouter

from .project_views import ProgressReportViewSet, ProjectMilestoneViewSet, ProjectViewSet
from .publication import ProjectPublicationView, WaitingPublicationsView
from .views import ProjectProposalViewSet

router = DefaultRouter()
router.register("project-proposals", ProjectProposalViewSet, basename="project-proposal")
router.register("projects", ProjectViewSet, basename="project")
router.register("project-milestones", ProjectMilestoneViewSet, basename="project-milestone")
router.register("progress-reports", ProgressReportViewSet, basename="progress-report")

urlpatterns = [
    path("projects/publications/", WaitingPublicationsView.as_view(), name="publications"),
    path("projects/<int:pk>/publication/", ProjectPublicationView.as_view(), name="publication"),
    *router.urls,
]
