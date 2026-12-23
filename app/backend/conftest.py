import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from rest_framework.test import APIClient

from apps.organization.models import Ministry
from apps.rbac.constants import ROLE_DEFINITIONS
from apps.rbac.models import Role

User = get_user_model()


@pytest.fixture(scope="session", autouse=True)
def _create_postgis_extension(django_db_setup, django_db_blocker):
    """Ensure the PostGIS extension exists in the test database.

    pytest-django creates the test DB before any fixture runs; this session-
    scoped autouse fixture installs the extension once per test session so that
    GeoDjango models (PointField, etc.) can be migrated and queried.
    """
    with django_db_blocker.unblock():
        with connection.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS postgis;")

@pytest.fixture(autouse=True)
def _own_cache(settings):
    """Give each test an empty cache of its own, so rate limits and sign-in
    locks of one test (or of the running application) never reach another."""
    settings.CACHES = {
        "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
    }
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def seeded_roles(db):
    for d in ROLE_DEFINITIONS:
        Role.objects.update_or_create(
            code=d["code"],
            defaults={
                "name": d["name"],
                "description": d["description"],
                "national_scope": d["national_scope"],
            },
        )


@pytest.fixture
def ministries(db):
    return {
        "mpie": Ministry.objects.create(code="mpie", name="MPIE"),
        "moh": Ministry.objects.create(code="moh", name="Ministry of Health"),
    }


@pytest.fixture
def admin_user(db, seeded_roles):
    user = User.objects.create_user(
        email="admin@test.tl",
        password="pass12345",
        is_staff=True,
        is_superuser=True,
    )
    user.roles.add(Role.objects.get(code="system_admin"))
    return user


@pytest.fixture
def planner_user(db, seeded_roles, ministries):
    user = User.objects.create_user(
        email="planner@test.tl",
        password="pass12345",
        ministry=ministries["mpie"],
    )
    user.roles.add(Role.objects.get(code="sector_planner"))
    return user


def _role_user(email, role, ministry):
    user = User.objects.create_user(email=email, password="pass12345", ministry=ministry)
    user.roles.add(Role.objects.get(code=role))
    return user


@pytest.fixture
def finance_user(db, seeded_roles, ministries):
    """Financial officer (MPIE): manages budget allocations and expenditures."""
    return _role_user("finance@test.tl", "financial_officer", ministries["mpie"])


@pytest.fixture
def data_user(db, seeded_roles, ministries):
    """Data provider (MPIE): enters indicator values."""
    return _role_user("data@test.tl", "data_provider", ministries["mpie"])


@pytest.fixture
def me_user(db, seeded_roles, ministries):
    """M&E officer (MPIE): defines indicators."""
    return _role_user("me@test.tl", "me_officer", ministries["mpie"])
