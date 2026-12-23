"""
seed_full_demo — Full SPIMIS Demo Dataset
==========================================
Creates a rich, realistic dataset for testing across all frameworks
(SDP, MTP, SDG, ASEAN) with complete planning hierarchy, indicators,
budget data, proposals in various workflow states, and indicator values.

Usage:
    python manage.py seed_full_demo              # seed (refuses if data exists)
    python manage.py seed_full_demo --force      # seed even if data exists
    python manage.py seed_full_demo --purge      # delete all demo data (keeps users)

Dependencies (must run first):
    seed_roles → seed_org → seed_demo → seed_workflows
"""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.budget.models import BudgetAllocation, BudgetCeiling, Expenditure, FundingSource
from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Direction, Frequency, Indicator
from apps.organization.models import Ministry, Municipality
from apps.planning.models import Framework, Objective, Outcome, PlanStatus, Program, StrategicGoal
from apps.proposals.models import ProgressReport, ProjectMilestone, ProjectProposal
from apps.workflow.engine import perform_transition, start_workflow
from apps.workflow.models import WorkflowDefinition, WorkflowTransition

from .seed_demo import require_demo_seeding_allowed

User = get_user_model()


# ---------------------------------------------------------------------------
# DATA DEFINITIONS
# ---------------------------------------------------------------------------

