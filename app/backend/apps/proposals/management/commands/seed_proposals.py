from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.organization.models import Ministry, Municipality
from apps.proposals.models import ProjectProposal
from apps.workflow.engine import start_workflow
from apps.workflow.models import WorkflowDefinition

User = get_user_model()


class Command(BaseCommand):
    help = "Seed a sample project proposal (idempotent). Run after seed_workflows + seed_demo."

    def handle(self, *args, **options):
        if not WorkflowDefinition.objects.filter(entity_type="project_proposal").exists():
            self.stderr.write(self.style.ERROR("Run seed_workflows first."))
            return

        mpie = Ministry.objects.filter(code="mpie").first()
        if not mpie:
            self.stderr.write(self.style.ERROR("Run seed_org/seed_demo first."))
            return
        admin = User.objects.filter(email="admin@spimis.tl").first()
        dili = Municipality.objects.filter(code="dili").first()

        proposal, created = ProjectProposal.objects.get_or_create(
            code="PROP-001",
            defaults={
                "title": "Dili–Aileu road rehabilitation",
                "description": "Rehabilitate 45km of national road to improve market access.",
                "ministry": mpie,
                "municipality": dili,
                "estimated_cost": "12500000.00",
                "priority_score": 80,
                "feasibility_notes": "Feasibility study completed Q1 2026.",
                "created_by": admin,
            },
        )
        if created:
            start_workflow(proposal, "project_proposal")
            self.stdout.write(self.style.SUCCESS("Seeded sample proposal PROP-001 (state: draft)."))
        else:
            self.stdout.write("PROP-001 already exists.")
