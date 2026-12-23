"""The 11 SPIMIS roles (Unified Spec §7.1).

`national_scope=True` means the role can read data across all ministries;
otherwise the user is restricted to their own ministry's records.
"""

ROLE_DEFINITIONS = [
    {
        "code": "system_admin",
        "name": "Super Administrator / System Admin",
        "national_scope": True,
        "description": "Full platform management, configuration, user & role management.",
    },
    {
        "code": "mpie_planner",
        "name": "MPIE/UPI National Planner-Administrator",
        "national_scope": True,
        "description": "National & strategic plan registry, indicator governance, validation, dashboard oversight.",
    },
    {
        "code": "sector_planner",
        "name": "Sector / Line Ministry Planner",
        "national_scope": False,
        "description": "Sectoral plan creation, program definition, project proposal authoring.",
    },
    {
        "code": "data_provider",
        "name": "Ministry Data Provider / Project Officer",
        "national_scope": False,
        "description": "Submit indicator data, upload evidence, update project & milestone progress.",
    },
    {
        "code": "reviewer",
        "name": "Ministry Reviewer",
        "national_scope": False,
        "description": "Review submissions, approve/reject data, request revisions.",
    },
    {
        "code": "financial_officer",
        "name": "Financial Officer",
        "national_scope": False,
        "description": "Budget validation, allocation, expenditure tracking.",
    },
    {
        "code": "me_officer",
        "name": "M&E Officer",
        "national_scope": False,
        "description": "KPI/indicator definition & tracking, baseline/target/actual, evaluation reports.",
    },
    {
        "code": "approver",
        "name": "Approver (Director / Minister)",
        "national_scope": True,
        "description": "Multi-level technical/financial/ministerial approval and final sign-off.",
    },
    {
        "code": "donor_viewer",
        "name": "Donor Viewer",
        # Reads what its funding sources pay for (scoping.py), in any ministry.
        "national_scope": False,
        "description": "Read-only oversight of funded projects and donor-format reports.",
    },
    {
        "code": "auditor",
        "name": "Auditor",
        "national_scope": True,
        "description": "Read-only access to audit logs, transaction history, change history.",
    },
    {
        "code": "public_user",
        "name": "Public User",
        "national_scope": False,
        "description": "View public dashboards, download open-data exports.",
    },
]
