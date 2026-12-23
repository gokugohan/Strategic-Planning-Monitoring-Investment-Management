import pytest
from django.core.management import call_command


@pytest.fixture
def proposal_workflow(db):
    call_command("seed_workflows")


def _create(api_client, ministry_id, code="PROP-T"):
    return api_client.post(
        "/api/project-proposals/",
        {"code": code, "title": "Road project", "ministry": ministry_id},
        format="json",
    )


@pytest.mark.django_db
def test_create_proposal_starts_workflow_in_draft(
    api_client, planner_user, ministries, proposal_workflow
):
    api_client.force_authenticate(planner_user)
    resp = _create(api_client, ministries["mpie"].id)
    assert resp.status_code == 201, resp.data
    assert resp.data["current_state_code"] == "draft"
    assert any(t["code"] == "submit" for t in resp.data["available_transitions"])


@pytest.mark.django_db
def test_submit_advances_state(api_client, planner_user, ministries, proposal_workflow):
    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-T2").data["id"]
    resp = api_client.post(
        f"/api/project-proposals/{pid}/transition/",
        {"transition": "submit", "comment": "ready for review"},
        format="json",
    )
    assert resp.status_code == 200, resp.data
    assert resp.data["current_state_code"] == "submitted"


@pytest.mark.django_db
def test_transition_not_valid_from_state_is_rejected(
    api_client, planner_user, ministries, proposal_workflow
):
    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-T3").data["id"]
    resp = api_client.post(
        f"/api/project-proposals/{pid}/transition/",
        {"transition": "financial_pass"},
        format="json",
    )
    assert resp.status_code == 400
    assert resp.data["code"] == "invalid_step"


@pytest.mark.django_db
def test_history_records_transitions(api_client, planner_user, ministries, proposal_workflow):
    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-T4").data["id"]
    api_client.post(
        f"/api/project-proposals/{pid}/transition/", {"transition": "submit"}, format="json"
    )
    resp = api_client.get(f"/api/project-proposals/{pid}/history/")
    assert resp.status_code == 200
    assert len(resp.data) == 1
    assert resp.data[0]["to_state_name"] == "Submitted"
    assert (resp.data[0]["from_state_code"], resp.data[0]["to_state_code"]) == ("draft", "submitted")


@pytest.mark.django_db
def test_set_location(api_client, planner_user, ministries, proposal_workflow):
    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-GEO").data["id"]
    resp = api_client.post(
        f"/api/project-proposals/{pid}/set_location/",
        {"latitude": -8.5586, "longitude": 125.5736},  # Dili
        format="json",
    )
    assert resp.status_code == 200, resp.data
    body = resp.json()  # coordinates must be JSON numbers, not strings
    assert body["latitude"] == pytest.approx(-8.5586)
    assert body["longitude"] == pytest.approx(125.5736)


@pytest.mark.django_db
def test_set_location_rejects_out_of_range(api_client, planner_user, ministries, proposal_workflow):
    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-GEO2").data["id"]
    resp = api_client.post(
        f"/api/project-proposals/{pid}/set_location/",
        {"latitude": 200, "longitude": 0},
        format="json",
    )
    assert resp.status_code == 400


@pytest.mark.django_db
def test_geojson_feature_collection_scoped(api_client, planner_user, ministries, proposal_workflow):
    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-GEO3").data["id"]
    api_client.post(
        f"/api/project-proposals/{pid}/set_location/",
        {"latitude": -8.5, "longitude": 125.5},
        format="json",
    )
    resp = api_client.get("/api/project-proposals/geojson/")
    assert resp.status_code == 200
    assert resp.data["type"] == "FeatureCollection"
    assert len(resp.data["features"]) == 1
    feature = resp.data["features"][0]
    assert feature["geometry"]["type"] == "Point"
    assert feature["geometry"]["coordinates"] == [125.5, -8.5]
    assert feature["properties"]["code"] == "PROP-GEO3"


@pytest.mark.django_db
def test_remind_stalled_proposals(api_client, planner_user, ministries, proposal_workflow):
    from datetime import timedelta

    from django.utils import timezone

    from apps.notifications.models import Notification
    from apps.proposals.models import ProjectProposal
    from apps.proposals.tasks import remind_stalled_proposals
    from apps.workflow.models import WorkflowInstance

    api_client.force_authenticate(planner_user)
    pid = _create(api_client, ministries["mpie"].id, code="PROP-STALL").data["id"]
    api_client.post(
        f"/api/project-proposals/{pid}/transition/", {"transition": "submit"}, format="json"
    )
    instance = ProjectProposal.objects.get(id=pid).instance
    # Backdate (update() bypasses auto_now) so it looks stalled.
    WorkflowInstance.objects.filter(pk=instance.pk).update(
        updated_at=timezone.now() - timedelta(days=30)
    )

    created = remind_stalled_proposals(days=7)
    assert created == 1
    assert Notification.objects.filter(recipient=planner_user, category="deadline").exists()
