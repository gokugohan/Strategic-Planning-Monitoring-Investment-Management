"""Notifications and e-mails are written in each person's own language."""

from datetime import date
from string import Formatter

import pytest
from django.core.management import call_command

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.notifications.texts import LANGUAGES, PROGRESS_COLUMNS, STATES, TEMPLATES

VALUES = {"period": "2027 Q1", "due": date(2027, 4, 15)}


def _placeholders(text):
    return {name for _, name, _, _ in Formatter().parse(text) if name}


@pytest.mark.parametrize("template", TEMPLATES)
def test_every_language_has_the_same_values(template):
    texts = TEMPLATES[template]
    assert set(texts) == set(LANGUAGES)
    for part in (0, 1):
        assert len({frozenset(_placeholders(t[part])) for t in texts.values()}) == 1


@pytest.mark.django_db
def test_every_workflow_state_and_report_column_is_translated():
    from apps.reporting.reports import REPORTS
    from apps.workflow.models import WorkflowState

    call_command("seed_workflows")
    codes = set(WorkflowState.objects.values_list("code", flat=True))
    columns = set(REPORTS["indicators-progress"].column_keys)
    for language in ("pt", "tet"):
        assert codes <= set(STATES[language])
        assert columns == set(PROGRESS_COLUMNS[language])


@pytest.mark.django_db
def test_each_person_is_written_to_in_their_language(planner_user, admin_user, mailoutbox):
    planner_user.language = "pt"
    planner_user.save()
    notify([planner_user, admin_user], template="period_opened", values=VALUES, email=True)

    mails = {m.to[0]: m for m in mailoutbox}
    assert mails[planner_user.email].subject == "Dados pedidos: 2027 Q1"
    assert "até 15/04/2027" in mails[planner_user.email].body
    assert mails[admin_user.email].subject == "Data requested: 2027 Q1"  # none chosen: English
    assert Notification.objects.get(recipient=planner_user).title == "Dados pedidos: 2027 Q1"


@pytest.mark.django_db
def test_an_old_notification_follows_the_language_in_use(api_client, planner_user):
    note = notify(planner_user, template="period_opened", values=VALUES)[0]
    plain = notify(planner_user, "Plain title")[0]
    api_client.force_authenticate(planner_user)

    def title(query="", pk=note.pk):
        return api_client.get(f"/api/notifications/{pk}/{query}").data["title"]

    assert title() == "Data requested: 2027 Q1"
    assert title("?lang=tet") == "Husu dadus: 2027 Q1"
    assert title("?lang=xx") == "Data requested: 2027 Q1"
    planner_user.language = "pt"
    planner_user.save()
    assert title() == "Dados pedidos: 2027 Q1"
    assert title("?lang=tet", plain.pk) == "Plain title"
    # A template that no longer exists shows the text stored when it was sent.
    Notification.objects.filter(pk=note.pk).update(template="removed")
    assert title("?lang=pt") == "Data requested: 2027 Q1"


@pytest.mark.django_db
def test_text_typed_by_people_is_not_treated_as_a_template(planner_user):
    values = {"period": "2027 Q1", "ministry": "A\r\nB {x}", "person": "Ana", "reason": "{y} {0}"}
    note = notify(planner_user, template="access_requested", values=values)[0]
    assert note.title == "Access requested: 2027 Q1, A B {x}"
    assert note.message == "Ana: {y} {0}"


@pytest.mark.django_db
def test_decision_reaches_the_author_translated(
    api_client, planner_user, admin_user, ministries, mailoutbox
):
    call_command("seed_workflows")
    planner_user.language = "pt"
    planner_user.save()
    api_client.force_authenticate(planner_user)
    pid = api_client.post(
        "/api/project-proposals/",
        {"code": "PROP-L", "title": "Road", "ministry": ministries["mpie"].id},
        format="json",
    ).data["id"]
    url = f"/api/project-proposals/{pid}/transition/"
    api_client.post(url, {"transition": "submit"}, format="json")
    api_client.force_authenticate(admin_user)
    body = {"transition": "reject_submitted", "comment": "Sem orçamento"}
    assert api_client.post(url, body, format="json").status_code == 200
    mail = mailoutbox[-1]
    assert mail.subject == "Proposta PROP-L: Rejeitada"
    assert "Comentário do avaliador: Sem orçamento" in mail.body


@pytest.mark.django_db
def test_person_saves_their_language(api_client, planner_user):
    api_client.force_authenticate(planner_user)
    assert api_client.get("/api/auth/me/").data["language"] == ""
    assert api_client.patch("/api/auth/me/", {"language": "tet"}, format="json").status_code == 200
    assert api_client.patch("/api/auth/me/", {"language": "fr"}, format="json").status_code == 400
    api_client.put("/api/auth/me/", {"full_name": "Ana"}, format="json")
    planner_user.refresh_from_db()
    assert planner_user.language == "tet"


@pytest.mark.django_db
def test_weekly_report_is_sent_in_each_language(planner_user, admin_user, ministries, mailoutbox):
    from apps.accounts.models import User
    from apps.rbac.models import Role
    from apps.reporting.tasks import email_progress_report

    role, _ = Role.objects.get_or_create(code="mpie_planner", defaults={"name": "MPIE planner"})
    people = {
        code: User.objects.create_user(email=f"{code}@test.tl", password="x", language=code)
        for code in ("pt", "tet")
    }
    gone = User.objects.create_user(email="gone@test.tl", password="x", is_active=False)
    for user in (*people.values(), gone):
        user.roles.add(role)
    email_progress_report()
    sent = {address: m for m in mailoutbox for address in m.to}
    assert sent["pt@test.tl"].subject == "SPIMIS: progresso semanal dos indicadores"
    assert sent["pt@test.tl"].attachments[0][1].startswith("Código,Indicador")
    assert sent["tet@test.tl"].attachments[0][1].startswith("Kódigu,Indikadór")
    assert "gone@test.tl" not in sent
