"""Official data: every figure has a source, loading overwrites nothing and
removing leaves what people entered or changed."""

import json
from unittest.mock import patch

import pytest
from django.core.management import call_command

from apps.budget.models import BudgetAllocation, BudgetCeiling, Expenditure
from apps.common.models import AuditLog
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.organization.management.commands.seed_org import MUNICIPALITIES
from apps.organization.models import Ministry
from apps.planning.models import Objective, Outcome, StrategicGoal
from apps.proposals.models import ProjectProposal

from . import services
from .models import OfficialRecord

URL = "/api/admin/official-data/"
GROUPS = {
    "sex": {"female", "male"},
    "disability": {"with_disability", "without_disability"},
    "municipality": {code for code, _ in MUNICIPALITIES},
}


@pytest.fixture
def admin(api_client, admin_user):
    call_command("seed_org")
    call_command("seed_workflows")
    api_client.force_authenticate(admin_user)
    return api_client


def post(client, action, **body):
    resp = client.post(f"{URL}{action}/", body, format="json")
    assert resp.status_code == 200, resp.data
    return resp.data


def test_every_figure_names_an_existing_source_and_place():
    data = services.dataset()
    sources = {s["id"] for s in data["sources"]}
    institutions = {i["code"] for i in data["institutions"]}
    assert all(s["url"].startswith("https://") for s in data["sources"])
    for i in data["indicators"]:
        assert i["institution"] in institutions
        assert i["target"] is None or i["target"]["source"] in sources
        for v in i["values"]:
            assert v["source"] in sources and v["locator"] and 2022 <= v["year"] <= 2026
        totals = {v["year"]: float(v["value"]) for v in i["values"]}
        for b in i.get("breakdowns", []):
            assert b["source"] in sources and b["locator"]
            assert set(b["values"]) == GROUPS[b["dimension"]]
            numbers, total = [float(v) for v in b["values"].values()], totals[b["year"]]
            if i["unit"] == "people":
                assert abs(sum(numbers) - total) <= 2  # rounded in the source
            else:
                assert min(numbers) <= total <= max(numbers)
    targets = 0
    for g in data["goals"]:
        assert g["source"] in sources and g["institution"] in institutions
        for c in g["chapters"]:
            assert c["institution"] in institutions and c["page"] >= g["page"]
            assert all(t["text"] and t["page"] >= c["page"] for t in c["targets"])
            targets += len(c["targets"])
    assert (len(data["goals"]), targets) == (4, 49)
    for b in data["budget"]:
        assert b["source"] in sources and b["page"] > 0 and b["institution"] in institutions
        assert 0 <= b["spent"] <= b["final"]
    for p in data["projects"]:
        assert p["source"] in sources and p["page"] > 0 and p["institution"] in institutions
        assert abs(p["value"] - p["paid"] - p["balance"]) <= 1000  # rounded in the source
    keys = [k for s in services.SECTIONS for k, _ in services._entries(s)]
    assert len(keys) == len(set(keys))


@pytest.mark.django_db
def test_only_administrators(api_client, planner_user):
    assert api_client.get(URL).status_code == 401
    api_client.force_authenticate(planner_user)
    assert api_client.get(URL).status_code == 403
    assert api_client.post(f"{URL}load/", {}, format="json").status_code == 403
    assert api_client.post(f"{URL}purge/", {}, format="json").status_code == 403


@pytest.mark.django_db
def test_looking_changes_nothing(admin):
    resp = admin.get(URL)
    assert resp.status_code == 200
    assert set(resp.data["status"]["budget"].values()) == {"absent"}
    assert not OfficialRecord.objects.exists() and not Indicator.objects.exists()


@pytest.mark.django_db
def test_load_and_purge_leave_the_system_as_it_was(admin):
    before = dict(Ministry.objects.values_list("code", "name"))
    data = services.dataset()

    answer = post(admin, "load")
    assert answer["result"]["added"]["projects"] == len(data["projects"])
    assert {s for part in answer["status"].values() for s in part.values()} == {"loaded"}
    assert BudgetCeiling.objects.count() == len(data["budget"])
    health = Expenditure.objects.get(allocation__ministry__code="moh", date="2023-12-31")
    assert health.amount == 66_131_000 and "page 657" in health.description
    assert Ministry.objects.get(code="moe").name == "Ministry of Education"
    project = admin.get("/api/projects/").data["results"][0]
    assert project["stage"] == ""  # the source does not say, so neither do we
    assert project["schedule"]["status"] == "not_reported"

    # A second time adds nothing.
    assert post(admin, "load")["result"]["added"] == {}

    goal = StrategicGoal.objects.get(code="SDP-3")
    assert goal.outcomes.count() == 6 and "page 69" in goal.description
    assert Indicator.objects.get(code="TL-WATER").goal == goal

    answer = post(admin, "purge")
    assert answer["result"]["kept"] == {}
    assert not OfficialRecord.objects.exists()
    for model in (StrategicGoal, Outcome, Objective, Indicator, IndicatorValue, BudgetCeiling, BudgetAllocation, ProjectProposal):
        assert not model.all_objects.exists(), model
    assert dict(Ministry.objects.values_list("code", "name")) == before
    assert AuditLog.objects.filter(action="delete").exists()


