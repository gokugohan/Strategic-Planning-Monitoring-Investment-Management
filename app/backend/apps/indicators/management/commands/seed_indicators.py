from django.core.management.base import BaseCommand

from apps.indicators.models import Direction, Frequency, Indicator
from apps.organization.models import Ministry
from apps.planning.models import StrategicGoal


class Command(BaseCommand):
    help = "Seed sample indicators linked to seeded goals (idempotent). Run after seed_demo."

    def handle(self, *args, **options):
        mpie = Ministry.objects.filter(code="mpie").first()
        moh = Ministry.objects.filter(code="moh").first()
        if not mpie:
            self.stderr.write(self.style.ERROR("Run seed_org/seed_demo first."))
            return

        goal_growth = StrategicGoal.objects.filter(code="SDP-1").first()
        goal_health = StrategicGoal.objects.filter(code="SDP-2").first()

        samples = [
            {
                "code": "IND-GDP-GROWTH",
                "name": "Non-oil GDP growth rate",
                "unit": "%",
                "direction": Direction.INCREASE,
                "frequency": Frequency.ANNUAL,
                "ministry": mpie,
                "goal": goal_growth,
                "baseline_value": "2.5000",
                "baseline_year": 2024,
                "target_value": "5.0000",
                "target_year": 2030,
                "disaggregations": ["sector", "municipality"],
            },
            {
                "code": "IND-PHC-COVERAGE",
                "name": "Primary healthcare coverage",
                "unit": "%",
                "direction": Direction.INCREASE,
                "frequency": Frequency.QUARTERLY,
                "ministry": moh or mpie,
                "goal": goal_health,
                "baseline_value": "62.0000",
                "baseline_year": 2024,
                "target_value": "90.0000",
                "target_year": 2030,
                "disaggregations": ["sex", "age", "municipality", "disability"],
            },
        ]

        created = 0
        for s in samples:
            if s.get("unit") == "%":
                s.setdefault("valid_min", 0)
                s.setdefault("valid_max", 100)
            _, was_created = Indicator.objects.update_or_create(code=s.pop("code"), defaults=s)
            created += int(was_created)
        self.stdout.write(
            self.style.SUCCESS(
                f"Indicators seeded ({created} created, {len(samples) - created} updated)."
            )
        )
