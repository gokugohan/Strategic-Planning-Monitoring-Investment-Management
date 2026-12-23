"""Government Programmes dashboard: grouping, budget, achievement and scope."""

from io import StringIO

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.budget.models import BudgetAllocation, Expenditure, FundingSource
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.organization.models import Sector
from apps.planning.models import Objective, Outcome, Program, StrategicGoal

pytestmark = pytest.mark.django_db
URL = "/api/dashboard/programmes/"


@pytest.fixture
def orgs(ministries):
    for code, name in (("mpie", "Governance"), ("moh", "Health")):
        ministries[code].sector = Sector.objects.create(code=code, name=name)
        ministries[code].save()
    return ministries


@pytest.fixture
def source(db):
    return FundingSource.objects.create(code="gov", name="Government")


@pytest.fixture
def clinics(orgs):
    goal = StrategicGoal.objects.create(title="Healthy nation", ministry=orgs["moh"])
    outcome = Outcome.objects.create(title="Access", goal=goal, ministry=orgs["moh"])
    objective = Objective.objects.create(title="Posts", outcome=outcome, ministry=orgs["moh"])
    return Program.objects.create(title="Clinics", ministry=orgs["moh"], objective=objective)


@pytest.fixture
def line(source):
    def make(ministry, year, amount, *spent, program=None):
        allocation = BudgetAllocation.objects.create(
            title=f"{ministry.code} {year}",
            ministry=ministry,
            fiscal_year=year,
            amount=amount,
            funding_source=source,
            program=program,
        )
        for s in spent:
            Expenditure.objects.create(allocation=allocation, date=f"{year}-06-01", amount=s)
        return allocation

    return make


def indicator(ministry, code, **kw):
    fields = {"baseline_value": 0, "target_value": 100, **kw}
    return Indicator.objects.create(code=code, name=code, unit="%", ministry=ministry, **fields)


def value(ind, year, amount, quarter=None, **kw):
    IndicatorValue.objects.create(
        indicator=ind, period_year=year, period_quarter=quarter, value=amount, **kw
    )


def fetch(client, user, **params):
    client.force_authenticate(user)
    resp = client.get(URL, params)
    assert resp.status_code == 200, resp.data
    return resp.data, {s["name"]: s for s in resp.data["sectors"]}


def test_needs_internal_access(api_client, seeded_roles):
    from apps.accounts.models import User
    from apps.rbac.models import Role

    assert api_client.get(URL).status_code == 401
    user = User.objects.create_user(email="public@test.tl", password="pass12345")
    user.roles.add(Role.objects.get(code="public_user"))
    api_client.force_authenticate(user)
    assert api_client.get(URL).status_code == 403


@pytest.mark.parametrize("year", ["abc", "1999", "20260", "-1"])
def test_invalid_year_is_refused(api_client, admin_user, year):
    api_client.force_authenticate(admin_user)
    assert api_client.get(URL, {"year": year}).status_code == 400


def test_budget_execution_and_five_year_trend(api_client, admin_user, orgs, clinics, line):
    line(orgs["moh"], 2026, "1000", "200", "300", program=clinics)
    line(orgs["moh"], 2026, "500")
    line(orgs["moh"], 2024, "400", "400", program=clinics)
    line(orgs["moh"], 2021, "999")  # outside the five years
    data, sectors = fetch(api_client, admin_user, year=2026)
    health = sectors["Health"]
    assert (health["budget"], health["spent"], health["execution_rate"]) == ("1500.00", "500.00", 33.3)
    assert [t["year"] for t in health["trend"]] == [2022, 2023, 2024, 2025, 2026]
    assert [float(t["budget"]) for t in health["trend"]] == [0, 0, 400, 0, 1500]
    assert health["trend"][0]["execution_rate"] is None
    programme = health["programmes"][0]
    assert (programme["budget"], programme["execution_rate"]) == ("1000.00", 50.0)
    assert programme["path"] == ["Healthy nation", "Access", "Posts"]
    assert health["unlinked"]["budget"] == "500.00"
    assert data["totals"]["budget"] == "1500.00"
    assert data["years"][-1] == 2021


def test_deleted_spending_is_not_counted(api_client, admin_user, orgs, line):
    allocation = line(orgs["moh"], 2026, "1000", "200", "300")
    allocation.expenditures.first().delete()
    remaining = str(allocation.expenditures.get().amount)
    _, sectors = fetch(api_client, admin_user, year=2026)
    assert sectors["Health"]["spent"] == remaining
    # The budget summary by ministry agrees.
    assert api_client.get("/api/budget-allocations/summary/").data[0]["spent"] == remaining


def test_budget_follows_the_programme_sector(api_client, admin_user, orgs, clinics, line):
    """A line held by MPIE for a health programme counts as health spending, once."""
    line(orgs["mpie"], 2026, "800", program=clinics)
    data, sectors = fetch(api_client, admin_user, year=2026)
    assert sectors["Health"]["budget"] == "800.00"
    assert "Governance" not in sectors
    assert data["totals"]["budget"] == "800.00"


