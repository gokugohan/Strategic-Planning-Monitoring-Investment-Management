"""Text of every notification and e-mail, in the three languages of the portal.

A notification stores the template name and its values, so it can be read in
whatever language the person uses at that moment. Every template must exist in
every language with the same placeholders (see test_texts.py). The Tetum still
needs review by a native speaker.
"""

from datetime import date

LANGUAGES = ("en", "pt", "tet")
DEFAULT_LANGUAGE = "en"

# template: {language: (title, message)}
TEMPLATES = {
    "proposal_status": {
        "en": ("Proposal {code}: {state}", "Proposal “{title}” is now: {state}."),
        "pt": ("Proposta {code}: {state}", "A proposta “{title}” está agora no estado: {state}."),
        "tet": ("Proposta {code}: {state}", "Proposta “{title}” agora iha estadu: {state}."),
    },
    "proposal_status_comment": {
        "en": (
            "Proposal {code}: {state}",
            "Proposal “{title}” is now: {state}.\n\nReviewer's comment: {comment}",
        ),
        "pt": (
            "Proposta {code}: {state}",
            "A proposta “{title}” está agora no estado: {state}."
            "\n\nComentário do avaliador: {comment}",
        ),
        "tet": (
            "Proposta {code}: {state}",
            "Proposta “{title}” agora iha estadu: {state}.\n\nKomentáriu hosi avaliadór: {comment}",
        ),
    },
    "proposal_review": {
        "en": (
            "Proposal {code}: your review is needed",
            "Proposal “{title}” ({ministry}) is waiting for your review. Status: {state}."
            " Open the Reviewer Hub to review it.",
        ),
        "pt": (
            "Proposta {code}: é necessária a sua análise",
            "A proposta “{title}” ({ministry}) aguarda a sua análise. Estado: {state}."
            " Abra a Área de Análise para a analisar.",
        ),
        "tet": (
            "Proposta {code}: presiza ita-nia análize",
            "Proposta “{title}” ({ministry}) hein hela ita-nia análize. Estadu: {state}."
            " Loke Fatin Análize atu halo análize.",
        ),
    },
    "proposal_final_approval": {
        "en": (
            "Proposal {code}: your final approval is needed",
            "Proposal “{title}” ({ministry}) passed its reviews and is waiting for your decision."
            " Open the Reviewer Hub to decide.",
        ),
        "pt": (
            "Proposta {code}: é necessária a sua aprovação final",
            "A proposta “{title}” ({ministry}) passou as análises e aguarda a sua decisão."
            " Abra a Área de Análise para decidir.",
        ),
        "tet": (
            "Proposta {code}: presiza ita-nia aprovasaun finál",
            "Proposta “{title}” ({ministry}) liu ona análize sira no hein hela ita-nia desizaun."
            " Loke Fatin Análize atu foti desizaun.",
        ),
    },
    "proposal_reminder": {
        "en": (
            "Reminder: proposal {code} is waiting for action",
            "Proposal “{title}” has been in this state since {since}: {state}.",
        ),
        "pt": (
            "Lembrete: a proposta {code} aguarda uma ação",
            "A proposta “{title}” está neste estado desde {since}: {state}.",
        ),
        "tet": (
            "Lembrete: proposta {code} hein hela asaun",
            "Proposta “{title}” iha estadu ne'e dezde {since}: {state}.",
        ),
    },
    "period_opened": {
        "en": ("Data requested: {period}", "Please enter your indicators for {period} by {due}."),
        "pt": (
            "Dados pedidos: {period}",
            "Introduza os seus indicadores de {period} até {due}.",
        ),
        "tet": (
            "Husu dadus: {period}",
            "Favór hatama ita-nia indikadór sira ba {period} to'o {due}.",
        ),
    },
    "access_granted": {
        "en": (
            "Access granted: {period}",
            "You can change {period} data until {until}. Reason: {reason}",
        ),
        "pt": (
            "Acesso concedido: {period}",
            "Pode alterar os dados de {period} até {until}. Motivo: {reason}",
        ),
        "tet": (
            "Fó ona asesu: {period}",
            "Ita bele muda dadus {period} nian to'o {until}. Razaun: {reason}",
        ),
    },
    "access_requested": {
        "en": ("Access requested: {period}, {ministry}", "{person}: {reason}"),
        "pt": ("Pedido de acesso: {period}, {ministry}", "{person}: {reason}"),
        "tet": ("Husu asesu: {period}, {ministry}", "{person}: {reason}"),
    },
    "values_returned": {
        "en": (
            "Indicator values returned: {count}",
            "Please check and correct: {items}.\n\nReviewer's comment: {comment}",
        ),
        "pt": (
            "Valores de indicadores devolvidos: {count}",
            "Verifique e corrija: {items}.\n\nComentário do avaliador: {comment}",
        ),
        "tet": (
            "Valór indikadór ne'ebé fila: {count}",
            "Favór haree fali no hadi'a: {items}.\n\nKomentáriu hosi avaliadór: {comment}",
        ),
    },
    "backup_failed": {
        "en": ("Backup failed", "Backup {name} failed: {detail}"),
        "pt": ("A cópia de segurança falhou", "A cópia de segurança {name} falhou: {detail}"),
        "tet": ("Kópia seguransa falla", "Kópia seguransa {name} falla: {detail}"),
    },
    "backup_unverified": {
        "en": (
            "Backup failed verification",
            "Backup {name} was made but did not pass its check: {detail}",
        ),
        "pt": (
            "A cópia de segurança não passou na verificação",
            "A cópia de segurança {name} foi feita, mas não passou na verificação: {detail}",
        ),
        "tet": (
            "Kópia seguransa la liu verifikasaun",
            "Kópia seguransa {name} halo ona, maibé la liu verifikasaun: {detail}",
        ),
    },
    # E-mail only.
    "weekly_progress": {
        "en": (
            "SPIMIS: weekly indicator progress",
            "The latest indicator progress report is attached.",
        ),
        "pt": (
            "SPIMIS: progresso semanal dos indicadores",
            "Segue em anexo o relatório mais recente do progresso dos indicadores.",
        ),
        "tet": (
            "SPIMIS: progresu semanál indikadór sira-nian",
            "Relatóriu foun liu kona-ba progresu indikadór sira-nian iha aneksu.",
        ),
    },
}

