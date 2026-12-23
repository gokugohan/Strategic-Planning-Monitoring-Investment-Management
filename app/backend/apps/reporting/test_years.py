"""The year selector and the comparison of two years."""

import datetime

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.budget.models import BudgetAllocation, Commitment
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator, IndicatorTarget
from apps.proposals.models import ProjectProposal
from apps.rbac.test_scoping import client_for, donor, person, workflow, world  # noqa: F401
from apps.workflow.engine import start_workflow
from apps.workflow.models import WorkflowTransitionLog

pytestmark = pytest.mark.django_db
NOW = timezone.localdate().year
COMPARE = "/api/compare-years/"


@pytest.fixture
def planner(world):  # noqa: F811
    return client_for(person("nat@test.tl", "mpie_planner"))


@pytest.fixture
def indicator(world):  # noqa: F811
    """Value 10 in 2025; target 20 for 2026, final target 100."""
    IndicatorTarget.objects.create(
        indicator=world.indicator_a, year=2026, value=20, source="Plan"
    )
    return world.indicator_a


def get(client, url):
    response = client.get(url)
    assert response.status_code == 200, response.content[:300]
    return response.json()


def everywhere(client, indicator, year):
    """The indicator's figures on each page and in the report."""
    query = f"year={year}" if year else ""

    def result(value, target, target_year, reached):
        return (value and float(value), float(target), target_year, reached)

    [me] = [r for r in get(client, f"/api/me-progress/?{query}") if r["id"] == indicator.pk]
    sectors = get(client, f"/api/dashboard/sectors/?{query}")["sectors"]
    rows = [
        i for s in sectors for f in s["frameworks"] for g in f["goals"] for i in g["indicators"]
        if i["id"] == indicator.pk
    ]
    [report] = [
        r for r in get(client, f"/api/reports/indicators-progress/export/?fmt=json&{query}")["rows"]
        if r["code"] == indicator.code
    ]
    found = [result(me["latest_value"], me["target_value"], me["target_year"], me["progress_pct"])]
    found += [
        result(r["latest_value"], r["target_value"], r["target_year"], r["achievement"])
        for r in rows
    ]
    found.append(
        result(report["latest"], report["target"], report["target_year"], report["progress_pct"])
    )
    if year:
        programmes = get(client, f"/api/dashboard/programmes/?{query}")["sectors"]
        found += [
            result(i["latest_value"], i["target_value"], i["target_year"], i["achievement"])
            for s in programmes for p in s["programmes"] for i in p["indicators"]
            if i["id"] == indicator.pk
        ]
    return found


@pytest.mark.parametrize("year,expected", [
    (None, (10, 20, 2026, 50)),  # no target of its own for 2025: the next one
    (2024, (None, 20, 2026, None)),  # only a value nobody approved
    (2025, (10, 20, 2026, 50)),
    (2026, (10, 20, 2026, 50)),  # the value of 2025 against the target of 2026
    (2027, (10, 100, None, 10)),  # after the last yearly target: the final one
])
def test_pages_and_report_agree_on_an_indicator(planner, indicator, year, expected):
    found = everywhere(planner, indicator, year)
    assert len(found) >= 3 and set(found) == {expected}


def test_a_value_of_an_earlier_year_is_marked(planner, indicator):
    def older(year):
        rows = get(planner, f"/api/me-progress/?year={year}")
        return next(r["older"] for r in rows if r["id"] == indicator.pk)

    assert older(2026) is True and older(2025) is False and older(2024) is False


@pytest.mark.parametrize("year", [None, 2024, 2025])
def test_goals_on_the_dashboard_equal_the_report(planner, indicator, year):
    query = f"&year={year}" if year else ""
    page = get(planner, f"/api/dashboard/goals/?framework=sdp{query}")["goals"]
    report = get(planner, f"/api/reports/strategic-goals/export/?fmt=json&framework=sdp{query}")
    assert {g["code"]: (g["with_data"], g["achievement"]) for g in page} == {
        r["code"]: (r["with_data"], r["achievement"]) for r in report["rows"]
    }
    assert sum(g["with_data"] for g in page) == (0 if year == 2024 else 2)


