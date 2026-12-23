"""Report builder, saved reports and the donor report."""

import io

import pytest
from openpyxl import load_workbook

from apps.budget.models import BudgetAllocation
from apps.common.models import AuditLog
from apps.rbac.test_scoping import client_for, person, workflow, world  # noqa: F401

from .models import SavedReport

pytestmark = pytest.mark.django_db
SAVED = "/api/saved-reports/"
DONOR = "/api/reports/donor-report/export/"


@pytest.fixture
def planner(world):  # noqa: F811
    return person("nat@test.tl", "mpie_planner")


def sheets(response):
    assert response.status_code == 200, response.content[:300]
    book = load_workbook(io.BytesIO(response.content))
    return {ws.title: [[c.value for c in row] for row in ws.iter_rows()] for ws in book}


def test_columns_and_title_of_an_export(world, planner):  # noqa: F811
    client = client_for(planner)
    url = "/api/reports/budget-lines/export/?fmt={}&columns=spent,title&title=Roads"
    rows = client.get(url.format("json")).json()["rows"]
    assert rows and all(set(r) == {"title", "spent"} for r in rows)
    text = client.get(url.format("csv")).content.decode()
    assert text.splitlines()[0] == "\ufeffBudget line,Spent"
    assert "Roads" in sheets(client.get(url.format("xlsx")))
    assert client.get(url.format("pdf")).content.startswith(b"%PDF")
    refused = client.get("/api/reports/budget-lines/export/?columns=title,password")
    assert refused.status_code == 400 and "password" in str(refused.data["columns"])


def test_every_dataset_can_be_built(world, planner):  # noqa: F811
    client = client_for(planner)
    listed = client.get("/api/reports/").json()
    assert {"projects", "budget-lines", "donor-report"} <= {r["key"] for r in listed}
    for r in listed:
        assert [f["label"] for f in r["fields"]] == r["columns"]
        if not r["required"]:
            body = client.get(f"/api/reports/{r['key']}/export/?fmt=json").json()
            assert all(set(row) == {f["key"] for f in r["fields"]} for row in body["rows"])


def test_saved_reports_belong_to_their_owner(world, planner):  # noqa: F811
    client = client_for(planner)
    body = {
        "name": "Lines 2026", "dataset": "budget-lines",
        "columns": ["spent", "title"], "filters": {"year": 2026, "sector": ""},
    }
    saved = client.post(SAVED, body, format="json")
    assert saved.status_code == 201, saved.data
    assert saved.data["columns"] == ["title", "spent"] and saved.data["filters"] == {"year": "2026"}
    assert AuditLog.objects.filter(entity="reporting.SavedReport", action="create").exists()
    url = f"{SAVED}{saved.data['id']}/"
    other = client_for(person("adm@test.tl", "system_admin"))
    assert other.get(SAVED).data["results"] == []
    for method in ("get", "patch", "delete"):
        assert getattr(other, method)(url).status_code == 404
    assert client.patch(url, {"name": "Lines"}, format="json").data["columns"] == ["title", "spent"]
    assert client.delete(url).status_code == 204
    assert not SavedReport.objects.exists()


@pytest.mark.parametrize("change,field", [
    ({"dataset": "users"}, "dataset"), ({"columns": ["secret"]}, "columns"),
    ({"columns": "title"}, "columns"), ({"filters": {"year": "20x6"}}, "year"),
    ({"filters": {"framework": "sdg"}}, "framework"), ({"filters": [1]}, "filters"),
    ({"name": ""}, "name"),
])
def test_what_cannot_be_saved(world, planner, change, field):  # noqa: F811
    body = {"name": "R", "dataset": "budget-lines", "columns": [], "filters": {}, **change}
    response = client_for(planner).post(SAVED, body, format="json")
    assert response.status_code == 400 and field in response.data


