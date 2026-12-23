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
    # Changes to the protection of an account (accounts/notices.py).
    "security_password_changed": {
        "en": (
            "Your password was changed",
            "The password of your SPIMIS account was changed on {time}."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "A sua palavra-passe foi alterada",
            "A palavra-passe da sua conta SPIMIS foi alterada em {time}."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Ita-nia liafuan-pasee troka ona",
            "Liafuan-pasee ba ita-nia konta SPIMIS troka ona iha {time}."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_password_reset": {
        "en": (
            "An administrator set a new password",
            "An administrator set a new password for your SPIMIS account on {time}."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "Um administrador definiu uma nova palavra-passe",
            "Um administrador definiu uma nova palavra-passe para a sua conta SPIMIS em {time}."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Administradór tau liafuan-pasee foun",
            "Administradór tau liafuan-pasee foun ba ita-nia konta SPIMIS iha {time}."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_mfa_on": {
        "en": (
            "Two-factor authentication was turned on",
            "Two-factor authentication was turned on for your SPIMIS account on {time}."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "A autenticação de dois fatores foi ligada",
            "A autenticação de dois fatores da sua conta SPIMIS foi ligada em {time}."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Autentikasaun ho fatór rua ativu ona",
            "Autentikasaun ho fatór rua ba ita-nia konta SPIMIS ativu ona iha {time}."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_mfa_off": {
        "en": (
            "Two-factor authentication was turned off",
            "Two-factor authentication was turned off for your SPIMIS account on {time}."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "A autenticação de dois fatores foi desligada",
            "A autenticação de dois fatores da sua conta SPIMIS foi desligada em {time}."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Autentikasaun ho fatór rua la ativu ona",
            "Autentikasaun ho fatór rua ba ita-nia konta SPIMIS la ativu ona iha {time}."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_mfa_reset": {
        "en": (
            "An administrator removed your two-factor authentication",
            "An administrator removed the two-factor authentication of your SPIMIS account on {time}."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "Um administrador retirou a sua autenticação de dois fatores",
            "Um administrador retirou a autenticação de dois fatores da sua conta SPIMIS em {time}."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Administradór hasai ita-nia autentikasaun ho fatór rua",
            "Administradór hasai autentikasaun ho fatór rua hosi ita-nia konta SPIMIS iha {time}."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_recovery_codes": {
        "en": (
            "New recovery codes were made",
            "New recovery codes were made for your SPIMIS account on {time}. The former ones no longer work."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "Foram criados novos códigos de recuperação",
            "Foram criados novos códigos de recuperação para a sua conta SPIMIS em {time}. Os anteriores já não funcionam."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Kódigu rekuperasaun foun kria ona",
            "Kódigu rekuperasaun foun ba ita-nia konta SPIMIS kria ona iha {time}. Kódigu tuan la serve ona."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_recovery_code_used": {
        "en": (
            "A recovery code was used",
            "A recovery code of your SPIMIS account was used on {time}."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "Foi usado um código de recuperação",
            "Foi usado um código de recuperação da sua conta SPIMIS em {time}."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Kódigu rekuperasaun ida uza ona",
            "Kódigu rekuperasaun ida hosi ita-nia konta SPIMIS uza ona iha {time}."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
        ),
    },
    "security_locked": {
        "en": (
            "Your account was locked for a short time",
            "Too many wrong passwords or codes were entered for your SPIMIS account on {time}, so it was locked for some minutes."
            " If this was not you, tell your administrator at once.",
        ),
        "pt": (
            "A sua conta foi bloqueada por algum tempo",
            "Foram introduzidos demasiados códigos ou palavras-passe errados na sua conta SPIMIS em {time}, por isso ficou bloqueada durante alguns minutos."
            " Se não foi você, avise já o seu administrador.",
        ),
        "tet": (
            "Ita-nia konta blokeiu ba tempu badak",
            "Ema hatama liafuan-pasee ka kódigu sala dala barak ba ita-nia konta SPIMIS iha {time}, tanba ne'e konta blokeiu ba minutu balu."
            " Se la'ós ita mak halo, hateten kedas ba administradór.",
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