def test_money_of_one_fiscal_year(planner, world):  # noqa: F811
    BudgetAllocation.objects.create(
        title="Next", ministry=world.line_a.ministry, fiscal_year=2027, amount=70,
        funding_source=world.undp, proposal=world.project_a,
    )
    summary = get(planner, "/api/dashboard/summary/?year=2027")
    assert summary["budget"] | {"committed": "0"} == {
        "allocated": "70.00", "committed": "0", "spent": "0", "execution_rate": 0.0,
    }
    assert summary["counts"]["allocations"] == 1
    assert get(planner, "/api/dashboard/summary/")["counts"]["allocations"] == 3
    empty = get(planner, "/api/dashboard/summary/?year=2010")
    assert empty["budget"]["execution_rate"] is None and empty["counts"]["proposals"] == 0
    # What is there today and what is to be done do not depend on the year.
    assert empty["counts"]["indicators"] == 2 and empty["actions"] == summary["actions"]
    [project] = [
        p for p in get(planner, "/api/projects/?year=2027")["results"]
        if p["id"] == world.project_a.pk
    ]
    assert project["allocated"] == "70.00" and project["spent"] == "0.00"


def test_a_proposal_belongs_to_the_year_it_was_first_submitted(planner, workflow, ministries):  # noqa: F811
    def proposal(code, created, *submitted):
        p = ProjectProposal.objects.create(code=code, title=code, ministry=ministries["mpie"])
        instance = start_workflow(p, "project_proposal")
        states = {s.code: s for s in workflow.states.all()}
        for year in submitted:
            log = WorkflowTransitionLog.objects.create(
                instance=instance, from_state=states["draft"], to_state=states["submitted"]
            )
            WorkflowTransitionLog.objects.filter(pk=log.pk).update(created_at=at(year))
        ProjectProposal.objects.filter(pk=p.pk).update(created_at=at(created))

    def at(year):  # New Year's Eve in UTC is already the next year in Dili
        return datetime.datetime(year - 1, 12, 31, 16, tzinfo=datetime.UTC)

    proposal("DRAFT", 2021)
    proposal("ONCE", 2021, 2022)
    proposal("TWICE", 2021, 2022, 2023)

    def codes(year):
        page = get(planner, f"/api/project-proposals/?year={year}")
        assert page["count"] == len(page["results"])
        summary = get(planner, f"/api/dashboard/summary/?year={year}")
        report = get(planner, f"/api/reports/project-proposals/export/?fmt=json&year={year}")
        found = {p["code"] for p in page["results"]}
        assert {r["code"] for r in report["rows"]} == found
        assert summary["counts"]["proposals"] == len(found)
        assert sum(s["count"] for s in summary["proposals_by_state"]) == len(found)
        return found

    assert codes(2021) == {"DRAFT"}
    assert codes(2022) == {"ONCE", "TWICE"}
    assert codes(2023) == set()


DAY = datetime.date


@pytest.mark.parametrize("dates,years,missing", [
    ({}, {2020, 2023, 2024, NOW, NOW + 1}, True),
    ({"planned_start": DAY(2022, 6, 1), "planned_end": DAY(2023, 6, 1)}, {2023, 2024, NOW}, False),
    (
        {"planned_start": DAY(2020, 6, 1), "actual_start": DAY(2023, 1, 1),
         "planned_end": DAY(NOW + 5, 1, 1), "actual_end": DAY(2024, 1, 2)},
        {2023, 2024}, False,
    ),
    ({"actual_start": DAY(2024, 12, 31)}, {2024, NOW, NOW + 1}, True),
    ({"planned_end": DAY(NOW + 1, 1, 1)}, {2020, 2023, 2024, NOW, NOW + 1}, True),
])
def test_years_in_which_a_project_was_active(planner, world, dates, years, missing):  # noqa: F811
    pk = world.project_a.pk
    ProjectProposal.objects.filter(pk=pk).update(**dates)
    found = set()
    for year in (2020, 2023, 2024, NOW, NOW + 1):
        listed = {p["id"]: p for p in get(planner, f"/api/projects/?year={year}")["results"]}
        report = get(planner, f"/api/reports/projects/export/?fmt=json&year={year}")["rows"]
        assert (pk in listed) == (world.project_a.code in {r["code"] for r in report})
        if pk in listed:
            found.add(year)
            assert listed[pk]["lacks_dates"] is missing
    assert found == years