# ---- Strategic Goals -------------------------------------------------------
STRATEGIC_GOALS = [
    # SDP Goals
    {
        "code": "SDP-1",
        "title": "Inclusive and Sustainable Economic Growth",
        "description": (
            "Diversify the non-oil economy, attract private sector investment, "
            "and create quality employment opportunities for all Timorese citizens."
        ),
        "framework": Framework.SDP,
        "ministry_code": "mpie",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDP-2",
        "title": "Universal Access to Quality Healthcare",
        "description": (
            "Expand primary healthcare coverage to all 13 municipalities, "
            "reduce maternal and child mortality, and strengthen health infrastructure."
        ),
        "framework": Framework.SDP,
        "ministry_code": "moh",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "SDP-3",
        "title": "Quality Education and Human Capital Development",
        "description": (
            "Improve literacy rates, increase tertiary education enrollment, "
            "and align the education system with labour market demands."
        ),
        "framework": Framework.SDP,
        "ministry_code": "moe",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDP-4",
        "title": "Infrastructure Development and Connectivity",
        "description": (
            "Build and rehabilitate national road networks, expand electrification, "
            "and improve access to clean water and sanitation across all municipalities."
        ),
        "framework": Framework.SDP,
        "ministry_code": "mpw",
        "status": PlanStatus.DELAYED,
        "target_year": 2030,
    },
    # MTP Goals
    {
        "code": "MTP-1",
        "title": "Fiscal Consolidation and Revenue Diversification",
        "description": (
            "Reduce dependence on petroleum revenues through broadening the tax base, "
            "improving revenue collection efficiency, and prudent expenditure management."
        ),
        "framework": Framework.MTP,
        "ministry_code": "mof",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "MTP-2",
        "title": "Agricultural Productivity and Food Security",
        "description": (
            "Increase smallholder agricultural productivity, reduce food import dependency, "
            "and develop sustainable fisheries management."
        ),
        "framework": Framework.MTP,
        "ministry_code": "maf",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "MTP-3",
        "title": "Social Protection and Vulnerability Reduction",
        "description": (
            "Expand social transfer programmes to reach the poorest quintile, "
            "strengthen disability inclusion, and improve child protection systems."
        ),
        "framework": Framework.MTP,
        "ministry_code": "msssi",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    # SDG Goals — all 17
    {
        "code": "SDG-1",
        "title": "No Poverty",
        "description": "End poverty in all its forms everywhere in Timor-Leste.",
        "framework": Framework.SDG,
        "ministry_code": "msssi",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "SDG-2",
        "title": "Zero Hunger",
        "description": "End hunger, achieve food security and improved nutrition, and promote sustainable agriculture.",
        "framework": Framework.SDG,
        "ministry_code": "maf",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "SDG-3",
        "title": "Good Health and Well-Being",
        "description": "Ensure healthy lives and promote well-being for all at all ages.",
        "framework": Framework.SDG,
        "ministry_code": "moh",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-4",
        "title": "Quality Education",
        "description": "Ensure inclusive and equitable quality education and promote lifelong learning opportunities for all.",
        "framework": Framework.SDG,
        "ministry_code": "moe",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-5",
        "title": "Gender Equality",
        "description": "Achieve gender equality and empower all women and girls.",
        "framework": Framework.SDG,
        "ministry_code": "msssi",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "SDG-6",
        "title": "Clean Water and Sanitation",
        "description": "Ensure availability and sustainable management of water and sanitation for all.",
        "framework": Framework.SDG,
        "ministry_code": "mpw",
        "status": PlanStatus.DELAYED,
        "target_year": 2030,
    },
    {
        "code": "SDG-7",
        "title": "Affordable and Clean Energy",
        "description": "Ensure access to affordable, reliable, sustainable and modern energy for all.",
        "framework": Framework.SDG,
        "ministry_code": "mpw",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-8",
        "title": "Decent Work and Economic Growth",
        "description": "Promote sustained, inclusive and sustainable economic growth, full and productive employment.",
        "framework": Framework.SDG,
        "ministry_code": "mpie",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-9",
        "title": "Industry, Innovation and Infrastructure",
        "description": "Build resilient infrastructure, promote inclusive and sustainable industrialization.",
        "framework": Framework.SDG,
        "ministry_code": "mpw",
        "status": PlanStatus.DELAYED,
        "target_year": 2030,
    },
    {
        "code": "SDG-10",
        "title": "Reduced Inequalities",
        "description": "Reduce inequality within and among countries.",
        "framework": Framework.SDG,
        "ministry_code": "msssi",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "SDG-11",
        "title": "Sustainable Cities and Communities",
        "description": "Make cities and human settlements inclusive, safe, resilient and sustainable.",
        "framework": Framework.SDG,
        "ministry_code": "mpw",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-12",
        "title": "Responsible Consumption and Production",
        "description": "Ensure sustainable consumption and production patterns.",
        "framework": Framework.SDG,
        "ministry_code": "mpie",
        "status": PlanStatus.DRAFT,
        "target_year": 2030,
    },
    {
        "code": "SDG-13",
        "title": "Climate Action",
        "description": "Take urgent action to combat climate change and its impacts.",
        "framework": Framework.SDG,
        "ministry_code": "mpie",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "SDG-14",
        "title": "Life Below Water",
        "description": "Conserve and sustainably use the oceans, seas and marine resources.",
        "framework": Framework.SDG,
        "ministry_code": "maf",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-15",
        "title": "Life on Land",
        "description": "Protect, restore and promote sustainable use of terrestrial ecosystems.",
        "framework": Framework.SDG,
        "ministry_code": "maf",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-16",
        "title": "Peace, Justice and Strong Institutions",
        "description": "Promote peaceful and inclusive societies for sustainable development.",
        "framework": Framework.SDG,
        "ministry_code": "mpie",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "SDG-17",
        "title": "Partnerships for the Goals",
        "description": "Strengthen the means of implementation and revitalize the Global Partnership for Sustainable Development.",
        "framework": Framework.SDG,
        "ministry_code": "mof",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    # ASEAN Goals
    {
        "code": "ASEAN-1",
        "title": "Trade Facilitation and Economic Integration",
        "description": "Progress toward ASEAN economic community participation and trade facilitation standards.",
        "framework": Framework.ASEAN,
        "ministry_code": "mpie",
        "status": PlanStatus.ON_TRACK,
        "target_year": 2030,
    },
    {
        "code": "ASEAN-2",
        "title": "Human Capital Development for ASEAN Competitiveness",
        "description": "Develop Timorese human capital to meet ASEAN professional and educational standards.",
        "framework": Framework.ASEAN,
        "ministry_code": "moe",
        "status": PlanStatus.AT_RISK,
        "target_year": 2030,
    },
    {
        "code": "ASEAN-3",
        "title": "Infrastructure Connectivity with ASEAN Neighbours",
        "description": "Develop sea and air transport links to support ASEAN connectivity frameworks.",
        "framework": Framework.ASEAN,
        "ministry_code": "mpw",
        "status": PlanStatus.DELAYED,
        "target_year": 2030,
    },
]

# ---- Outcomes per Goal (code_prefix: [outcome data]) ----------------------
OUTCOMES = {
    "SDP-1": [
        {"code": "SDP-1.1", "title": "Increased public and private investment alignment", "status": PlanStatus.ON_TRACK, "target_year": 2028},
        {"code": "SDP-1.2", "title": "Non-oil GDP diversification into tourism and agriculture", "status": PlanStatus.AT_RISK, "target_year": 2030},
        {"code": "SDP-1.3", "title": "Improved business environment and reduced regulatory burden", "status": PlanStatus.ON_TRACK, "target_year": 2027},
    ],
    "SDP-2": [
        {"code": "SDP-2.1", "title": "Expanded primary healthcare access in rural municipalities", "status": PlanStatus.AT_RISK, "target_year": 2028},
        {"code": "SDP-2.2", "title": "Reduced maternal and under-5 mortality rates", "status": PlanStatus.ON_TRACK, "target_year": 2030},
        {"code": "SDP-2.3", "title": "Strengthened healthcare workforce capacity", "status": PlanStatus.DELAYED, "target_year": 2029},
    ],
    "SDP-3": [
        {"code": "SDP-3.1", "title": "Improved primary school completion and literacy rates", "status": PlanStatus.ON_TRACK, "target_year": 2028},
        {"code": "SDP-3.2", "title": "Increased TVET and tertiary education enrollment", "status": PlanStatus.AT_RISK, "target_year": 2030},
    ],
    "SDP-4": [
        {"code": "SDP-4.1", "title": "National road network rehabilitated to all-weather standard", "status": PlanStatus.DELAYED, "target_year": 2029},
        {"code": "SDP-4.2", "title": "Electrification extended to rural communities", "status": PlanStatus.ON_TRACK, "target_year": 2028},
        {"code": "SDP-4.3", "title": "Improved access to safe water and sanitation", "status": PlanStatus.AT_RISK, "target_year": 2030},
    ],
    "MTP-1": [
        {"code": "MTP-1.1", "title": "Broadened tax base and improved revenue collection", "status": PlanStatus.ON_TRACK, "target_year": 2027},
        {"code": "MTP-1.2", "title": "Petroleum Fund sustainability safeguarded", "status": PlanStatus.ON_TRACK, "target_year": 2030},
    ],
    "MTP-2": [
        {"code": "MTP-2.1", "title": "Smallholder rice and maize yields increased", "status": PlanStatus.AT_RISK, "target_year": 2028},
        {"code": "MTP-2.2", "title": "Fisheries exports expanded and sustainably managed", "status": PlanStatus.ON_TRACK, "target_year": 2030},
    ],
    "MTP-3": [
        {"code": "MTP-3.1", "title": "Social transfer coverage expanded to poorest households", "status": PlanStatus.ON_TRACK, "target_year": 2027},
        {"code": "MTP-3.2", "title": "Disability inclusion mainstreamed across government programmes", "status": PlanStatus.DELAYED, "target_year": 2030},
    ],
    "SDG-1": [
        {"code": "SDG-1.1", "title": "Poverty headcount ratio reduced below 20%", "status": PlanStatus.AT_RISK, "target_year": 2030},
    ],
    "SDG-3": [
        {"code": "SDG-3.1", "title": "Under-5 mortality reduced to below 30 per 1,000 live births", "status": PlanStatus.ON_TRACK, "target_year": 2030},
    ],
    "SDG-4": [
        {"code": "SDG-4.1", "title": "Primary completion rate reaches 95%", "status": PlanStatus.ON_TRACK, "target_year": 2030},
    ],
    "SDG-8": [
        {"code": "SDG-8.1", "title": "Youth unemployment rate reduced to below 15%", "status": PlanStatus.AT_RISK, "target_year": 2030},
    ],
}

# ---- Objectives per Outcome (outcome_code: [objective data]) ---------------
OBJECTIVES = {
    "SDP-1.1": [
        {"title": "Develop public-private partnership legal framework", "status": PlanStatus.ON_TRACK, "target_year": 2026},
        {"title": "Establish investment promotion agency capacity", "status": PlanStatus.ON_TRACK, "target_year": 2027},
    ],
    "SDP-1.2": [
        {"title": "Develop tourism master plan and implement marketing strategy", "status": PlanStatus.AT_RISK, "target_year": 2028},
        {"title": "Expand coffee and vanilla export value chains", "status": PlanStatus.ON_TRACK, "target_year": 2028},
    ],
    "SDP-2.1": [
        {"title": "Construct and equip 30 new community health posts", "status": PlanStatus.AT_RISK, "target_year": 2027},
        {"title": "Deploy mobile health clinics to remote sucos", "status": PlanStatus.ON_TRACK, "target_year": 2026},
    ],
    "SDP-4.1": [
        {"title": "Rehabilitate Dili–Baucau national highway", "status": PlanStatus.DELAYED, "target_year": 2028},
        {"title": "Rehabilitate Dili–Aileu national road", "status": PlanStatus.ON_TRACK, "target_year": 2027},
    ],
}

# ---- Programs per Objective (objective_title_fragment: [program data]) -----
PROGRAMS = {
    "public-private partnership": [
        {"title": "PPP Framework Development Programme", "budget_ceiling": "2000000.00", "status": PlanStatus.ON_TRACK, "target_year": 2026},
    ],
    "investment promotion": [
        {"title": "Investment Promotion Capacity Building", "budget_ceiling": "1500000.00", "status": PlanStatus.ON_TRACK, "target_year": 2027},
    ],
    "community health posts": [
        {"title": "Community Health Infrastructure Expansion", "budget_ceiling": "15000000.00", "status": PlanStatus.AT_RISK, "target_year": 2027},
    ],
    "Dili–Aileu": [
        {"title": "Dili–Aileu Road Rehabilitation Programme", "budget_ceiling": "12500000.00", "status": PlanStatus.ON_TRACK, "target_year": 2027},
    ],
}

# ---- Programme each demo indicator measures (Government Programmes dashboard)
INDICATOR_PROGRAMMES = {
    "IND-FDI": "Investment Promotion Capacity Building",
    "IND-PHC-COVERAGE": "Community Health Infrastructure Expansion",
    "IND-MMR": "Community Health Infrastructure Expansion",
    "IND-U5MR": "Community Health Infrastructure Expansion",
    "IND-ROAD-PAVED": "Dili–Aileu Road Rehabilitation Programme",
}

# ---- Earlier years' budget lines, for the five-year trend ------------------
# (ministry code, title, programme, [(fiscal year, budget, spent)])
BUDGET_HISTORY = [
    (
        "mpw",
        "Road Rehabilitation Programme",
        "Dili–Aileu Road Rehabilitation Programme",
        [
            (2022, "6200000.00", "4900000.00"),
            (2023, "7800000.00", "6700000.00"),
            (2024, "9100000.00", "7600000.00"),
            (2025, "11000000.00", "9800000.00"),
        ],
    ),
    (
        "moh",
        "Community Health Infrastructure",
        "Community Health Infrastructure Expansion",
        [
            (2022, "5400000.00", "4700000.00"),
            (2023, "6100000.00", "5600000.00"),
            (2024, "7300000.00", "6200000.00"),
            (2025, "9200000.00", "8100000.00"),
        ],
    ),
    (
        "mpie",
        "Investment Promotion",
        "Investment Promotion Capacity Building",
        [
            (2023, "400000.00", "310000.00"),
            (2024, "550000.00", "480000.00"),
            (2025, "700000.00", "640000.00"),
        ],
    ),
]

# ---- Indicators ------------------------------------------------------------
INDICATORS = [
    {
        "code": "IND-GDP-GROWTH",
        "name": "Non-oil GDP growth rate",
        "unit": "%",
        "direction": Direction.INCREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDP-1",
        "baseline_value": "2.5000",
        "baseline_year": 2022,
        "target_value": "5.0000",
        "target_year": 2030,
        "disaggregations": ["sector", "municipality"],
        "values": [
            (2022, None, "", "", "2.5000"),
            (2023, None, "", "", "2.9000"),
            (2024, None, "", "", "3.4000"),
            (2025, None, "", "", "3.8000"),
        ],
    },
    {
        "code": "IND-FDI",
        "name": "Foreign direct investment inflows (USD million)",
        "unit": "USD million",
        "direction": Direction.INCREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDP-1",
        "baseline_value": "45.0000",
        "baseline_year": 2022,
        "target_value": "200.0000",
        "target_year": 2030,
        "disaggregations": ["sector"],
        "values": [
            (2022, None, "", "", "45.0000"),
            (2023, None, "", "", "58.0000"),
            (2024, None, "", "", "72.0000"),
            (2025, None, "", "", "89.0000"),
        ],
    },
    {
        "code": "IND-PHC-COVERAGE",
        "name": "Primary healthcare coverage",
        "unit": "%",
        "direction": Direction.INCREASE,
        "frequency": Frequency.QUARTERLY,
        "goal_code": "SDP-2",
        "baseline_value": "62.0000",
        "baseline_year": 2022,
        "target_value": "90.0000",
        "target_year": 2030,
        "disaggregations": ["sex", "age", "municipality", "disability"],
        "values": [
            (2022, None, "", "", "62.0000"),
            (2023, None, "", "", "65.5000"),
            (2024, None, "", "", "68.0000"),
            (2025, 1, "", "", "69.0000"),
            (2025, 2, "", "", "70.0000"),
            (2025, 3, "", "", "71.0000"),
            (2025, 4, "", "", "72.0000"),
            (2025, None, "sex", "female", "74.0000"),
            (2025, None, "sex", "male", "70.0000"),
            (2025, None, "age", "under_5", "85.0000"),
            (2025, None, "municipality", "dili", "89.0000"),
            (2025, None, "municipality", "baucau", "68.0000"),
            (2025, None, "municipality", "ermera", "55.0000"),
        ],
    },
    {
        "code": "IND-MMR",
        "name": "Maternal mortality ratio (per 100,000 live births)",
        "unit": "per 100,000",
        "direction": Direction.DECREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDP-2",
        "baseline_value": "142.0000",
        "baseline_year": 2022,
        "target_value": "70.0000",
        "target_year": 2030,
        "disaggregations": ["municipality"],
        "values": [
            (2022, None, "", "", "142.0000"),
            (2023, None, "", "", "128.0000"),
            (2024, None, "", "", "115.0000"),
        ],
    },
    {
        "code": "IND-LITERACY-RATE",
        "name": "Adult literacy rate",
        "unit": "%",
        "direction": Direction.INCREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDP-3",
        "baseline_value": "68.0000",
        "baseline_year": 2022,
        "target_value": "90.0000",
        "target_year": 2030,
        "disaggregations": ["sex", "municipality"],
        "values": [
            (2022, None, "", "", "68.0000"),
            (2023, None, "", "", "70.5000"),
            (2024, None, "", "", "73.0000"),
            (2024, None, "sex", "female", "65.0000"),
            (2024, None, "sex", "male", "81.0000"),
        ],
    },
    {
        "code": "IND-ROAD-PAVED",
        "name": "National road network in good/fair condition",
        "unit": "%",
        "direction": Direction.INCREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDP-4",
        "baseline_value": "41.0000",
        "baseline_year": 2022,
        "target_value": "80.0000",
        "target_year": 2029,
        "disaggregations": ["municipality"],
        "values": [
            (2022, None, "", "", "41.0000"),
            (2023, None, "", "", "44.0000"),
            (2024, None, "", "", "47.5000"),
        ],
    },
    {
        "code": "IND-TAX-REVENUE",
        "name": "Domestic tax revenue (USD million)",
        "unit": "USD million",
        "direction": Direction.INCREASE,
        "frequency": Frequency.QUARTERLY,
        "goal_code": "MTP-1",
        "baseline_value": "85.0000",
        "baseline_year": 2022,
        "target_value": "200.0000",
        "target_year": 2030,
        "disaggregations": ["sector"],
        "values": [
            (2022, None, "", "", "85.0000"),
            (2023, None, "", "", "92.0000"),
            (2024, None, "", "", "105.0000"),
            (2025, 1, "", "", "28.0000"),
            (2025, 2, "", "", "29.5000"),
            (2025, 3, "", "", "31.0000"),
        ],
    },
    {
        "code": "IND-POVERTY-RATE",
        "name": "National poverty headcount ratio",
        "unit": "%",
        "direction": Direction.DECREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDG-1",
        "baseline_value": "41.8000",
        "baseline_year": 2022,
        "target_value": "20.0000",
        "target_year": 2030,
        "disaggregations": ["sex", "municipality"],
        "values": [
            (2022, None, "", "", "41.8000"),
            (2023, None, "", "", "38.5000"),
            (2024, None, "", "", "35.0000"),
        ],
    },
    {
        "code": "IND-U5MR",
        "name": "Under-5 mortality rate (per 1,000 live births)",
        "unit": "per 1,000",
        "direction": Direction.DECREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDG-3",
        "baseline_value": "45.0000",
        "baseline_year": 2022,
        "target_value": "25.0000",
        "target_year": 2030,
        "disaggregations": ["sex", "municipality"],
        "values": [
            (2022, None, "", "", "45.0000"),
            (2023, None, "", "", "41.0000"),
            (2024, None, "", "", "37.5000"),
        ],
    },
    {
        "code": "IND-YOUTH-UNEMPLOYMENT",
        "name": "Youth unemployment rate (15–24 years)",
        "unit": "%",
        "direction": Direction.DECREASE,
        "frequency": Frequency.ANNUAL,
        "goal_code": "SDG-8",
        "baseline_value": "32.0000",
        "baseline_year": 2022,
        "target_value": "15.0000",
        "target_year": 2030,
        "disaggregations": ["sex", "municipality"],
        "values": [
            (2022, None, "", "", "32.0000"),
            (2023, None, "", "", "30.5000"),
            (2024, None, "", "", "28.0000"),
            (2024, None, "sex", "female", "35.0000"),
            (2024, None, "sex", "male", "22.0000"),
        ],
    },
]

# ---- Funding Sources -------------------------------------------------------
FUNDING_SOURCES = [
    ("government", "Government of Timor-Leste", FundingSource.SourceType.GOVERNMENT),
    ("undp", "UNDP Timor-Leste", FundingSource.SourceType.DONOR),
    ("worldbank", "World Bank", FundingSource.SourceType.DONOR),
    ("eu", "European Union", FundingSource.SourceType.DONOR),
    ("adb", "Asian Development Bank", FundingSource.SourceType.DONOR),
    ("ausaid", "Australian DFAT", FundingSource.SourceType.DONOR),
]

# ---- Budget Ceilings (ministry_code, fiscal_year, amount) -----------------
BUDGET_CEILINGS = [
    ("mpie", 2025, "45000000.00"),
    ("mpie", 2026, "50000000.00"),
    ("mpie", 2027, "55000000.00"),
    ("moh", 2025, "28000000.00"),
    ("moh", 2026, "32000000.00"),
    ("moh", 2027, "36000000.00"),
    ("moe", 2025, "35000000.00"),
    ("moe", 2026, "38000000.00"),
    ("moe", 2027, "42000000.00"),
    ("mpw", 2025, "60000000.00"),
    ("mpw", 2026, "65000000.00"),
    ("mpw", 2027, "70000000.00"),
    ("mof", 2025, "12000000.00"),
    ("mof", 2026, "13000000.00"),
    ("mof", 2027, "14000000.00"),
    ("maf", 2025, "18000000.00"),
    ("maf", 2026, "20000000.00"),
    ("maf", 2027, "22000000.00"),
    ("msssi", 2025, "25000000.00"),
    ("msssi", 2026, "28000000.00"),
    ("msssi", 2027, "31000000.00"),
]

# ---- Proposals (code, title, ministry_code, municipality_code, cost, priority, notes) -
PROPOSALS = [
    {
        "code": "PROP-001",
        "title": "Dili–Aileu Road Rehabilitation",
        "description": "Rehabilitate 45km of national road N01 to improve market access and reduce travel time.",
        "ministry_code": "mpw",
        "municipality_code": "aileu",
        "estimated_cost": "12500000.00",
        "priority_score": 90,
        "feasibility_notes": "Feasibility study completed Q1 2025. EIA approved.",
        "advance_to": "approved",
        "actor_role": "approver",
    },
    {
        "code": "PROP-002",
        "title": "Baucau Community Health Centre Upgrade",
        "description": "Expand Baucau district health centre to handle obstetric emergencies and critical care.",
        "ministry_code": "moh",
        "municipality_code": "baucau",
        "estimated_cost": "3200000.00",
        "priority_score": 85,
        "feasibility_notes": "Site assessment complete. Procurement ready.",
        "advance_to": "technical_review",
        "actor_role": "reviewer",
    },
    {
        "code": "PROP-003",
        "title": "Ermera Coffee Value Chain Development",
        "description": "Support Ermera coffee cooperative with processing equipment and export facilitation.",
        "ministry_code": "maf",
        "municipality_code": "ermera",
        "estimated_cost": "800000.00",
        "priority_score": 72,
        "feasibility_notes": "Market study completed. Cooperative registered.",
        "advance_to": "approved",
        "actor_role": "financial_officer",
    },
    {
        "code": "PROP-004",
        "title": "Dili Rural Electrification Phase 2",
        "description": "Extend power grid to 12 sucos in Dili hinterland with solar-diesel hybrid systems.",
        "ministry_code": "mpw",
        "municipality_code": "dili",
        "estimated_cost": "5600000.00",
        "priority_score": 80,
        "feasibility_notes": "Phase 1 completed. Technical specs ready for Phase 2.",
        "advance_to": "approved",
        "actor_role": "sector_planner",
    },
    {
        "code": "PROP-005",
        "title": "TVET Centre Construction — Manatuto",
        "description": "Construct a new Technical and Vocational Education and Training centre serving eastern municipalities.",
        "ministry_code": "moe",
        "municipality_code": "manatuto",
        "estimated_cost": "2100000.00",
        "priority_score": 68,
        "feasibility_notes": "Land allocated. Architectural design in progress.",
        "advance_to": "draft",
        "actor_role": None,
    },
]


# ---------------------------------------------------------------------------
# COMMAND
# ---------------------------------------------------------------------------

class Command(BaseCommand):
    help = (
        "Seed full SPIMIS demo dataset (SDG, SDP, MTP, ASEAN goals, indicators, "
        "budget, proposals). Use --purge to delete demo data. Use --force to re-seed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--purge",
            action="store_true",
            help="Delete all demo data (users are NOT deleted).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Re-seed even if demo data already exists.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        require_demo_seeding_allowed()
        if options["purge"]:
            self._purge()
            return

        # Guard: check if data already seeded
        if StrategicGoal.objects.exists() and not options["force"]:
            self.stderr.write(
                self.style.WARNING(
                    "Demo data already seeded. Use --force to re-seed or --purge to clear it first."
                )
            )
            return

        admin = User.objects.filter(email="admin@spimis.tl").first()
        if not admin:
            self.stderr.write(
                self.style.ERROR(
                    "Admin user not found. Run `seed_roles && seed_org && seed_demo` first."
                )
            )
            return

        ministries = {m.code: m for m in Ministry.objects.all()}
        municipalities = {m.code: m for m in Municipality.objects.all()}

        if not ministries:
            self.stderr.write(self.style.ERROR("No ministries found. Run `seed_org` first."))
            return

        # 1. Seed Strategic Goals
        self.stdout.write("  Seeding strategic goals...")
        goals = {}
        for g in STRATEGIC_GOALS:
            ministry = ministries.get(g["ministry_code"])
            if not ministry:
                self.stdout.write(f"    [SKIP] goal {g['code']}: ministry {g['ministry_code']} not found")
                continue
            goal, _ = StrategicGoal.objects.get_or_create(
                code=g["code"],
                defaults={
                    "title": g["title"],
                    "description": g["description"],
                    "framework": g["framework"],
                    "ministry": ministry,
                    "status": g["status"],
                    "target_year": g["target_year"],
                    "created_by": admin,
                },
            )
            goals[g["code"]] = goal
        self.stdout.write(self.style.SUCCESS(f"    ✓ {len(goals)} goals seeded"))

        # 2. Seed Outcomes
        self.stdout.write("  Seeding outcomes...")
        outcomes = {}
        outcome_count = 0
        for goal_code, outcome_list in OUTCOMES.items():
            goal = goals.get(goal_code)
            if not goal:
                continue
            for o in outcome_list:
                outcome, _ = Outcome.objects.get_or_create(
                    code=o["code"],
                    goal=goal,
                    defaults={
                        "title": o["title"],
                        "ministry": goal.ministry,
                        "status": o["status"],
                        "target_year": o["target_year"],
                        "created_by": admin,
                    },
                )
                outcomes[o["code"]] = outcome
                outcome_count += 1
        self.stdout.write(self.style.SUCCESS(f"    ✓ {outcome_count} outcomes seeded"))

        # 3. Seed Objectives
        self.stdout.write("  Seeding objectives...")
        objectives = {}
        obj_count = 0
        for outcome_code, obj_list in OBJECTIVES.items():
            outcome = outcomes.get(outcome_code)
            if not outcome:
                continue
            for o in obj_list:
                obj, _ = Objective.objects.get_or_create(
                    title=o["title"],
                    outcome=outcome,
                    defaults={
                        "ministry": outcome.ministry,
                        "status": o["status"],
                        "target_year": o["target_year"],
                        "created_by": admin,
                    },
                )
                objectives[obj.title.lower()] = obj
                obj_count += 1
        self.stdout.write(self.style.SUCCESS(f"    ✓ {obj_count} objectives seeded"))

        # 4. Seed Programs
        self.stdout.write("  Seeding programs...")
        programs = {}
        prog_count = 0
        for key_fragment, prog_list in PROGRAMS.items():
            # Find matching objective by title fragment
            matched_obj = None
            for title, obj in objectives.items():
                if key_fragment.lower() in title.lower():
                    matched_obj = obj
                    break
            if not matched_obj:
                continue
            for p in prog_list:
                prog, _ = Program.objects.get_or_create(
                    title=p["title"],
                    objective=matched_obj,
                    defaults={
                        "ministry": matched_obj.ministry,
                        "status": p["status"],
                        "target_year": p["target_year"],
                        "budget_ceiling": p["budget_ceiling"],
                        "created_by": admin,
                    },
                )
                programs[prog.title] = prog
                prog_count += 1
        self.stdout.write(self.style.SUCCESS(f"    ✓ {prog_count} programs seeded"))

        # 5. Seed Funding Sources
        self.stdout.write("  Seeding funding sources...")
        sources = {}
        for code, name, stype in FUNDING_SOURCES:
            sources[code], _ = FundingSource.objects.update_or_create(
                code=code, defaults={"name": name, "source_type": stype}
            )
        self.stdout.write(self.style.SUCCESS(f"    ✓ {len(sources)} funding sources seeded"))

        # 6. Seed Budget Ceilings
        self.stdout.write("  Seeding budget ceilings...")
        ceiling_count = 0
        for ministry_code, fy, amount in BUDGET_CEILINGS:
            ministry = ministries.get(ministry_code)
            if not ministry:
                continue
            BudgetCeiling.objects.update_or_create(
                ministry=ministry, fiscal_year=fy, defaults={"amount": amount}
            )
            ceiling_count += 1
        self.stdout.write(self.style.SUCCESS(f"    ✓ {ceiling_count} budget ceilings seeded"))

        # 7. Seed Indicators
        self.stdout.write("  Seeding indicators...")
        indicator_objs = {}
        indicator_count = 0
        for ind in INDICATORS:
            goal = goals.get(ind["goal_code"])
            if not goal:
                continue
            indicator_obj, _ = Indicator.objects.update_or_create(
                code=ind["code"],
                defaults={
                    "name": ind["name"],
                    "unit": ind["unit"],
                    "direction": ind["direction"],
                    "frequency": ind["frequency"],
                    "ministry": goal.ministry,
                    "goal": goal,
                    "baseline_value": ind["baseline_value"],
                    "baseline_year": ind["baseline_year"],
                    "target_value": ind["target_value"],
                    "target_year": ind["target_year"],
                    "disaggregations": ind["disaggregations"],
                    # Percentages are bounded; other units are left open.
                    "valid_min": 0 if ind["unit"] == "%" else None,
                    "valid_max": 100 if ind["unit"] == "%" else None,
                    "created_by": admin,
                },
            )
            indicator_objs[ind["code"]] = indicator_obj
            indicator_count += 1
        self.stdout.write(self.style.SUCCESS(f"    ✓ {indicator_count} indicators seeded"))

        # 8. Seed Indicator Values
        self.stdout.write("  Seeding indicator values...")
        value_count = 0
        for ind in INDICATORS:
            indicator_obj = indicator_objs.get(ind["code"])
            if not indicator_obj:
                continue
            for year, quarter, dimension, category, value in ind.get("values", []):
                _, created = IndicatorValue.objects.get_or_create(
                    indicator=indicator_obj,
                    period_year=year,
                    period_quarter=quarter,
                    dimension=dimension,
                    category=category,
                    defaults={"value": value, "recorded_by": admin},
                )
                if created:
                    value_count += 1
        self.stdout.write(self.style.SUCCESS(f"    ✓ {value_count} indicator values seeded"))

        # 9. Seed Proposals (with workflow advancement)
        self.stdout.write("  Seeding project proposals...")
        workflow_def = WorkflowDefinition.objects.filter(entity_type="project_proposal").first()
        if not workflow_def:
            self.stdout.write(self.style.WARNING("    [SKIP] No project_proposal workflow found — run seed_workflows first."))
        else:
            proposal_count = 0
            for p in PROPOSALS:
                ministry = ministries.get(p["ministry_code"])
                municipality = municipalities.get(p["municipality_code"])
                if not ministry:
                    continue

                proposal, created = ProjectProposal.objects.get_or_create(
                    code=p["code"],
                    defaults={
                        "title": p["title"],
                        "description": p["description"],
                        "ministry": ministry,
                        "municipality": municipality,
                        "estimated_cost": p["estimated_cost"],
                        "priority_score": p["priority_score"],
                        "feasibility_notes": p["feasibility_notes"],
                        "created_by": admin,
                    },
                )

                if created:
                    start_workflow(proposal, "project_proposal")
                    proposal_count += 1
                # Advance proposals still in draft (also repairs databases seeded
                # before the advancement worked).
                target_state = p.get("advance_to", "draft")
                instance = proposal.instance
                if instance and target_state != "draft" and instance.current_state.code == "draft":
                    self._advance_proposal(proposal, target_state, admin)

            self.stdout.write(self.style.SUCCESS(f"    ✓ {proposal_count} proposals seeded"))

        # 10. Seed Budget Allocations
        self.stdout.write("  Seeding budget allocations...")
        alloc_count = 0
        road_proposal = ProjectProposal.objects.filter(code="PROP-001").first()
        mpie = ministries.get("mpie")
        moh = ministries.get("moh")
        mof = ministries.get("mof")
        road_prog = programs.get("Dili–Aileu Road Rehabilitation Programme")

        if mpie:
            alloc, created = BudgetAllocation.objects.get_or_create(
                title="Road Rehabilitation Programme FY2026",
                ministry=mpie,
                fiscal_year=2026,
                defaults={
                    "amount": "12500000.00",
                    "funding_source": sources.get("government"),
                    "proposal": road_proposal,
                    "program": road_prog,
                    "created_by": admin,
                },
            )
            if created:
                alloc_count += 1
                Expenditure.objects.get_or_create(
                    allocation=alloc, date=date(2026, 3, 31), amount="3100000.00",
                    defaults={"description": "Q1 2026 construction works", "recorded_by": admin},
                )
                Expenditure.objects.get_or_create(
                    allocation=alloc, date=date(2026, 6, 30), amount="3400000.00",
                    defaults={"description": "Q2 2026 construction works", "recorded_by": admin},
                )

        if moh:
            alloc2, created = BudgetAllocation.objects.get_or_create(
                title="Primary Healthcare Expansion FY2026",
                ministry=moh,
                fiscal_year=2026,
                defaults={
                    "amount": "8000000.00",
                    "funding_source": sources.get("undp"),
                    "created_by": admin,
                },
            )
            if created:
                alloc_count += 1
                Expenditure.objects.get_or_create(
                    allocation=alloc2, date=date(2026, 3, 31), amount="1800000.00",
                    defaults={"description": "Q1 health facility supplies", "recorded_by": admin},
                )

            alloc3, created = BudgetAllocation.objects.get_or_create(
                title="Healthcare Workforce FY2026",
                ministry=moh,
                fiscal_year=2026,
                defaults={
                    "amount": "2500000.00",
                    "funding_source": sources.get("worldbank"),
                    "created_by": admin,
                },
            )
            if created:
                alloc_count += 1

        if mof:
            alloc4, created = BudgetAllocation.objects.get_or_create(
                title="Revenue Administration Modernisation FY2026",
                ministry=mof,
                fiscal_year=2026,
                defaults={
                    "amount": "1200000.00",
                    "funding_source": sources.get("adb"),
                    "created_by": admin,
                },
            )
            if created:
                alloc_count += 1

        self.stdout.write(self.style.SUCCESS(f"    ✓ {alloc_count} budget allocations seeded"))

        # 10b. Programme links and earlier budget years
        for code, programme_title in INDICATOR_PROGRAMMES.items():
            if programme_title in programs:
                # Never overwrite a link somebody chose.
                Indicator.objects.filter(code=code, program__isnull=True).update(
                    program=programs[programme_title]
                )
        history_count = 0
        for ministry_code, title, programme_title, years in BUDGET_HISTORY:
            ministry = ministries.get(ministry_code)
            if not ministry or not sources.get("government"):
                continue
            for year, amount, spent in years:
                line, created = BudgetAllocation.objects.get_or_create(
                    title=f"{title} FY{year}",
                    ministry=ministry,
                    fiscal_year=year,
                    defaults={
                        "amount": amount,
                        "funding_source": sources["government"],
                        "program": programs.get(programme_title),
                        "created_by": admin,
                    },
                )
                if created:
                    history_count += 1
                    Expenditure.objects.create(
                        allocation=line,
                        date=date(year, 12, 15),
                        amount=spent,
                        description=f"Spending in {year}",
                        recorded_by=admin,
                    )
        self.stdout.write(self.style.SUCCESS(f"    ✓ {history_count} earlier budget lines seeded"))

        # 11. Implementation of approved projects (stages, milestones, reports)
        self.stdout.write("  Seeding project implementation...")
        self.stdout.write(
            self.style.SUCCESS(f"    ✓ {self._seed_implementation(admin, ministries, sources)} projects")
        )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("✅ Full demo dataset seeded successfully!"))
        self.stdout.write(f"   Strategic Goals : {StrategicGoal.objects.count()}")
        self.stdout.write(f"   Outcomes        : {Outcome.objects.count()}")
        self.stdout.write(f"   Objectives      : {Objective.objects.count()}")
        self.stdout.write(f"   Programs        : {Program.objects.count()}")
        self.stdout.write(f"   Indicators      : {Indicator.objects.count()}")
        self.stdout.write(f"   Ind. Values     : {IndicatorValue.objects.count()}")
        self.stdout.write(f"   Proposals       : {ProjectProposal.objects.count()}")
        self.stdout.write(f"   Budget Allocs   : {BudgetAllocation.objects.count()}")

    def _advance_proposal(self, proposal, target_state, fallback):
        """Walk the proposal through workflow transitions until it reaches
        target_state, each step performed by a user holding a role that the
        transition requires (so the history reads like a real review)."""
        TRANSITION_PATH = {
            "submitted": ["submit"],
            "technical_review": ["submit", "start_technical"],
            "financial_review": ["submit", "start_technical", "technical_pass"],
            "approved": [
                "submit", "start_technical", "technical_pass", "financial_pass", "final_approve",
            ],
            "rejected": ["submit", "reject_submitted"],
        }
        transitions = TRANSITION_PATH.get(target_state, [])
        instance = getattr(proposal, "instance", None)
        if not instance:
            return
        makers = {proposal.created_by_id}
        for t_code in transitions:
            transition = WorkflowTransition.objects.filter(
                definition_id=instance.definition_id, code=t_code
            ).first()
            roles = (transition.required_roles if transition else None) or []
            candidates = User.objects.filter(roles__code__in=roles, is_active=True)
            if transition and transition.maker_allowed:
                actor = candidates.first() or fallback
                makers.add(actor.pk)
            else:
                actor = candidates.exclude(pk__in=makers).first()
                if actor is None:
                    return  # nobody independent to review it: leave it waiting
            perform_transition(instance, t_code, actor, comment="Seeded by seed_full_demo")
            instance.refresh_from_db()
            if instance.current_state.code == target_state:
                break

    def _seed_implementation(self, admin, ministries, sources):
        """Dates are relative to today so the three demo projects keep showing
        one of each schedule status: on track, delayed and at risk."""
        today = timezone.localdate()

        def d(days):
            return today + timedelta(days=days)

        plans = {
            # Road: construction, progress in line with time elapsed -> on track
            "PROP-001": {
                "dates": (d(-300), d(250), d(-290)),
                "milestones": [
                    ("Detailed design approved", "design", d(-230), d(-232)),
                    ("Works contract awarded", "procurement", d(-150), d(-140)),
                    ("50% of pavement laid", "construction", d(40), None),
                    ("Road handed over", "construction", d(250), None),
                ],
                "reports": [
                    (d(-240), "design", 8, "Design consultant mobilised; surveys complete.", ""),
                    (d(-160), "procurement", 18, "Tender evaluation finished.", "Award delayed 10 days by bid clarifications."),
                    (d(-70), "construction", 34, "Earthworks on km 0–20 complete.", ""),
                    (d(-10), "construction", 47, "Base course laid on km 0–18.", "Rainy season expected to slow works from January."),
                ],
                "allocation": None,  # already funded by the road allocation above
            },
            # Electrification: tender milestone missed -> delayed
            "PROP-004": {
                "dates": (d(-200), d(400), d(-170)),
                "milestones": [
                    ("Technical specifications final", "design", d(-120), d(-118)),
                    ("Tender awarded", "procurement", d(-45), None),
                    ("First 4 sucos connected", "construction", d(150), None),
                ],
                "reports": [
                    (d(-150), "design", 5, "Load survey of 12 sucos complete.", ""),
                    (d(-30), "procurement", 9, "Tender re-issued.", "First tender returned no compliant bids; award now expected in two months."),
                ],
                "allocation": ("mpw", "Rural Electrification Phase 2 FY2026", "1500000.00", [("200000.00", -60, "Design and tender costs")]),
            },
            # Coffee value chain: behind the time elapsed -> at risk
            "PROP-003": {
                "dates": (d(-150), d(60), d(-140)),
                "milestones": [
                    ("Processing equipment delivered", "procurement", d(-60), d(-55)),
                    ("Cooperative staff trained", "implementation", d(30), None),
                ],
                "reports": [
                    (d(-100), "procurement", 15, "Equipment ordered from supplier.", ""),
                    (d(-20), "implementation", 40, "Pulping station installed in Letefoho.", "Training postponed: trainer availability."),
                ],
                "allocation": ("maf", "Ermera Coffee Value Chain FY2026", "800000.00", [("450000.00", -50, "Processing equipment")]),
            },
        }

        seeded = 0
        for code, plan in plans.items():
            project = ProjectProposal.objects.filter(code=code).first()
            if not project or project.progress_reports.exists():
                continue
            inst = project.instance
            if not inst or not inst.current_state.is_approved:
                continue
            planned_start, planned_end, actual_start = plan["dates"]
            project.planned_start, project.planned_end = planned_start, planned_end
            project.actual_start = actual_start
            project.save(update_fields=["planned_start", "planned_end", "actual_start", "updated_at"])
            for title, stage, due, done in plan["milestones"]:
                ProjectMilestone.objects.create(
                    project=project, title=title, stage=stage, due_date=due, completed_on=done
                )
            for when, stage, pct, summary, issues in plan["reports"]:
                ProgressReport.objects.create(
                    project=project,
                    report_date=when,
                    stage=stage,
                    physical_progress=pct,
                    summary=summary,
                    issues=issues,
                    recorded_by=admin,
                )
            if plan["allocation"] and sources.get("government"):
                ministry_code, title, amount, spends = plan["allocation"]
                ministry = ministries.get(ministry_code) or project.ministry
                alloc, _ = BudgetAllocation.objects.get_or_create(
                    title=title,
                    ministry=ministry,
                    fiscal_year=today.year,
                    defaults={
                        "amount": amount,
                        "funding_source": sources["government"],
                        "proposal": project,
                        "created_by": admin,
                    },
                )
                for spent, days, desc in spends:
                    Expenditure.objects.get_or_create(
                        allocation=alloc,
                        date=d(days),
                        amount=spent,
                        defaults={"description": desc, "recorded_by": admin},
                    )
            seeded += 1
        return seeded

    def _purge(self):
        """Delete all demo planning/budget/indicator data. Users are NOT deleted."""
        self.stdout.write(self.style.WARNING("Purging all demo data (users preserved)..."))

        counts = {}

        # Reverse dependency order
        counts["IndicatorValues"] = IndicatorValue.objects.count()
        IndicatorValue.objects.all().delete()

        counts["Indicators"] = Indicator.objects.count()
        Indicator.objects.all().delete()

        counts["ProgressReports"] = ProgressReport.all_objects.count()
        ProgressReport.all_objects.all().delete()
        counts["Milestones"] = ProjectMilestone.all_objects.count()
        ProjectMilestone.all_objects.all().delete()

        counts["Expenditures"] = Expenditure.objects.count()
        Expenditure.objects.all().delete()

        counts["BudgetAllocations"] = BudgetAllocation.objects.count()
        BudgetAllocation.objects.all().delete()

        counts["BudgetCeilings"] = BudgetCeiling.objects.count()
        BudgetCeiling.objects.all().delete()

        counts["FundingSources"] = FundingSource.objects.count()
        FundingSource.objects.all().delete()

        counts["ProjectProposals"] = ProjectProposal.objects.count()
        ProjectProposal.objects.all().delete()

        # Planning hierarchy (cascade handles children)
        counts["Programs"] = Program.objects.count()
        Program.objects.all().delete()

        counts["Objectives"] = Objective.objects.count()
        Objective.objects.all().delete()

        counts["Outcomes"] = Outcome.objects.count()
        Outcome.objects.all().delete()

        counts["StrategicGoals"] = StrategicGoal.objects.count()
        StrategicGoal.objects.all().delete()

        for model_name, count in counts.items():
            if count > 0:
                self.stdout.write(f"  Deleted {count} {model_name}")

        self.stdout.write(self.style.SUCCESS("✅ Demo data purged. Users and org/role data intact."))
        self.stdout.write("   Run `seed_full_demo` to re-seed.")
