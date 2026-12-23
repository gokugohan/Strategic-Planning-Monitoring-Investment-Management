"""What operators rely on: health, logs, safe settings, repeatable setup."""

import json
import logging
import os
import subprocess
import sys

import pytest
from django.conf import settings as django_settings
from django.core import mail
from django.core.management import call_command

from apps.common import health
from apps.common.logs import JsonFormatter
from apps.notifications.services import notify
from apps.organization.models import Ministry
from apps.portal.models import SystemSettings


@pytest.mark.django_db
def test_health_reports_a_failing_part(api_client, monkeypatch):
    resp = api_client.get("/api/health/")
    assert resp.status_code == 200 and resp.data["status"] == "ok"

    def broken():
        raise OSError("secret-host:5432 refused")

    monkeypatch.setitem(health.ESSENTIAL, "database", broken)
    resp = api_client.get("/api/health/")
    assert resp.status_code == 503
    assert resp.data == {"status": "error", "database": False, "redis": True}


@pytest.mark.django_db
def test_admin_health_page(api_client, admin_user, planner_user):
    from apps.common.tasks import heartbeat, remove_expired_sessions

    remove_expired_sessions()
    heartbeat()
    api_client.force_authenticate(planner_user)
    assert api_client.get("/api/admin/health/").status_code == 403
    api_client.force_authenticate(admin_user)
    checks = api_client.get("/api/admin/health/").data["checks"]
    assert {"database", "redis", "storage", "worker", "migrations", "email", "backups"} == set(checks)
    assert checks["database"]["ok"] and checks["worker"]["ok"] and checks["migrations"]["ok"]


@pytest.mark.django_db
def test_requests_are_logged_without_their_contents(api_client, admin_user, caplog):
    with caplog.at_level(logging.INFO, logger="spimis.access"):
        resp = api_client.post(
            "/api/auth/login/?token=private",
            {"email": admin_user.email, "password": "my-secret-pw"},
            format="json",
        )
    assert resp["X-Request-ID"]
    record = next(r for r in caplog.records if r.name == "spimis.access")
    line = json.loads(JsonFormatter().format(record))
    assert line["message"].startswith("POST /api/auth/login/ ") and "ms" in line
    assert "my-secret-pw" not in str(line) and "private" not in str(line)


@pytest.mark.django_db
def test_maintenance_mode_leaves_only_administrators(
    api_client, admin_user, planner_user, settings
):
    def sign_in(user):
        body = {"email": user.email, "password": "pass12345"}
        return api_client.post("/api/auth/login/", body, format="json")

    portal = SystemSettings.load()
    portal.maintenance_mode = True
    portal.save()
    settings.MFA_REQUIRED_FOR_ADMINS = False
    assert sign_in(planner_user).status_code == 200
    assert api_client.get("/api/indicators/").status_code == 503
    assert api_client.get("/api/auth/me/").status_code == 200
    assert sign_in(admin_user).status_code == 200
    assert api_client.get("/api/indicators/").status_code == 200
    portal.maintenance_mode = False
    portal.save()
    assert sign_in(planner_user).status_code == 200
    assert api_client.get("/api/indicators/").status_code == 200


@pytest.mark.django_db
def test_setup_keeps_what_administrators_changed(monkeypatch, ministries):
    monkeypatch.setenv("SPIMIS_INSTITUTION", "First")
    call_command("seed_initial")
    portal = SystemSettings.load()
    assert portal.institution == "First"
    portal.institution, portal.maintenance_mode = "Changed", True
    portal.save()
    ministries["moh"].delete()
    monkeypatch.setenv("SPIMIS_INSTITUTION", "Second")
    call_command("seed_initial")
    portal = SystemSettings.objects.get()
    assert (portal.institution, portal.maintenance_mode) == ("Changed", True)
    assert not Ministry.objects.filter(code="moh").exists()


@pytest.mark.django_db
def test_each_person_gets_a_separate_email(admin_user, planner_user):
    notify([admin_user, planner_user], "Title", "Text", email=True)
    assert sorted(m.to for m in mail.outbox) == [[admin_user.email], [planner_user.email]]


SAFE = {
    "DJANGO_SECRET_KEY": "k9" * 30,
    "DJANGO_ALLOWED_HOSTS": "spimis.gov.tl",
    "POSTGRES_PASSWORD": "a-long-one",
    "POSTGRES_HOST": "db",
    "POSTGRES_SSLMODE": "prefer",
    "S3_SECRET_KEY": "another-one",
    "DJANGO_DEBUG": "false",
}


@pytest.mark.parametrize(
    "change, word",
    [
        ({}, ""),
        ({"DJANGO_SECRET_KEY": "change-me-in-production"}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_ALLOWED_HOSTS": "*"}, "DJANGO_ALLOWED_HOSTS"),
        ({"POSTGRES_PASSWORD": "spimis"}, "POSTGRES_PASSWORD"),
        ({"S3_SECRET_KEY": "spimis-secret"}, "S3_SECRET_KEY"),
        ({"POSTGRES_HOST": "10.0.0.5"}, "POSTGRES_SSLMODE"),
        ({"POSTGRES_HOST": "10.0.0.5", "POSTGRES_SSLMODE": "verify-full"}, ""),
    ],
)
def test_production_refuses_example_values(change, word):
    run = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        env={**os.environ, **SAFE, **change},
        cwd=django_settings.BASE_DIR,
        capture_output=True,
        text=True,
    )
    assert (word in run.stderr and run.returncode != 0) if word else run.returncode == 0, run.stderr


@pytest.mark.django_db
@pytest.mark.filterwarnings("error::django.core.paginator.UnorderedObjectListWarning")
@pytest.mark.parametrize(
    "path",
    ["portal/users", "strategic-goals", "indicators", "budget-ceilings", "budget-allocations",
     "project-proposals", "projects", "indicator-values", "documents", "notifications", "audit-logs"],
)
def test_lists_have_a_fixed_order(api_client, admin_user, path):
    api_client.force_authenticate(admin_user)
    assert api_client.get(f"/api/{path}/").status_code == 200