def test_the_record_itself_opens_in_any_year(planner, world):  # noqa: F811
    assert get(planner, f"/api/project-proposals/{world.project_a.pk}/?year=2010")
    assert get(planner, f"/api/projects/{world.project_a.pk}/?year=2010")


@pytest.mark.parametrize("url", [
    "/api/me-progress/", "/api/dashboard/summary/", "/api/dashboard/goals/?framework=sdp",
    "/api/dashboard/sectors/", "/api/dashboard/programmes/", "/api/projects/",
    "/api/project-proposals/",
])
@pytest.mark.parametrize("year", ["1999", "2101", "20x5", "-2025", "٢٠٢٥"])
def test_an_invalid_year_is_refused(planner, url, year):
    response = planner.get(url + ("&" if "?" in url else "?") + f"year={year}")
    assert response.status_code == 400 and "year" in response.data


def test_only_years_the_person_may_see_are_offered(world, donor, ministries):  # noqa: F811
    IndicatorValue.objects.create(
        indicator=world.indicator_b, period_year=2015, value=3, status="approved"
    )
    BudgetAllocation.objects.create(
        title="Old", ministry=world.line_b.ministry, fiscal_year=2016, amount=1,
        funding_source=world.gov,
    )
    ProjectProposal.objects.filter(pk=world.project_b.pk).update(
        planned_start=DAY(2018, 1, 1), actual_end=DAY(2019, 1, 1)
    )
    everyone = client_for(person("nat@test.tl", "mpie_planner"))
    health = client_for(person("h@test.tl", "sector_planner", ministries["moh"]))
    plan = client_for(person("p@test.tl", "sector_planner", ministries["mpie"]))
    own = {2015, 2016, 2018, 2019}
    assert set(get(everyone, "/api/years/")) == own | {2025, 2026, NOW}
    assert own < set(get(health, "/api/years/"))
    assert not own & set(get(plan, "/api/years/"))  # 2024 is only awaiting review
    assert set(get(client_for(donor), "/api/years/")) == {2025, 2026, NOW}
    assert get(client_for(person("d@test.tl", "donor_viewer")), "/api/years/") == []
    public = client_for(person("pub@test.tl", "public_user"))
    for url in ("/api/years/", COMPARE, f"{COMPARE}export/"):
        assert public.get(url).status_code == 403


# --- comparison ---------------------------------------------------------------


def compared(client, query, code="I-a"):
    body = get(client, f"{COMPARE}?{query}")
    [row] = [r for r in body["indicators"] if r["code"] == code]
    return {r["key"]: r for r in body["budget"]}, row


@pytest.mark.parametrize("direction,before,after,expected", [
    ("increase", 5, 10, ("better", "5", 100.0)),
    ("decrease", 5, 10, ("worse", "5", 100.0)),
    ("decrease", 20, 10, ("better", "-10", -50.0)),
    ("neutral", 5, 10, ("changed", "5", 100.0)),
    ("increase", 0, 10, ("better", "10", None)),  # no % from zero
    ("increase", -10, 10, ("better", "20", 200.0)),
    ("increase", 10, 10, ("same", "0", 0.0)),
    ("increase", None, 10, ("no_data", None, None)),
])
def test_the_change_of_an_indicator(planner, world, direction, before, after, expected):  # noqa: F811
    Indicator.objects.filter(pk=world.indicator_a.pk).update(direction=direction)
    if before is not None:
        IndicatorValue.objects.create(
            indicator=world.indicator_a, period_year=2020, value=before, status="approved"
        )
    _, row = compared(planner, "a=2020&b=2025")
    assert (row["result"], row["difference"], row["change_pct"]) == expected


def test_a_year_and_a_quarter_are_not_judged(planner, world):  # noqa: F811
    Indicator.objects.filter(pk=world.indicator_a.pk).update(frequency="quarterly")
    IndicatorValue.objects.create(
        indicator=world.indicator_a, period_year=2026, period_quarter=2, value=4, status="approved"
    )
    _, row = compared(planner, "a=2025&b=2026")
    assert row["result"] == "mixed" and row["difference"] == "-6"


def test_a_value_carried_over_is_not_no_change(planner, indicator):
    _, row = compared(planner, "a=2025&b=2026")
    assert row["result"] == "no_newer" and row["difference"] is None
    assert row["b"]["older"] and row["b"]["period"] == "2025"


