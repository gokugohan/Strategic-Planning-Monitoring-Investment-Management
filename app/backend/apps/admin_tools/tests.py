"""Demo-data tools must never run in production unless explicitly enabled.

They create accounts with a well-known password, and the purge deletes ALL
planning data (goals, proposals, indicators, budget), not only demo rows.
"""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.planning.models import StrategicGoal

User = get_user_model()


@pytest.fixture
def production(settings, monkeypatch):
    settings.DEBUG = False
    monkeypatch.delenv("SPIMIS_ENABLE_DEMO_DATA", raising=False)


@pytest.mark.django_db
def test_seed_endpoint_refused_in_production(api_client, admin_user, production):
    api_client.force_authenticate(admin_user)
    resp = api_client.post("/api/admin/seed-demo/seed/", {}, format="json")
    assert resp.status_code == 403
    assert not User.objects.filter(email="admin@spimis.tl").exists()


@pytest.mark.django_db
def test_purge_endpoint_refused_in_production(api_client, admin_user, ministries, production):
    StrategicGoal.objects.create(code="REAL-1", title="Real national goal", ministry=ministries["mpie"])
    api_client.force_authenticate(admin_user)
    resp = api_client.post("/api/admin/seed-demo/purge/", {}, format="json")
    assert resp.status_code == 403
    assert StrategicGoal.objects.filter(code="REAL-1").exists()


@pytest.mark.django_db
def test_seed_status_reports_tools_disabled(api_client, admin_user, production):
    api_client.force_authenticate(admin_user)
    resp = api_client.get("/api/admin/seed-demo/")
    assert resp.status_code == 200
    assert resp.data["demo_tools_enabled"] is False


@pytest.mark.django_db
def test_seed_demo_command_refused_in_production(seeded_roles, production):
    with pytest.raises(CommandError):
        call_command("seed_demo")
    assert not User.objects.filter(email="admin@spimis.tl").exists()


@pytest.mark.django_db
def test_seed_initial_creates_no_demo_accounts_in_production(seeded_roles, production, monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_EMAIL", "root@gov.tl")
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "a-Long-unique-passphrase-91")
    call_command("seed_initial")
    assert not User.objects.filter(email="admin@spimis.tl").exists()
    assert User.objects.get(email="root@gov.tl").is_superuser


@pytest.mark.django_db
def test_demo_allowed_with_explicit_opt_in(seeded_roles, settings, monkeypatch):
    settings.DEBUG = False
    monkeypatch.setenv("SPIMIS_ENABLE_DEMO_DATA", "true")
    call_command("seed_demo")
    assert User.objects.filter(email="admin@spimis.tl").exists()


@pytest.mark.django_db
def test_seed_endpoint_requires_system_admin(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    assert api_client.post("/api/admin/seed-demo/seed/", {}, format="json").status_code == 403
