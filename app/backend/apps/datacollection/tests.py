import pytest

from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Direction, Indicator


@pytest.fixture
def indicator(db, ministries):
    return Indicator.objects.create(
        code="IND-X",
        name="Coverage",
        unit="%",
        ministry=ministries["mpie"],
        direction=Direction.INCREASE,
        baseline_value="60.0000",
        baseline_year=2024,
        target_value="90.0000",
        target_year=2030,
        disaggregations=["sex"],
    )


@pytest.mark.django_db
def test_record_value_sets_recorded_by(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/indicator-values/",
        {"indicator": indicator.id, "period_year": 2025, "value": "72.0000"},
        format="json",
    )
    assert resp.status_code == 201, resp.data
    val = IndicatorValue.objects.get(id=resp.data["id"])
    assert val.recorded_by == data_user
    assert val.is_total is True


@pytest.mark.django_db
def test_invalid_dimension_rejected(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/indicator-values/",
        {
            "indicator": indicator.id,
            "period_year": 2025,
            "dimension": "age",
            "category": "0-14",
            "value": "1",
        },
        format="json",
    )
    assert resp.status_code == 400
    assert "dimension" in resp.data


@pytest.mark.django_db
def test_dimension_requires_category(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/indicator-values/",
        {"indicator": indicator.id, "period_year": 2025, "dimension": "sex", "value": "1"},
        format="json",
    )
    assert resp.status_code == 400
    assert "category" in resp.data


@pytest.mark.django_db
def test_duplicate_period_rejected(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    payload = {"indicator": indicator.id, "period_year": 2025, "value": "70"}
    assert api_client.post("/api/indicator-values/", payload, format="json").status_code == 201
    assert api_client.post("/api/indicator-values/", payload, format="json").status_code == 400


@pytest.mark.django_db
def test_me_progress_computes_percentage(api_client, planner_user, indicator):
    IndicatorValue.objects.create(indicator=indicator, period_year=2025, value="72.0000")
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/me-progress/")
    assert resp.status_code == 200
    row = next(r for r in resp.data if r["code"] == "IND-X")
    # (72 - 60) / (90 - 60) * 100 = 40%
    assert row["latest_value"] == "72.0000"
    assert row["progress_pct"] == 40.0


@pytest.mark.django_db
def test_me_progress_scoped(api_client, planner_user, ministries):
    Indicator.objects.create(code="MOH-IND", name="X", unit="%", ministry=ministries["moh"])
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/me-progress/")
    codes = {r["code"] for r in resp.data}
    assert "MOH-IND" not in codes


# ---- Offline data collection: sync / import / template ----

UID = "11111111-1111-1111-1111-111111111111"


@pytest.mark.django_db
def test_sync_creates_record(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/data-collection/sync/",
        {
            "records": [
                {"client_uuid": UID, "indicator": indicator.id, "period_year": 2025, "value": "70"}
            ]
        },
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert resp.data["counts"] == {"created": 1, "duplicate": 0, "error": 0}
    val = IndicatorValue.objects.get(client_uuid=UID)
    assert val.source == "sync" and val.recorded_by == data_user


@pytest.mark.django_db
def test_sync_is_idempotent(api_client, data_user, indicator):
    api_client.force_authenticate(data_user)
    payload = {
        "records": [
            {"client_uuid": UID, "indicator": indicator.id, "period_year": 2025, "value": "70"}
        ]
    }
    api_client.post("/api/data-collection/sync/", payload, format="json")
    resp = api_client.post("/api/data-collection/sync/", payload, format="json")
    assert resp.data["counts"]["duplicate"] == 1
    assert IndicatorValue.objects.filter(client_uuid=UID).count() == 1


@pytest.mark.django_db
def test_sync_rejects_out_of_scope_indicator(api_client, data_user, ministries):
    moh_ind = Indicator.objects.create(code="MOH-Z", name="Z", unit="%", ministry=ministries["moh"])
    api_client.force_authenticate(data_user)
    resp = api_client.post(
        "/api/data-collection/sync/",
        {"records": [{"indicator": moh_ind.id, "period_year": 2025, "value": "1"}]},
        format="json",
    )
    assert resp.data["counts"]["error"] == 1
    assert "indicator" in resp.data["results"][0]["errors"]


@pytest.mark.django_db
def test_import_xlsx(api_client, data_user, indicator):
    import io

    from django.core.files.uploadedfile import SimpleUploadedFile
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.append(["indicator_code", "period_year", "period_quarter", "dimension", "category", "value"])
    ws.append([indicator.code, 2025, "", "", "", 75.0])
    buf = io.BytesIO()
    wb.save(buf)
    upload = SimpleUploadedFile(
        "data.xlsx",
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    api_client.force_authenticate(data_user)
    resp = api_client.post("/api/data-collection/import/", {"file": upload}, format="multipart")
    assert resp.status_code == 200, resp.data
    assert resp.data["counts"]["created"] == 1
    assert IndicatorValue.objects.filter(indicator=indicator, source="import").count() == 1


@pytest.mark.django_db
def test_template_download(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/data-collection/template/")
    assert resp.status_code == 200
    assert "spreadsheetml" in resp["Content-Type"]
    assert resp.content[:2] == b"PK"


@pytest.mark.django_db
def test_sync_refuses_malformed_and_oversized_batches(api_client, data_user, settings):
    api_client.force_authenticate(data_user)
    url = "/api/data-collection/sync/"
    for bad in ([1], {"records": "x"}, {"records": ["x"]}):
        assert api_client.post(url, bad, format="json").status_code == 400
    settings.SYNC_MAX_RECORDS = 1
    assert api_client.post(url, {"records": [{}, {}]}, format="json").status_code == 400
    resp = api_client.post(url, {"records": [{"client_uuid": "nope"}]}, format="json")
    assert resp.status_code == 200 and resp.data["counts"]["error"] == 1


@pytest.mark.django_db
def test_import_limits(api_client, data_user, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.IMPORT_MAX_ROWS = 1
    api_client.force_authenticate(data_user)
    for name, content in (
        ("v.csv", b"indicator_code,value\nA,1\nB,2\n"),
        ("v.xlsx", b"MZ not a workbook"),
        ("v.html", b"<table>"),
    ):
        file = SimpleUploadedFile(name, content)
        resp = api_client.post("/api/data-collection/import/", {"file": file}, format="multipart")
        assert resp.status_code == 400, name