def test_budget_without_lines_is_no_data_not_zero(planner, world):  # noqa: F811
    Commitment.objects.create(allocation=world.line_a, date=DAY(2026, 2, 1), amount=10)
    budget, _ = compared(planner, "a=2025&b=2026")
    assert budget["allocated"]["a"] is None and budget["allocated"]["difference"] is None
    assert {k: v["b"] for k, v in budget.items()} == {
        "allocated": "200.00", "committed": "10.00", "spent": "80.00", "execution_rate": 40.0,
    }
    rate = get(planner, "/api/reports/budget-execution/export/?fmt=json&year=2026")["rows"]
    assert {r["execution_rate"] for r in rate} == {40.0}


def test_comparison_equals_the_pages(planner, indicator):
    _, row = compared(planner, "a=2025&b=2027")
    for side, year in (("a", 2025), ("b", 2027)):
        [value] = set(everywhere(planner, indicator, year))
        found = row[side]
        assert (
            float(found["value"]), float(found["target"]), found["target_year"],
            found["achievement"],
        ) == value


def test_years_and_filters_of_the_comparison(planner, world, donor):  # noqa: F811
    assert get(planner, COMPARE)["years"] == [2025, 2026]
    ministry = world.indicator_a.ministry_id
    one = get(planner, f"{COMPARE}?ministry={ministry}")
    assert [r["code"] for r in one["indicators"]] == ["I-a"]
    assert one["budget"][0]["b"] == "100.00"
    for query, field in [
        ("a=2025&b=2025", "b"), ("a=x", "a"), ("b=1990", "b"), ("ministry=x", "ministry"),
        ("framework=sdp", "framework"),
    ]:
        response = planner.get(f"{COMPARE}?{query}")
        assert response.status_code == 400 and field in response.data
    # A partner compares only what it funds, also when it asks for more.
    partner = client_for(donor)
    assert [r["code"] for r in get(partner, COMPARE)["indicators"]] == ["I-a"]
    other = get(partner, f"{COMPARE}?ministry={world.indicator_b.ministry_id}")
    assert other["indicators"] == [] and other["budget"][0]["b"] is None


def test_export_of_the_comparison(world):  # noqa: F811
    user = person("nat@test.tl", "mpie_planner")
    user.language = "pt"
    user.save()
    client = client_for(user)
    url = f"{COMPARE}export/?a=2025&b=2026&fmt="
    text = client.get(url + "csv").content.decode()
    assert "Valor 2025" in text.splitlines()[0] and "Sem valor mais recente" in text
    assert client.get(url + "pdf").content.startswith(b"%PDF")
    assert client.get(url + "xlsx").status_code == 200
    assert client.get(url + "exe").status_code == 400


def test_no_queries_per_row(planner, world):  # noqa: F811
    urls = [
        "/api/me-progress/?year=2025", "/api/dashboard/sectors/?year=2025",
        "/api/dashboard/goals/?framework=sdp&year=2025", "/api/dashboard/summary/?year=2025",
        "/api/projects/?year=2026", "/api/project-proposals/?year=2026", "/api/years/", COMPARE,
    ]

    def count():
        out = []
        for url in urls:
            with CaptureQueriesContext(connection) as queries:
                get(planner, url)
            out.append(len(queries))
        return out

    BudgetAllocation.objects.create(  # so that both years have a budget to add up
        title="First", ministry=world.line_a.ministry, fiscal_year=2025, amount=1,
        funding_source=world.undp,
    )
    count()  # fills the caches
    before = count()
    for n in range(5):
        extra = Indicator.objects.create(
            code=f"X{n}", name="X", unit="%", ministry=world.indicator_a.ministry,
            goal=world.goal_a, baseline_value=0, target_value=10,
        )
        IndicatorTarget.objects.create(indicator=extra, year=2025, value=5, source="Plan")
        IndicatorValue.objects.create(
            indicator=extra, period_year=2025, value=n, status="approved"
        )
        BudgetAllocation.objects.create(
            title=f"X{n}", ministry=world.line_a.ministry, fiscal_year=2025, amount=1,
            funding_source=world.undp,
        )
    assert dict(zip(urls, count(), strict=True)) == dict(zip(urls, before, strict=True))
