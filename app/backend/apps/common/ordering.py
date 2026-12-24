from django.db.models import F
from rest_framework.filters import OrderingFilter


class StableOrderingFilter(OrderingFilter):
    """``?ordering=``, with empty values last in both directions, and the key
    last of all, so that records with equal values do not move between pages."""

    def filter_queryset(self, request, queryset, view):
        asked = self.get_ordering(request, queryset, view)
        if not asked:
            return queryset
        if any(not isinstance(name, str) for name in asked):
            return queryset.order_by(*asked)
        return queryset.order_by(
            *(
                F(name[1:]).desc(nulls_last=True)
                if name.startswith("-")
                else F(name).asc(nulls_last=True)
                for name in asked
            ),
            "pk",
        )