def test_achievement_uses_values_up_to_the_chosen_year(api_client, admin_user, orgs, clinics):
    up = indicator(orgs["moh"], "UP", program=clinics)
    value(up, 2024, 20)
    value(up, 2025, 60)
    value(up, 2025, 99, dimension="sex", category="female")
    value(up, 2025, 95, quarter=4)  # quarterly row on an annual indicator
    value(up, 2026, 80)
    down = indicator(orgs["moh"], "DOWN", direction="decrease", baseline_value=50, target_value=10)
    value(down, 2025, 40)
    indicator(orgs["moh"], "EMPTY", program=clinics)
    indicator(orgs["moh"], "OLD", program=clinics, status="retired")

    _, sectors = fetch(api_client, admin_user, year=2025)
    programme = sectors["Health"]["programmes"][0]
    rows = {r["code"]: r for r in programme["indicators"]}
    assert set(rows) == {"UP", "EMPTY"}
    assert (rows["UP"]["latest_period"], rows["UP"]["achievement"]) == ("2025", 60.0)
    assert rows["EMPTY"]["achievement"] is None
    assert (programme["indicator_count"], programme["with_data"]) == (2, 1)
    assert programme["achievement"] == 60.0
    assert sectors["Health"]["unlinked"]["indicators"][0]["achievement"] == 25.0
    assert sectors["Health"]["achievement"] == 42.5


def test_ministry_user_sees_only_own_records(
    api_client, planner_user, orgs, clinics, line
):
    Program.objects.create(title="Own", ministry=orgs["mpie"])
    line(orgs["moh"], 2026, "700", program=clinics)
    line(orgs["mpie"], 2026, "300", program=clinics)  # own money, programme not readable
    indicator(orgs["moh"], "MOH-1", program=clinics)
    data, sectors = fetch(api_client, planner_user, year=2026)
    assert data["national"] is False
    assert list(sectors) == ["Governance"]
    assert [p["title"] for p in sectors["Governance"]["programmes"]] == ["Own"]
    assert sectors["Governance"]["unlinked"]["budget"] == "300.00"
    assert data["totals"]["budget"] == "300.00"
    assert "Clinics" not in str(data)


def test_deleted_programme_releases_its_records(api_client, admin_user, orgs, clinics, line):
    line(orgs["moh"], 2026, "700", program=clinics)
    indicator(orgs["moh"], "I-1", program=clinics)
    clinics.delete()
    _, sectors = fetch(api_client, admin_user, year=2026)
    assert sectors["Health"]["programmes"] == []
    assert sectors["Health"]["unlinked"]["budget"] == "700.00"
    assert sectors["Health"]["unlinked"]["indicator_count"] == 1


def test_deleting_a_programme_or_goal_keeps_data_that_refers_to_it(orgs, clinics, line):
    goal = clinics.objective.outcome.goal
    ind = indicator(orgs["moh"], "KEEP", program=clinics, goal=goal)
    value(ind, 2026, 10)
    allocation = line(orgs["moh"], 2026, "700", "50", program=clinics)
    goal.delete()
    clinics.delete()
    assert Indicator.objects.filter(code="KEEP").exists()
    assert IndicatorValue.objects.filter(indicator=ind).count() == 1
    assert BudgetAllocation.objects.get(pk=allocation.pk).expenditures.count() == 1
    # True children still go with their parent.
    assert not Outcome.objects.exists() and not Objective.objects.exists()


def test_default_year_skips_future_budgets(api_client, admin_user, orgs, line):
    this_year = timezone.localdate().year
    assert fetch(api_client, admin_user)[0]["year"] == this_year
    line(orgs["moh"], this_year - 1, "1")
    line(orgs["moh"], this_year + 1, "1")
    assert fetch(api_client, admin_user)[0]["year"] == this_year - 1


def test_no_query_per_row(api_client, admin_user, orgs, clinics, line):
    def queries():
        with CaptureQueriesContext(connection) as ctx:
            fetch(api_client, admin_user, year=2026)
        return len(ctx)

    def add(n):
        programme = Program.objects.create(
            title=f"P{n}", ministry=orgs["mpie"], objective=clinics.objective
        )
        line(orgs["mpie"], 2026, "100", "10", program=programme)
        value(indicator(orgs["mpie"], f"I-{n}", program=programme), 2026, 5)

    add(0)
    queries()  # warm per-process caches
    small = queries()
    for n in range(1, 6):
        add(n)
    assert queries() == small


def test_report_and_dashboard_agree_on_achievement(api_client, admin_user, orgs):
    ind = indicator(orgs["moh"], "SAME")
    value(ind, 2025, 40)
    value(ind, 2025, 90, quarter=4)  # ignored: the indicator is annual
    _, sectors = fetch(api_client, admin_user, year=2025)
    report = api_client.get("/api/reports/indicators-progress/export/?fmt=json").json()
    rows = report if isinstance(report, list) else report["rows"]
    assert float(rows[0]["progress_pct"]) == 40.0
    assert sectors["Health"]["unlinked"]["indicators"][0]["achievement"] == 40.0


def test_demo_seed_fills_the_dashboard_once(api_client, admin_user, settings):
    settings.DEBUG = True  # demo tools are refused in production
    for command in ("seed_org", "seed_demo", "seed_workflows"):
        call_command(command, stdout=StringIO())
    call_command("seed_full_demo", force=True, stdout=StringIO())
    lines = BudgetAllocation.objects.count()
    chosen = Program.objects.get(title="PPP Framework Development Programme")
    Indicator.objects.filter(code="IND-FDI").update(program=chosen)
    call_command("seed_full_demo", force=True, stdout=StringIO())

    assert BudgetAllocation.objects.count() == lines  # nothing doubled
    assert Indicator.objects.get(code="IND-FDI").program == chosen  # link kept
    _, sectors = fetch(api_client, admin_user, year=2026)
    assert all(float(t["budget"]) > 0 for t in sectors["Infrastructure"]["trend"])
    assert sectors["Health"]["programmes"][0]["indicator_count"] == 3
