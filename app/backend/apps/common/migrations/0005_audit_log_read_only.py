"""Remove two-factor secrets from old entries, then make the table read-only.

The trigger covers what the model cannot: bulk updates, raw SQL and the Django
console. A database administrator who must remove entries (a retention decision)
can do so in a transaction that first runs
``SET LOCAL spimis.audit_maintenance = 'on'``.
"""

from django.db import migrations
from django.db.models import OuterRef, Subquery

LOCK = """
CREATE OR REPLACE FUNCTION spimis_audit_log_read_only() RETURNS trigger AS $$
BEGIN
    IF current_setting('spimis.audit_maintenance', true) = 'on' THEN
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'The audit log is read-only.' USING ERRCODE = 'insufficient_privilege';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER audit_log_read_only BEFORE UPDATE OR DELETE ON common_auditlog
    FOR EACH ROW EXECUTE FUNCTION spimis_audit_log_read_only();
"""
UNLOCK = """
DROP TRIGGER IF EXISTS audit_log_read_only ON common_auditlog;
DROP FUNCTION IF EXISTS spimis_audit_log_read_only();
"""


def clean(apps, schema_editor):
    AuditLog = apps.get_model("common", "AuditLog")
    User = apps.get_model("accounts", "User")
    AuditLog.objects.filter(actor__isnull=False, actor_email="").update(
        actor_email=Subquery(User.objects.filter(pk=OuterRef("actor_id")).values("email")[:1])
    )
    for entry in AuditLog.objects.filter(changes__has_key="mfa_secret"):
        entry.changes["mfa_secret"] = {
            side: "[hidden]" if value else None
            for side, value in entry.changes["mfa_secret"].items()
        }
        entry.save(update_fields=["changes"])


class Migration(migrations.Migration):
    dependencies = [
        ("common", "0004_audit_actor_and_events"),
        ("accounts", "0001_initial"),
    ]
    operations = [
        migrations.RunPython(clean, migrations.RunPython.noop),
        migrations.RunSQL(LOCK, UNLOCK),
    ]
