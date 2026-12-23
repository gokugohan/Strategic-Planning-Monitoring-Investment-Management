from django.db import migrations, models


def mark_decisions(apps, schema_editor):
    """Rejections and revision requests must say why."""
    apps.get_model("workflow", "WorkflowTransition").objects.filter(
        target_state__code__in=["revision_requested", "rejected"]
    ).update(comment_required=True)


class Migration(migrations.Migration):
    dependencies = [("workflow", "0003_workflowtransition_maker_allowed")]

    operations = [
        migrations.AddField(
            model_name="workflowtransition",
            name="comment_required",
            field=models.BooleanField(
                default=False,
                help_text="The person must say why (rejections, revision requests).",
            ),
        ),
        migrations.RunPython(mark_decisions, migrations.RunPython.noop),
    ]
