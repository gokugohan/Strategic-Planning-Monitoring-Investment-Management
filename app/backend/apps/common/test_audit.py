import csv
import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError, connection, transaction

from apps.accounts import mfa
from apps.common.models import AuditLog
from apps.organization.models import Ministry
from apps.planning.models import StrategicGoal
from apps.rbac.models import Role

User = get_user_model()
pytestmark = pytest.mark.django_db


def _entry(**filters):
    return AuditLog.objects.filter(**filters).order_by("-id").first()


def test_secrets_are_never_written(planner_user):
    planner_user.set_password("Another-long-1")
    planner_user.save()
    secret = mfa.start_enrolment(planner_user)
    entries = AuditLog.objects.filter(entity="accounts.User", entity_id=str(planner_user.pk))
    text = " ".join(str(e.changes) for e in entries)
    assert secret not in text and planner_user.password not in text
    assert any(e.changes.get("password") == {"from": "[hidden]", "to": "[hidden]"} for e in entries)
    assert any(e.changes.get("mfa_secret") == {"from": None, "to": "[hidden]"} for e in entries)


def test_restore_is_recorded_with_its_actor(api_client, admin_user, ministries):
    goal = StrategicGoal.objects.create(title="Goal", ministry=ministries["mpie"])
    goal.delete(deleted_by=admin_user)
    api_client.force_authenticate(admin_user)
    listed = api_client.get("/api/recycle-bin/").data["results"]
    assert [(r["entity_model"], r["deleted_by"]) for r in listed] == [
        ("planning.StrategicGoal", admin_user.email)
    ]
    body = {"entity_model": "planning.StrategicGoal", "id": goal.pk}
    assert api_client.post("/api/recycle-bin/restore/", body, format="json").status_code == 200
    assert _entry(action="restore", entity="planning.StrategicGoal", entity_id=str(goal.pk))


def test_permanent_deletion_keeps_the_content(ministries):
    goal = StrategicGoal.objects.create(title="Gone goal", ministry=ministries["mpie"])
    pk = goal.pk
    goal.hard_delete()
    entry = _entry(action="delete", entity_id=str(pk))
    assert entry.changes["title"] == {"from": "Gone goal", "to": None}
    assert entry.changes["permanent"] == {"to": "True"}


def test_recycle_bin_refuses_unknown_types(api_client, admin_user):
    api_client.force_authenticate(admin_user)
    body = {"entity_model": "accounts.User", "id": admin_user.pk}
    for action in ("restore", "hard-delete"):
        resp = api_client.post(f"/api/recycle-bin/{action}/", body, format="json")
        assert resp.status_code == 400


def test_recycle_bin_explains_a_restore_conflict(api_client, admin_user, ministries):
    """A ministry's code is taken again after its deletion."""
    old = ministries["moh"]
    old.delete()
    Ministry.objects.create(code="moh", name="New")
    api_client.force_authenticate(admin_user)
    body = {"entity_model": "organization.Ministry", "id": old.pk}
    resp = api_client.post("/api/recycle-bin/restore/", body, format="json")
    assert resp.status_code == 400 and "same code" in str(resp.data)


def test_the_database_refuses_to_change_the_log(planner_user):
    entry = AuditLog.objects.create(action="login", actor=planner_user, entity="accounts.User")
    for change in (
        lambda: AuditLog.objects.filter(pk=entry.pk).update(entity="x"),
        lambda: AuditLog.objects.filter(pk=entry.pk)._raw_delete("default"),
    ):
        with pytest.raises(DatabaseError, match="read-only"), transaction.atomic():
            change()
    with connection.cursor() as cur, pytest.raises(DatabaseError), transaction.atomic():
        cur.execute("DELETE FROM common_auditlog")


def test_users_cannot_be_deleted(api_client, admin_user, planner_user):
    api_client.force_authenticate(admin_user)
    assert api_client.delete(f"/api/portal/users/{planner_user.pk}/").status_code == 405


def test_sign_out_and_lock_are_recorded(api_client, planner_user, settings):
    settings.ACCOUNT_LOCKOUT_MAX_ATTEMPTS = 2
    login = {"email": planner_user.email, "password": "pass12345"}
    assert api_client.post("/api/auth/login/", login, format="json").status_code == 200
    api_client.post("/api/auth/logout/")
    assert _entry(action="logout").actor == planner_user
    for _ in range(2):
        api_client.post("/api/auth/login/", {**login, "password": "wrong"}, format="json")
    assert _entry(action="locked").entity_id == str(planner_user.pk)


def test_downloads_and_exports_are_recorded(api_client, planner_user, ministries):
    api_client.force_authenticate(planner_user)
    doc = api_client.post(
        "/api/documents/",
        {
            "title": "Evidence",
            "ministry": ministries["mpie"].pk,
            "file": SimpleUploadedFile("a.txt", b"hello", content_type="text/plain"),
        },
        format="multipart",
    ).data
    assert api_client.get(f"/api/documents/{doc['id']}/download/").status_code == 200
    assert _entry(action="download").entity_id == str(doc["id"])
    assert api_client.get("/api/reports/indicators-progress/export/?fmt=csv").status_code == 200
    entry = _entry(action="export")
    assert (entry.entity_id, entry.changes["format"]) == ("indicators-progress", "csv")


def test_role_removal_by_clear_is_recorded(planner_user):
    names = list(planner_user.roles.values_list("name", flat=True))
    planner_user.roles.clear()
    assert _entry(entity="accounts.User.roles").changes == {"roles": {"removed": names}}


def test_filters_and_access(api_client, admin_user, planner_user, seeded_roles):
    AuditLog.objects.create(action="login", actor=admin_user, actor_email=admin_user.email, entity="A")
    AuditLog.objects.create(action="login", actor=planner_user, actor_email=planner_user.email, entity="A")
    api_client.force_authenticate(admin_user)
    for bad in ("date_from=abc", "actor=abc", "action=nothing"):
        assert api_client.get(f"/api/audit-logs/?{bad}").status_code == 400
    assert api_client.get("/api/audit-logs/?entity=A&action=login").data["count"] >= 2
    api_client.force_authenticate(planner_user)
    rows = api_client.get("/api/audit-logs/").data["results"]
    assert {r["actor"] for r in rows} == {planner_user.pk}
    planner_user.roles.set([Role.objects.get(code="auditor")])
    planner_user.clear_role_cache()
    rows = api_client.get("/api/audit-logs/?page_size=100").data["results"]
    assert admin_user.pk in {r["actor"] for r in rows}


def test_export(api_client, admin_user):
    AuditLog.objects.create(action="login_failed", entity="=1+1", changes={"email": "ã@x"}, reason="=cmd")
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/audit-logs/export/?action=login_failed")
    assert resp.status_code == 200
    text = b"".join(resp.streaming_content).decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    assert [r["action"] for r in rows] == ["login_failed"]
    assert rows[0]["reason"] == "'=cmd" and "ã@x" in rows[0]["changes"]
    assert _entry(action="export").changes == {"filters": {"action": "login_failed"}}