@pytest.mark.django_db
def test_existing_records_are_not_overwritten(admin):
    moh = Ministry.objects.get(code="moh")
    own = BudgetCeiling.objects.create(ministry=moh, fiscal_year=2024, amount=5)
    assert admin.get(URL).data["status"]["budget"]["ceiling:moh:2024"] == "taken"
    post(admin, "load", sections=["budget"])
    own.refresh_from_db()
    assert own.amount == 5
    assert not BudgetAllocation.objects.filter(ministry=moh, fiscal_year=2024).exists()
    post(admin, "purge")
    assert list(BudgetCeiling.objects.all()) == [own]


@pytest.mark.django_db
def test_purge_keeps_what_people_changed_or_built_upon(admin, admin_user):
    post(admin, "load")
    changed = Indicator.objects.get(code="TL-INFLATION")
    changed.name = "Inflation, corrected"
    changed.save()
    used = Indicator.objects.get(code="TL-WATER")
    own = IndicatorValue.objects.create(indicator=used, period_year=2026, value=90)
    allocation = BudgetAllocation.objects.get(ministry__code="moh", fiscal_year=2026)
    payment = Expenditure.objects.create(allocation=allocation, date="2026-07-31", amount=10)

    assert admin.get(URL).data["status"]["indicators"]["indicator:TL-INFLATION"] == "changed"
    answer = post(admin, "purge")
    assert answer["result"]["kept"] == {"indicators": 2, "allocations": 1, "funding": 1}
    assert set(Indicator.objects.all()) == {changed, used}
    assert list(IndicatorValue.objects.all()) == [own]
    assert list(Expenditure.objects.all()) == [payment]
    assert not ProjectProposal.objects.exists()


@pytest.mark.django_db
def test_sections_are_separate(admin):
    post(admin, "load", sections=["budget"])
    assert post(admin, "purge", sections=["projects"])["result"] == {"removed": {}, "kept": {}}
    post(admin, "purge")
    post(admin, "load", sections=["projects"])
    assert ProjectProposal.objects.exists() and not BudgetCeiling.objects.exists()
    resp = admin.post(f"{URL}load/", {"sections": ["users"]}, format="json")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_pages_name_the_documents_of_what_is_loaded(planner_user, admin):
    url = "/api/references/?sections="
    assert admin.get(f"{url}indicators,budget,projects").data == []
    post(admin, "load")
    admin.force_authenticate(planner_user)  # every signed-in person sees where figures come from

    titles = {r["id"] for r in admin.get(f"{url}budget").data}
    assert titles == {"cge-2023", "cge-2024", "exec-2025", "exec-2026-q2"}

    growth = Indicator.objects.get(code="TL-GDP-NONOIL")
    places = {(r["id"], r["locator"]) for r in admin.get(f"{url}indicators&id={growth.pk}").data}
    assert places == {("or-2026", "page 14, figure 2.2.2"), ("inetl-gdp-2025", "page 3, table I")}

    goal = StrategicGoal.objects.get(code="SDP-3")
    ids = [r["id"] for r in admin.get(f"{url}goals&id={goal.pk}").data]
    assert ids[0] == "sdp-2011" and {"worldbank", "un-sdg"} <= set(ids)
    assert goal.outcomes.first().title == "Roads and bridges"

    airport = ProjectProposal.objects.get(code="TL-SUAI-AIRPORT")
    [reference] = admin.get(f"{url}projects&id={airport.pk}").data
    assert reference["page"] == 47 and reference["url"].endswith(".pdf")

    airport.delete()  # what is gone needs no reference
    assert admin.get(f"{url}projects&id={airport.pk}").data == []
    assert admin.get(f"{url}users").status_code == 400
    assert admin.get(f"{url}budget&id=x").status_code == 400


@pytest.mark.django_db
def test_references_need_a_sign_in(api_client):
    assert api_client.get("/api/references/?sections=budget").status_code == 401


