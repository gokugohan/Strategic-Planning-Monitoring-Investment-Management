from django.db import migrations, models
from django.db.models import Q


def mark_maker_steps(apps, schema_editor):
    """Submitting a draft and resubmitting after a revision are the author's steps."""
    apps.get_model("workflow", "WorkflowTransition").objects.filter(
        Q(source_state__is_initial=True) | Q(code="resubmit")
    ).update(maker_allowed=True)


class Migration(migrations.Migration):
    dependencies = [("workflow", "0002_workflowdefinition_deleted_at_and_more")]

    operations = [
        migrations.AddField(
            model_name="workflowtransition",
            name="maker_allowed",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Whoever created or submitted the record may do this step (submit, resubmit). "
                    "Leave off for review and approval steps: another person must do those."
                ),
            ),
        ),
        migrations.RunPython(mark_maker_steps, migrations.RunPython.noop),
    ]
