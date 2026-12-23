"""Who may read a goal: its lead ministry, the ministries supporting it, national
staff, and development partners who fund work toward it. Writes stay with the lead ministry (role write matrix)."""

from django.db.models import Q

from apps.rbac.matrix import has_internal_access
from apps.rbac.scoping import scope_queryset_to_user

from .models import StrategicGoal


def goals_visible_to(user, qs=None, *, as_partner=True):
    """``as_partner=False`` leaves out goals a person sees only because they fund
    work toward them: their documents, milestones and progress notes are internal."""
    qs = StrategicGoal.objects.all() if qs is None else qs
    if not has_internal_access(user):
        return qs.none()
    if user.has_national_scope:
        return qs
    if as_partner:
        readable = scope_queryset_to_user(qs, user)
    else:
        readable = qs.filter(ministry_id=user.scope_ministry_id or 0)
    if not user.scope_ministry_id:
        return readable
    supported = StrategicGoal.supporting_ministries.through.objects.filter(
        ministry_id=user.scope_ministry_id
    ).values("strategicgoal_id")
    return qs.filter(Q(pk__in=readable.values("pk")) | Q(pk__in=supported))
