from rest_framework.routers import DefaultRouter

from .views import (
    BudgetAllocationViewSet,
    BudgetCeilingViewSet,
    CommitmentViewSet,
    ExpenditureViewSet,
    FundingSourceViewSet,
)

router = DefaultRouter()
router.register("funding-sources", FundingSourceViewSet, basename="funding-source")
router.register("budget-ceilings", BudgetCeilingViewSet, basename="budget-ceiling")
router.register("budget-allocations", BudgetAllocationViewSet, basename="budget-allocation")
router.register("commitments", CommitmentViewSet, basename="commitment")
router.register("expenditures", ExpenditureViewSet, basename="expenditure")

urlpatterns = router.urls
