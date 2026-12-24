from django.core.management.base import BaseCommand

from apps.organization.models import Ministry, Municipality, Sector

# NOTE: placeholder reference data, flagged for stakeholder confirmation
# (Unified Spec §B, open question #2). Replace with the authoritative MPIE lists.

SECTORS = [
    ("infrastructure", "Infrastructure"),
    ("health", "Health"),
    ("education", "Education"),
    ("agriculture", "Agriculture & Fisheries"),
    ("social", "Social Solidarity"),
    ("economy", "Economy & Finance"),
    ("governance", "Governance & Administration"),
]

MINISTRIES = [
    ("mpie", "Ministry of Planning and Strategic Investment", "governance"),
    ("mof", "Ministry of Finance", "economy"),
    ("moh", "Ministry of Health", "health"),
    ("moe", "Ministry of Education, Youth and Sport", "education"),
    ("mpw", "Ministry of Public Works", "infrastructure"),
    ("maf", "Ministry of Agriculture and Fisheries", "agriculture"),
    ("msssi", "Ministry of Social Solidarity and Inclusion", "social"),
]

# The 13 municipalities of Timor-Leste, with Ataúro (since 2022), and the RAEOA special region.
MUNICIPALITIES = [
    ("aileu", "Aileu"),
    ("ainaro", "Ainaro"),
    ("atauro", "Ataúro"),
    ("baucau", "Baucau"),
    ("bobonaro", "Bobonaro"),
    ("covalima", "Covalima"),
    ("dili", "Dili"),
    ("ermera", "Ermera"),
    ("lautem", "Lautém"),
    ("liquica", "Liquiçá"),
    ("manatuto", "Manatuto"),
    ("manufahi", "Manufahi"),
    ("viqueque", "Viqueque"),
    ("raeoa", "RAEOA (Oé-Cusse Ambeno)"),
]


class Command(BaseCommand):
    help = "Seed placeholder organization reference data (idempotent)."

    def handle(self, *args, **options):
        for code, name in SECTORS:
            Sector.objects.update_or_create(code=code, defaults={"name": name})
        for code, name in MUNICIPALITIES:
            Municipality.objects.update_or_create(code=code, defaults={"name": name})
        for code, name, sector_code in MINISTRIES:
            sector = Sector.objects.filter(code=sector_code).first()
            Ministry.objects.update_or_create(code=code, defaults={"name": name, "sector": sector})
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(SECTORS)} sectors, {len(MINISTRIES)} ministries, "
                f"{len(MUNICIPALITIES)} municipalities (placeholder data)."
            )
        )
