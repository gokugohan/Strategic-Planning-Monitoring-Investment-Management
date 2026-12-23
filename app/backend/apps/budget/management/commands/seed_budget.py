from datetime import date

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from apps.budget.models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource
from apps.organization.models import Ministry
from apps.proposals.models import ProjectProposal

User = get_user_model()

FUNDING_SOURCES = [
    ("government", "Government of Timor-Leste", FundingSource.SourceType.GOVERNMENT),
    ("undp", "UNDP", FundingSource.SourceType.DONOR),
    ("worldbank", "World Bank", FundingSource.SourceType.DONOR),
    ("eu", "European Union", FundingSource.SourceType.DONOR),
]


class Command(BaseCommand):
    help = "Seed funding sources, ceilings, allocations and a sample expenditure (idempotent)."

    def handle(self, *args, **options):
        mpie = Ministry.objects.filter(code="mpie").first()
        moh = Ministry.objects.filter(code="moh").first()
        if not mpie:
            self.stderr.write(self.style.ERROR("Run seed_org/seed_demo first."))
            return
        admin = User.objects.filter(email="admin@spimis.tl").first()

        sources = {}
        for code, name, stype in FUNDING_SOURCES:
            sources[code], _ = FundingSource.objects.update_or_create(
                code=code, defaults={"name": name, "source_type": stype}
            )

        partner = User.objects.filter(email="donor@spimis.tl").first()
        if partner:  # reads only what its sources fund
            partner.funding_sources.add(sources["undp"], sources["worldbank"])

        BudgetCeiling.objects.update_or_create(
            ministry=mpie, fiscal_year=2026, defaults={"amount": "50000000.00"}
        )
        if moh:
            BudgetCeiling.objects.update_or_create(
                ministry=moh, fiscal_year=2026, defaults={"amount": "30000000.00"}
            )

        proposal = ProjectProposal.objects.filter(code="PROP-001").first()
        alloc, _ = BudgetAllocation.objects.get_or_create(
            title="Road rehabilitation programme",
            ministry=mpie,
            fiscal_year=2026,
            defaults={
                "amount": "12500000.00",
                "funding_source": sources["government"],
                "proposal": proposal,
                "created_by": admin,
            },
        )
        Expenditure.objects.get_or_create(
            allocation=alloc,
            date=date(2026, 3, 31),
            amount="3000000.00",
            defaults={"description": "Q1 works payment", "recorded_by": admin},
        )

        if moh:
            BudgetAllocation.objects.get_or_create(
                title="Primary healthcare expansion",
                ministry=moh,
                fiscal_year=2026,
                defaults={
                    "amount": "5000000.00",
                    "funding_source": sources["undp"],
                    "created_by": admin,
                },
            )

        self.stdout.write(
            self.style.SUCCESS("Budget data seeded (sources, ceilings, allocations, expenditure).")
        )
