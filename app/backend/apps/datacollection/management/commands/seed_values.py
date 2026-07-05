from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator

User = get_user_model()

# indicator_code, [(year, quarter, dimension, category, value), ...]
SAMPLE_VALUES = {
    "IND-GDP-GROWTH": [
        (2025, None, "", "", "3.2000"),
    ],
    "IND-PHC-COVERAGE": [
        (2025, None, "", "", "68.0000"),
        (2025, None, "sex", "female", "70.0000"),
        (2025, None, "sex", "male", "66.0000"),
    ],
}


class Command(BaseCommand):
    help = "Seed sample indicator actual values (idempotent). Run after seed_indicators."

    def handle(self, *args, **options):
        admin = User.objects.filter(email="admin@spimis.tl").first()
        created = 0
        for code, rows in SAMPLE_VALUES.items():
            indicator = Indicator.objects.filter(code=code).first()
            if not indicator:
                continue
            for year, quarter, dimension, category, value in rows:
                _, was_created = IndicatorValue.objects.get_or_create(
                    indicator=indicator,
                    period_year=year,
                    period_quarter=quarter,
                    dimension=dimension,
                    category=category,
                    defaults={"value": value, "recorded_by": admin},
                )
                created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"Indicator values seeded ({created} created)."))
