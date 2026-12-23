"""Rules for reporting periods: the lock, and completeness/timeliness."""

from collections import defaultdict

from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.indicators.models import Frequency, Indicator, IndicatorStatus
from apps.rbac.matrix import NATIONAL, write_rule

from .models import EditGrant, IndicatorValue, ReportingPeriod, ReviewStatus


def has_active_grant(period, ministry_id) -> bool:
    return EditGrant.objects.filter(
        period=period,
        ministry_id=ministry_id,
        revoked_at__isnull=True,
        expires_on__gte=timezone.localdate(),
    ).exists()


def assert_period_open(user, action, indicator, year, quarter) -> None:
    """Refuse a ministry user's change to a locked period without a grant.

    National writers (system admin, MPIE planner) administer the lock and may
    still correct data; their changes carry a reason in the audit log.
    """
    period = ReportingPeriod.objects.filter(year=year, quarter=quarter, is_locked=True).first()
    if period is None:
        return
    rule = write_rule(user, "indicator_value", action)
    if rule is not None and rule.scope == NATIONAL:
        return
    if has_active_grant(period, indicator.ministry_id):
        return
    raise PermissionDenied(
        f"{period.label} is locked. Ask an administrator for access to change its data."
    )


def expected_frequencies(quarter) -> list[str]:
    """Which indicators report in this period. Monthly data is entered per
    quarter; semi-annual data at the end of each half (Q2, Q4)."""
    if quarter is None:
        return [Frequency.ANNUAL]
    frequencies = [Frequency.QUARTERLY, Frequency.MONTHLY]
    if quarter in (2, 4):
        frequencies.append(Frequency.SEMIANNUAL)
    return frequencies


def expected_indicators(period):
    return Indicator.objects.filter(
        status=IndicatorStatus.ACTIVE, frequency__in=expected_frequencies(period.quarter)
    )


def _pct(part, whole):
    return round(part / whole * 100, 1) if whole else None


def period_status(period, ministry_id=None) -> list[dict]:
    """One row per ministry that has indicators due in the period.

    An indicator is submitted when its total (non-disaggregated) value exists
    and was not returned by a reviewer,
    and on time when that value was entered on or before the due date.
    """
    scope = Q() if ministry_id is None else Q(ministry_id=ministry_id)
    indicators = list(
        expected_indicators(period).filter(scope).select_related("ministry").order_by("code")
    )
    entered = dict(
        IndicatorValue.objects.filter(
            indicator__in=indicators,
            period_year=period.year,
            period_quarter=period.quarter,
            dimension="",
        )
        .exclude(status=ReviewStatus.RETURNED)
        .values_list("indicator_id", "created_at")
    )
    rules = {r.ministry_id: r for r in period.rules.all()}
    today = timezone.localdate()
    grants = {g.ministry_id: g for g in period.grants.all() if g.is_active(today)}

    by_ministry = defaultdict(list)
    for indicator in indicators:
        by_ministry[indicator.ministry].append(indicator)

    rows = []
    for ministry, expected in sorted(by_ministry.items(), key=lambda kv: kv[0].name):
        rule, grant = rules.get(ministry.pk), grants.get(ministry.pk)
        due = (rule and rule.due_date) or period.due_date
        times = [entered[i.pk] for i in expected if i.pk in entered]
        on_time = sum(timezone.localtime(t).date() <= due for t in times)
        completeness = rule.completeness if rule else True
        timeliness = rule.timeliness if rule else True
        rows.append(
            {
                "ministry": ministry.pk,
                "ministry_name": ministry.name,
                "due_date": due,
                "extended": bool(rule and rule.due_date),
                "completeness_enabled": completeness,
                "timeliness_enabled": timeliness,
                "expected": len(expected),
                "submitted": len(times),
                "on_time": on_time,
                "completeness": _pct(len(times), len(expected)) if completeness else None,
                "timeliness": _pct(on_time, len(expected)) if timeliness else None,
                "missing": [
                    {"id": i.pk, "code": i.code, "name": i.name}
                    for i in expected
                    if i.pk not in entered
                ],
                "overdue": today > due and len(times) < len(expected),
                "can_edit": not period.is_locked or grant is not None,
                "grant": {"reason": grant.reason, "expires_on": grant.expires_on}
                if grant
                else None,
            }
        )
    return rows
