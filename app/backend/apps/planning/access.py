"""Who may read a goal: its lead ministry, the ministries supporting it, and
national staff. Writes stay with the lead ministry (role write matrix)."""

from django.db.models import Q

from apps.rbac.matrix import has_internal_access

from .models import StrategicGoal


def goals_visible_to(user, qs=None):
    qs = StrategicGoal.objects.all() if qs is None else qs
    if not has_internal_access(user):
        return qs.none()
    if user.has_national_scope:
        return qs
    if not user.ministry_id:
        return qs.none()
    supported = StrategicGoal.supporting_ministries.through.objects.filter(
        ministry_id=user.ministry_id
    ).values("strategicgoal_id")
    return qs.filter(Q(ministry_id=user.ministry_id) | Q(pk__in=supported))