# Same words as frontend/src/lib/proposalText.ts. English uses the name in the database.
STATES = {
    "pt": {
        "draft": "Rascunho",
        "submitted": "Submetida",
        "technical_review": "Análise técnica",
        "financial_review": "Análise financeira",
        "final_approval": "Aprovação final",
        "revision_requested": "Correções pedidas",
        "approved": "Aprovada",
        "rejected": "Rejeitada",
    },
    "tet": {
        "draft": "Rascuñu",
        "submitted": "Submete ona",
        "technical_review": "Análize téknika",
        "financial_review": "Análize finanseira",
        "final_approval": "Aprovasaun finál",
        "revision_requested": "Husu ona korresaun",
        "approved": "Aprova ona",
        "rejected": "Rejeita ona",
    },
}

# The standard names. A name an administrator changed is shown as it was entered.
STANDARD_STATES = {
    "draft": "Draft",
    "submitted": "Submitted",
    "technical_review": "Technical Review",
    "financial_review": "Financial Review",
    "final_approval": "Final Approval",
    "revision_requested": "Revision Requested",
    "approved": "Approved",
    "rejected": "Rejected",
}

DATE_VALUES = ("due", "until", "since")


def supported(language) -> str:
    return language if language in LANGUAGES else DEFAULT_LANGUAGE


def storable(values: dict) -> dict:
    """The values as JSON can hold them; dates become ISO text."""
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in values.items()}


def render(template: str, values: dict, language: str) -> tuple[str, str]:
    """(title, message) of a template, from values as returned by storable()."""
    language = supported(language)
    values = dict(values)
    for key in DATE_VALUES:
        if key in values:
            values[key] = date.fromisoformat(values[key]).strftime("%d/%m/%Y")
    if "state_code" in values:
        code = values["state_code"]
        if values["state"] == STANDARD_STATES.get(code):
            values["state"] = STATES.get(language, {}).get(code, values["state"])
    title, message = (text.format(**values) for text in TEMPLATES[template][language])
    # A line break in a title would make an invalid e-mail subject.
    return " ".join(title.split()), message
