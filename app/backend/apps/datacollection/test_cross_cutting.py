"""Fixed categories, the cross-cutting dashboard and the sectoral dashboard."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.datacollection.cross_cutting import is_rate
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.organization.models import Municipality, Sector
from apps.planning.models import StrategicGoal

pytestmark = pytest.mark.django_db
CROSS = "/api/dashboard/cross-cutting/"
SECTORS = "/api/dashboard/sectors/"
ALL = ["sex", "disability", "municipality", "age"]


@pytest.fixture
def orgs(ministries):
    for code, name in (("mpie", "Governance"), ("moh", "Health")):
        ministries[code].sector = Sector.objects.create(code=code, name=name)
        ministries[code].save()
    Municipality.objects.create(code="dili", name="Dili")
    Municipality.objects.create(code="liquica", name="Liquiçá")
    return ministries


def indicator(ministry, code, **kw):
    fields = {
        "unit": "%",
        "baseline_value": 0,
        "target_value": 100,
        "disaggregations": ALL,
        "name": code,
        **kw,
    }
    return Indicator.objects.create(code=code, ministry=ministry, **fields)


def record(ind, year, amount, dimension="", category="", quarter=None):
    return IndicatorValue.objects.create(
        indicator=ind,
        period_year=year,
        period_quarter=quarter,
        value=amount,
        dimension=dimension,
        category=category,
    )


def get(client, user, url=CROSS):
    client.force_authenticate(user)
    resp = client.get(url)
    assert resp.status_code == 200, resp.data
    return resp.data


def breakdown(client, user, dimension="sex"):
    return get(client, user)["indicators"][0]["breakdowns"][dimension]


# ---- fixed categories ------------------------------------------------------
@pytest.mark.parametrize(
    ("dimension", "typed", "stored"),
    [
        ("sex", " Female ", "female"),
        ("disability", "With Disability", "with_disability"),
        ("disability", "without-disability", "without_disability"),
        ("municipality", "LIQUICA", "liquica"),
        ("municipality", "Liquiçá", "liquica"),
        ("age", "Under 5", "Under 5"),  # free text stays as typed
    ],
)
def test_categories_are_stored_one_way(api_client, data_user, orgs, dimension, typed, stored):
    ind = indicator(orgs["mpie"], "I")
    api_client.force_authenticate(data_user)
    body = {"indicator": ind.pk, "period_year": 2025, "value": 5, "dimension": dimension}
    resp = api_client.post("/api/indicator-values/", {**body, "category": typed}, format="json")
    assert resp.status_code == 201, resp.data
    assert resp.data["category"] == stored
    again = api_client.post("/api/indicator-values/", {**body, "category": stored}, format="json")
    assert again.status_code == 400  # same group, so a duplicate


@pytest.mark.parametrize("dimension", ["sex", "disability", "municipality"])
def test_unknown_category_is_refused_on_entry_and_sync(api_client, data_user, orgs, dimension):
    ind = indicator(orgs["mpie"], "I")
    api_client.force_authenticate(data_user)
    body = {
        "indicator": ind.pk, "period_year": 2025, "value": 5,
        "dimension": dimension, "category": "wmoen",
    }
    resp = api_client.post("/api/indicator-values/", body, format="json")
    assert resp.status_code == 400 and "not in the list" in str(resp.data["category"])
    sync = api_client.post("/api/data-collection/sync/", {"records": [body]}, format="json")
    assert sync.data["results"][0]["status"] == "error"
    assert not IndicatorValue.objects.exists()


def test_older_value_with_unlisted_category_can_be_corrected(api_client, data_user, orgs):
    old = record(indicator(orgs["mpie"], "I"), 2025, 5, "sex", "wmoen")
    api_client.force_authenticate(data_user)
    resp = api_client.patch(
        f"/api/indicator-values/{old.pk}/", {"value": 6, "reason": "typo"}, format="json"
    )
    assert resp.status_code == 200, resp.data


def test_dimension_list_gives_the_categories(api_client, data_user, orgs):
    data = {d["code"]: d for d in get(api_client, data_user, "/api/disaggregation-dimensions/")}
    assert [c["code"] for c in data["sex"]["categories"]] == ["female", "male"]
    assert [c["code"] for c in data["municipality"]["categories"]] == ["dili", "liquica"]
    assert data["age"]["categories"] is None


# ---- cross-cutting dashboard -----------------------------------------------
@pytest.mark.parametrize(
    ("direction", "behind"), [("increase", "female"), ("decrease", "male"), ("neutral", None)]
)
def test_parity_gap_follows_the_direction(api_client, admin_user, orgs, direction, behind):
    ind = indicator(orgs["moh"], "I", direction=direction)
    record(ind, 2024, 65, "sex", "Female")  # older spelling still counts
    record(ind, 2024, 81, "sex", "male")
    record(ind, 2024, 73)
    sex = breakdown(api_client, admin_user)
    assert (float(sex["gap"]), sex["behind"], sex["period"]) == (16, behind, "2024")
    female = sex["groups"][0]
    assert (female["code"], float(female["gap_to_total"])) == ("female", -8)


def test_equal_groups_have_no_group_behind(api_client, admin_user, orgs):
    ind = indicator(orgs["moh"], "I")
    record(ind, 2024, 50, "sex", "female")
    record(ind, 2024, 50, "sex", "male")
    sex = breakdown(api_client, admin_user)
    assert float(sex["gap"]) == 0 and sex["behind"] is None


def test_latest_period_with_both_groups_is_compared(api_client, admin_user, orgs):
    ind = indicator(orgs["moh"], "I")
    for category, amount in (("female", 40), ("male", 60)):
        record(ind, 2023, amount, "sex", category)
    record(ind, 2025, 90, "sex", "female")
    assert breakdown(api_client, admin_user)["period"] == "2023"


def test_total_falls_back_to_last_quarter_and_ignores_later_years(api_client, admin_user, orgs):
    ind = indicator(orgs["moh"], "I", frequency="quarterly")
    record(ind, 2025, 70, "sex", "female")
    record(ind, 2025, 60, quarter=1)
    record(ind, 2025, 68, quarter=4)
    record(ind, 2026, 99, quarter=1)
    sex = breakdown(api_client, admin_user)
    assert (float(sex["total"]), sex["total_period"]) == (68, "2025 Q4")
    assert sex["gap"] is None  # only one group


def test_counts_are_not_judged_against_the_country(api_client, admin_user, orgs):
    ind = indicator(orgs["moh"], "I", unit="count")
    record(ind, 2025, 1000)
    record(ind, 2025, 100, "municipality", "dili")
    record(ind, 2025, 40, "municipality", "liquica")
    places = breakdown(api_client, admin_user, "municipality")
    assert float(places["gap"]) == 60 and places["behind"] is None
    assert places["groups"][0]["behind_total"] is None
    assert places["groups"][0]["achievement"] is None


@pytest.mark.parametrize(
    ("unit", "expected"),
    [("%", True), ("per 100,000", True), ("ratio", True), ("deaths/1000", True),
     ("USD million", False), ("count", False), ("persons", False), ("number of rations", False)],
)
def test_is_rate(unit, expected):
    assert is_rate(Indicator(unit=unit)) is expected


def test_coverage_and_scope(api_client, admin_user, planner_user, orgs):
    record(indicator(orgs["moh"], "A"), 2025, 5, "sex", "female")
    indicator(orgs["mpie"], "B", disaggregations=["sex"])
    indicator(orgs["mpie"], "C", disaggregations=["age"])  # no cross-cutting dimension
    data = get(api_client, admin_user)
    assert [r["code"] for r in data["indicators"]] == ["A", "B"]
    sex = data["dimensions"][0]
    assert (sex["planned"], sex["with_data"]) == (2, 1)
    assert [r["code"] for r in get(api_client, planner_user)["indicators"]] == ["B"]


# ---- sectoral dashboard ----------------------------------------------------
def test_goals_and_indicators_by_sector_and_framework(api_client, admin_user, orgs):
    health = StrategicGoal.objects.create(title="H", ministry=orgs["moh"], framework="sdp")
    StrategicGoal.objects.create(title="M", ministry=orgs["moh"], framework="mtp")
    record(indicator(orgs["moh"], "A", goal=health), 2025, 40)
    record(indicator(orgs["mpie"], "B", goal=health), 2025, 80)  # reported by another sector
    indicator(orgs["moh"], "LOOSE")
    data = {s["name"]: s for s in get(api_client, admin_user, SECTORS)["sectors"]}

    def sdp(name):
        return next(f for f in data[name]["frameworks"] if f["code"] == "sdp")

    assert (sdp("Health")["achievement"], sdp("Governance")["achievement"]) == (40.0, 80.0)
    assert sdp("Health")["goals"][0]["led_here"] is True
    assert sdp("Governance")["goals"][0]["led_here"] is False
    assert [r["code"] for r in sdp("Governance")["goals"][0]["indicators"]] == ["B"]
    assert [r["code"] for r in data["Health"]["unlinked"]] == ["LOOSE"]
    assert [len(f["goals"]) for f in data["Health"]["frameworks"]] == [1, 1, 0, 0]


def test_sector_dashboard_hides_other_ministries(api_client, planner_user, orgs):
    secret = StrategicGoal.objects.create(title="Secret", ministry=orgs["moh"])
    indicator(orgs["mpie"], "OWN", goal=secret)
    data = get(api_client, planner_user, SECTORS)
    assert [s["name"] for s in data["sectors"]] == ["Governance"]
    assert [r["code"] for r in data["sectors"][0]["unlinked"]] == ["OWN"]
    assert "Secret" not in str(data)


@pytest.mark.parametrize("url", [CROSS, SECTORS])
def test_access_and_query_count(api_client, admin_user, orgs, url):
    assert api_client.get(url).status_code == 401

    def add(n):
        goal = StrategicGoal.objects.create(title=f"G{n}", ministry=orgs["moh"])
        record(indicator(orgs["moh"], f"I{n}", goal=goal), 2025, 5, "sex", "female")

    def queries():
        with CaptureQueriesContext(connection) as ctx:
            get(api_client, admin_user, url)
        return len(ctx)

    add(0)
    queries()
    small = queries()
    for n in range(1, 6):
        add(n)
    assert queries() == small
