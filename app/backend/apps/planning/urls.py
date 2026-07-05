from rest_framework.routers import DefaultRouter

from .views import (
    ObjectiveViewSet,
    OutcomeViewSet,
    ProgramViewSet,
    StrategicGoalViewSet,
)

router = DefaultRouter()
router.register("strategic-goals", StrategicGoalViewSet, basename="strategic-goal")
router.register("outcomes", OutcomeViewSet, basename="outcome")
router.register("objectives", ObjectiveViewSet, basename="objective")
router.register("programs", ProgramViewSet, basename="program")

urlpatterns = router.urls
