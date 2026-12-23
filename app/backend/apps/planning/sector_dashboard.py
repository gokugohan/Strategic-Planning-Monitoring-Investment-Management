"""Sectoral dashboard (TOR, dashboard 3): for each sector, the goals, targets
and indicators of the SDP, MTP, SDG and ASEAN frameworks.

A goal belongs to the sector of its lead ministry. It is also listed in another
sector whose ministries report indicators on it, with only those indicators, so
every indicator counts in exactly one sector: that of its own ministry.
"""

from collections import defaultdict

from apps.indicators.models import Indicator, IndicatorStatus
from apps.indicators.progress import indicator_row, indicator_summary
from apps.rbac.permissions import scope_queryset_to_user
from apps.rbac.scoping import readable_values

from .models import Framework, StrategicGoal


def sector_dashboard(user, year=None) -> dict:
    goals = {
        g.pk: g
        for g in scope_queryset_to_user(
            StrategicGoal.objects.select_related("ministry__sector").order_by("code", "title"),
            user,
        )
    }
    indicators = scope_queryset_to_user(
        Indicator.objects.filter(status=IndicatorStatus.ACTIVE)
        .select_related("ministry__sector")
        .prefetch_related("targets", readable_values(user))
        .order_by("code"),
        user,
    )

    sectors = {}
    rows = defaultdict(list)  # (sector id, goal id or None) -> indicator rows
    for goal in goals.values():
        sectors[goal.ministry.sector_id] = goal.ministry.sector
    for indicator in indicators:
        sector_id = indicator.ministry.sector_id
        sectors[sector_id] = indicator.ministry.sector
        # A deleted goal, or one the user may not read, counts as no link.
        goal_id = indicator.goal_id if indicator.goal_id in goals else None
        rows[sector_id, goal_id].append(indicator_row(indicator, year))

    def framework_block(sector_id, code, label):
        listed = [
            g
            for g in goals.values()
            if g.framework == code
            and (g.ministry.sector_id == sector_id or rows.get((sector_id, g.pk)))
        ]
        return {
            "code": code,
            "label": label,
            **indicator_summary([r for g in listed for r in rows.get((sector_id, g.pk), [])]),
            "goals": [
                {
                    "id": g.pk,
                    "code": g.code,
                    "title": g.title,
                    "ministry_name": g.ministry.name,
                    "led_here": g.ministry.sector_id == sector_id,
                    "status": g.status,
                    "status_display": g.get_status_display(),
                    "target_year": g.target_year,
                    **indicator_summary(rows.get((sector_id, g.pk), [])),
                    "indicators": rows.get((sector_id, g.pk), []),
                }
                for g in listed
            ],
        }

    return {
        "national": user.has_national_scope or user.is_superuser,
        "frameworks": [{"code": c, "label": label} for c, label in Framework.choices],
        "sectors": [
            {
                "id": sector_id,
                "name": sector.name if sector else "No sector",
                "frameworks": [framework_block(sector_id, c, lb) for c, lb in Framework.choices],
                "unlinked": rows.get((sector_id, None), []),
            }
            for sector_id, sector in sorted(
                sectors.items(), key=lambda kv: (kv[1] is None, kv[1].name if kv[1] else "")
            )
        ],
    }
