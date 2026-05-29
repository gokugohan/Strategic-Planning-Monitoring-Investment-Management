import pytest
from django.core.management import call_command

from apps.notifications.models import Notification
from apps.notifications.services import notify


@pytest.mark.django_db
def test_notify_creates_inapp_and_email(planner_user, mailoutbox):
    notes = notify(planner_user, "Hello", "Body text", level="success", email=True)
    assert len(notes) == 1
    assert Notification.objects.filter(recipient=planner_user, title="Hello").exists()
    assert len(mailoutbox) == 1
    assert planner_user.email in mailoutbox[0].to


@pytest.mark.django_db
def test_notify_accepts_multiple_recipients(planner_user, admin_user):
    notes = notify([planner_user, admin_user], "Broadcast")
    assert len(notes) == 2


@pytest.mark.django_db
def test_list_returns_only_own_notifications(api_client, planner_user, admin_user):
    notify(planner_user, "for planner")
    notify(admin_user, "for admin")
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/notifications/")
    assert resp.status_code == 200
    assert resp.data["count"] == 1
    assert resp.data["results"][0]["title"] == "for planner"


@pytest.mark.django_db
def test_unread_count(api_client, planner_user):
    notify(planner_user, "a")
    notify(planner_user, "b")
    api_client.force_authenticate(planner_user)
    resp = api_client.get("/api/notifications/unread_count/")
    assert resp.status_code == 200
    assert resp.data["unread"] == 2


@pytest.mark.django_db
def test_mark_read(api_client, planner_user):
    note = notify(planner_user, "x")[0]
    api_client.force_authenticate(planner_user)
    resp = api_client.post(f"/api/notifications/{note.id}/mark_read/")
    assert resp.status_code == 200
    assert resp.data["is_read"] is True
    note.refresh_from_db()
    assert note.is_read and note.read_at is not None


@pytest.mark.django_db
def test_mark_all_read(api_client, planner_user):
    notify(planner_user, "a")
    notify(planner_user, "b")
    api_client.force_authenticate(planner_user)
    resp = api_client.post("/api/notifications/mark_all_read/")
    assert resp.data["marked_read"] == 2
    assert Notification.objects.filter(recipient=planner_user, is_read=False).count() == 0


@pytest.mark.django_db
def test_cannot_mark_others_notification(api_client, planner_user, admin_user):
    note = notify(admin_user, "admin only")[0]
    api_client.force_authenticate(planner_user)
    resp = api_client.post(f"/api/notifications/{note.id}/mark_read/")
    assert resp.status_code == 404  # not in the planner's queryset


@pytest.mark.django_db
def test_proposal_transition_notifies_author(api_client, planner_user, admin_user, ministries):
    call_command("seed_workflows")
    api_client.force_authenticate(planner_user)
    pid = api_client.post(
        "/api/project-proposals/",
        {"code": "PROP-N", "title": "Road", "ministry": ministries["mpie"].id},
        format="json",
    ).data["id"]

    api_client.force_authenticate(admin_user)
    resp = api_client.post(
        f"/api/project-proposals/{pid}/transition/", {"transition": "submit"}, format="json"
    )
    assert resp.status_code == 200

    notes = Notification.objects.filter(recipient=planner_user, category="workflow")
    assert notes.count() == 1
    assert "Submitted" in notes.first().title
