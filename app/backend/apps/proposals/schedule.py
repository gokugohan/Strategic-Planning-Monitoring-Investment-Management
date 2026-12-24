"""Schedule status of an investment project (Spec §8.9 delay tracking)."""

from datetime import date

# Physical progress this many points behind elapsed time marks a project at risk.
AT_RISK_GAP = 20


def expected_progress(project, today: date) -> int | None:
    """Share of the planned period elapsed, as 0–100, or None without dates."""
    start, end = project.planned_start, project.planned_end
    if not start or not end or end <= start:
        return None
    if today <= start:
        return 0
    if today >= end:
        return 100
    return round((today - start).days / (end - start).days * 100)


def schedule_status(project, milestones, today: date) -> dict:
    """Classify a project as not_reported / not_started / on_track / at_risk / delayed / completed.

    ``milestones`` is the project's live milestones (passed in so list views can
    use a prefetch).
    """
    overdue = [m for m in milestones if m.is_overdue(today)]
    expected = expected_progress(project, today)
    result = {
        "status": "on_track",
        "overdue_milestones": len(overdue),
        "expected_progress": expected,
        "days_late": 0,
    }
    if project.actual_end:
        result["status"] = "completed"
        if project.planned_end and project.actual_end > project.planned_end:
            result["days_late"] = (project.actual_end - project.planned_end).days
        return result
    if not project.stage and not project.actual_start:
        # Without a report and without a plan nobody told us whether it began.
        result["status"] = "not_started" if project.planned_start else "not_reported"
        if project.planned_start and project.planned_start < today:
            result["status"] = "delayed"
            result["days_late"] = (today - project.planned_start).days
        return result

    late = [(today - m.due_date).days for m in overdue]
    if project.planned_end and project.planned_end < today:
        late.append((today - project.planned_end).days)
    if late:
        result["status"] = "delayed"
        result["days_late"] = max(late)
    elif expected is not None and (project.physical_progress or 0) < expected - AT_RISK_GAP:
        result["status"] = "at_risk"
    return result