def test_a_saved_report_gives_no_extra_access(world, ministries):  # noqa: F811
    outsider = client_for(person("moh@test.tl", "sector_planner", ministries["moh"]))
    for key in ("budget-lines", "projects"):
        body = outsider.get(f"/api/reports/{key}/export/?fmt=json").json()
        assert [row["ministry"] for row in body["rows"]] == [ministries["moh"].name]
    public = client_for(person("pub@test.tl", "public_user"))
    assert public.get(SAVED).status_code == 403
    assert public.get(DONOR).status_code == 403


# --- donor report -------------------------------------------------------------


def test_donor_report_holds_what_the_source_paid_for(world, planner):  # noqa: F811
    BudgetAllocation.objects.filter(funding_source=world.undp).update(fiscal_year=2026)
    url = f"{DONOR}?funding_source={world.undp.pk}&year=2026"
    book = sheets(client_for(planner).get(f"{url}&fmt=xlsx"))
    assert list(book) == [
        "Budget and execution", "Projects", "Results of funded programmes", "Budget lines",
    ]
    assert "UNDP" in book["Projects"][0][0]
    codes = [row[0] for row in book["Projects"][2:]]
    assert codes == [world.project_a.code]
    money = book["Budget and execution"][2]
    assert money[1:] == [100, 0, 40, 60, 40]
    one = sheets(client_for(planner).get(f"{url}&fmt=xlsx&columns=money"))
    assert list(one) == ["Budget and execution"]
    assert client_for(planner).get(url).content.startswith(b"%PDF")
    assert AuditLog.objects.filter(action="export", entity_id="donor-report").exists()


def test_a_partner_reports_only_on_its_own_source(world):  # noqa: F811
    donor = person("don@test.tl", "donor_viewer")
    donor.funding_sources.add(world.undp)
    client = client_for(donor)
    others = [s for s in type(world.undp).objects.all() if s != world.undp]
    assert others
    assert client.get(f"{DONOR}?funding_source={world.undp.pk}&year=2026").status_code == 200
    for source in others:
        assert client.get(f"{DONOR}?funding_source={source.pk}&year=2026").status_code == 404


@pytest.mark.parametrize("query,field", [
    ("year=2026", "funding_source"), ("funding_source=1", "year"),
    ("funding_source=1&year=2026&fmt=csv", "fmt"),
    ("funding_source=1&year=2026&columns=names", "columns"),
    ("funding_source=1&year=2026&ministry=1", "ministry"),
])
def test_donor_report_needs_sound_choices(world, planner, query, field):  # noqa: F811
    response = client_for(planner).get(f"{DONOR}?{query}")
    assert response.status_code == 400 and field in response.data


def test_no_query_per_row(world, planner, django_assert_max_num_queries):  # noqa: F811
    client = client_for(planner)
    for key in ("projects", "budget-lines", "project-proposals"):
        with django_assert_max_num_queries(15):
            client.get(f"/api/reports/{key}/export/?fmt=json")


def test_preview_shows_what_the_export_holds(world, planner, ministries):  # noqa: F811
    client = client_for(planner)
    [part] = client.get("/api/reports/projects/preview/?columns=code,ministry").data
    assert part["count"] == 2 and len(part["headings"]) == 2
    assert [row[0] for row in part["rows"]] == [world.project_a.code, "P-b"]
    outsider = client_for(person("moh@test.tl", "sector_planner", ministries["moh"]))
    assert outsider.get("/api/reports/projects/preview/").data[0]["count"] == 1
    parts = client.get(
        f"/api/reports/donor-report/preview/?funding_source={world.undp.pk}&year=2026"
    ).data
    assert len(parts) == 4
    assert client.get("/api/reports/donor-report/preview/").status_code == 400
    assert client.get("/api/reports/users/preview/").status_code == 404
    assert client.get("/api/reports/projects/preview/?columns=x").status_code == 400
    public = client_for(person("pub@test.tl", "public_user"))
    assert public.get("/api/reports/projects/preview/").status_code == 403