@pytest.mark.django_db
@pytest.mark.parametrize("first,second", [("goals", "indicators"), ("indicators", "goals")])
def test_goals_and_indicators_find_each_other_and_part_again(admin, first, second):
    post(admin, "load", sections=[first])
    post(admin, "load", sections=[second])
    own = StrategicGoal.objects.create(title="Own goal", ministry=Ministry.objects.get(code="moh"))
    water = Indicator.objects.get(code="TL-WATER")
    assert water.goal.code == "SDP-3"
    Indicator.objects.filter(code="TL-FDI").update(goal=own)  # a person's choice

    answer = post(admin, "purge", sections=["goals"])
    assert answer["result"]["kept"] == {}
    assert list(StrategicGoal.objects.all()) == [own]
    water.refresh_from_db()
    assert water.goal is None
    status = answer["status"]["indicators"]
    assert status["indicator:TL-WATER"] == "loaded" and status["indicator:TL-FDI"] == "changed"


@pytest.mark.django_db
def test_inclusion_page_compares_the_groups_and_names_the_documents(admin):
    assert admin.get("/api/references/?sections=breakdowns").data == []
    post(admin, "load")
    data = admin.get("/api/dashboard/cross-cutting/").data
    assert {d["code"]: d["with_data"] for d in data["dimensions"]} == {
        "sex": 6, "disability": 1, "municipality": 3,
    }
    rows = {i["code"]: i["breakdowns"] for i in data["indicators"]}
    school = rows["TL-SCHOOL-ATTENDANCE"]
    assert school["disability"]["behind"] == "with_disability"
    assert float(school["disability"]["gap"]) == 42.8 and float(school["disability"]["total"]) == 58.7
    towns = rows["TL-POP-PROJECTION"]["municipality"]
    assert towns["period"] == "2026" and len(towns["groups"]) == 14
    ids = {r["id"] for r in admin.get("/api/references/?sections=breakdowns").data}
    assert ids == {"worldbank", "inetl-projection", "census-2022", "census-2022-disability"}


@pytest.mark.django_db
def test_loading_again_completes_what_an_older_version_loaded(admin, admin_user):
    """Breakdowns came later than the indicators; what people did stays."""
    old = json.loads(json.dumps(services.dataset()))
    for i in old["indicators"]:
        i.pop("breakdowns", None)
    with patch.object(services, "dataset", lambda: old):
        post(admin, "load", sections=["indicators"])
    population = Indicator.objects.get(code="TL-POPULATION")
    assert population.disaggregations == [] and not population.values.exclude(dimension="").exists()
    own = IndicatorValue.objects.create(
        indicator=population, period_year=2025, dimension="sex", category="female", value=1
    )
    Indicator.objects.filter(code="TL-UNEMPLOYMENT").update(name="Changed by a person")

    answer = post(admin, "load", sections=["indicators"])
    population.refresh_from_db()
    assert population.disaggregations == ["sex"]
    assert population.values.filter(dimension="sex").count() == 6
    own.refresh_from_db()
    assert own.value == 1
    changed = Indicator.objects.get(code="TL-UNEMPLOYMENT")
    assert not changed.values.exclude(dimension="").exists()
    assert answer["status"]["indicators"]["indicator:TL-POPULATION"] == "loaded"

    # A value that a person deleted does not come back.
    population.values.get(dimension="sex", category="male", period_year=2024).delete()
    assert post(admin, "load", sections=["indicators"])["result"]["added"] == {}


@pytest.mark.django_db
def test_indicators_go_to_the_public_page_and_back(planner_user, admin, admin_user, api_client):
    public = "/api/open-data/dashboard/"
    post(admin, "load", sections=["indicators"])
    assert admin.get(public).data["indicators"] == [] == admin.get(public).data["references"]
    Indicator.objects.filter(code="TL-FDI").update(name="Changed by a person")

    answer = post(admin, "publish", public=True)
    count = len(services.dataset()["indicators"]) - 1  # not the changed one
    assert answer["public"] == count == answer["result"]["published"]
    assert answer["status"]["indicators"]["indicator:TL-WATER"] == "loaded"
    assert admin.post(f"{URL}publish/", {"public": "yes"}, format="json").status_code == 400

    api_client.force_authenticate(planner_user)
    assert api_client.post(f"{URL}publish/", {"public": True}, format="json").status_code == 403
    api_client.force_authenticate(None)
    shown = api_client.get(public).data
    assert len(shown["indicators"]) == count and "worldbank" in {r["id"] for r in shown["references"]}
    growth = api_client.get("/api/open-data/indicators/TL-GDP-NONOIL/").data
    assert {r["id"] for r in growth["references"]} == {"or-2026", "inetl-gdp-2025"}

    api_client.force_authenticate(admin_user)
    assert post(api_client, "publish", public=False)["public"] == 0
    post(api_client, "publish", public=True)
    assert post(api_client, "purge")["result"]["kept"] == {"indicators": 1}
