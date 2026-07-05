from rest_framework.decorators import action
from rest_framework.response import Response


class DependencyCheckMixin:
    """
    Adds GET /{resource}/{id}/dependencies/ to any ModelViewSet.
    Returns a structured impact summary of what will be cascade soft-deleted.

    Subclasses define DEPENDENCY_CONFIG as a list of dicts:
        DEPENDENCY_CONFIG = [
            {
                "label": "Budget Ceilings",
                "accessor": "budget_ceilings",  # reverse relation name on the model
                "name_field": "name",             # field to use as sample display name
                "icon": "bi-safe",
            },
        ]
    """

    DEPENDENCY_CONFIG: list[dict] = []

    @action(detail=True, methods=['get'], url_path='dependencies')
    def dependencies(self, request, pk=None):
        instance = self.get_object()
        impacts = []
        total = 0

        for dep in self.DEPENDENCY_CONFIG:
            related_manager = getattr(instance, dep['accessor'], None)
            if related_manager is None:
                continue
            try:
                # Use all() to include all related (including possibly soft-deleted)
                if hasattr(related_manager, 'all'):
                    qs = related_manager.all()
                else:
                    continue
                count = qs.count()
            except Exception:
                continue

            if count > 0:
                name_field = dep.get('name_field', 'id')
                try:
                    samples = list(qs.values_list(name_field, flat=True)[:5])
                except Exception:
                    samples = []
                impacts.append({
                    'entity': dep['label'],
                    'count': count,
                    'samples': [str(s) for s in samples],
                    'icon': dep.get('icon', 'bi-list'),
                    'will_be_archived': True,
                })
                total += count

        return Response({
            'has_dependencies': total > 0,
            'total_affected': total,
            'impacts': impacts,
            'warning': (
                f'Archiving this record will also archive {total} related record{"s" if total != 1 else ""}.'
                if total > 0 else None
            ),
        })
