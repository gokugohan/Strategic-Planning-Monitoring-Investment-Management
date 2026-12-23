# ruff: noqa: F811 (imported fixtures are used as arguments)
"""A financial officer reads proposals of other ministries, but only while these
wait for the financial review, and changes nothing but the review itself."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.documents.models import Document, DocumentVersion
from apps.notifications.models import Notification
from apps.organization.models import Municipality
from apps.proposals.models import ProjectProposal
from apps.proposals.tasks import remind_stalled_proposals
from apps.workflow.models import WorkflowInstance, WorkflowTransition

from .test_maker_checker import URL, advance, create, make_user, step  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def case(make_user, step, api_client, ministries):
    """An MPIE proposal in technical review; the officer belongs to Health."""
    people = SimpleNamespace(
        author=make_user("author", "sector_planner"),
        reviewer=make_user("rev", "reviewer"),
        approver=make_user("app", "approver"),
        finance=make_user("fin", "financial_officer"),
        health_reviewer=make_user("hrev", "reviewer"),
    )
    for user in (people.finance, people.health_reviewer):
        user.ministry = ministries["moh"]
        user.save()
    people.pid = create(api_client, people.author)
    people.document = Document.objects.create(
        title="Study", ministry=ministries["mpie"], object_id=people.pid,
        content_type=ContentType.objects.get_for_model(ProjectProposal),
    )
    DocumentVersion.objects.create(
        document=people.document, version=1, original_filename="a.txt", size=5,
        file=SimpleUploadedFile("a.txt", b"hello"),
    )
    advance(step, people.pid, (people.author, "submit"), (people.reviewer, "start_technical"))
    return people


@pytest.fixture
def sees(api_client, case):
    """Whether the user reads the proposal; every way in must agree."""

    def check(user):
        api_client.force_authenticate(user)
        base = f"{URL}{case.pid}/"
        listed = api_client.get(URL).data["count"] == 1
        documents = f"/api/documents/?entity_type=proposals.projectproposal&entity_id={case.pid}"
        answers = {
            listed,
            api_client.get(base).status_code == 200,
            api_client.get(f"{base}history/").status_code == 200,
            api_client.get(f"{base}appraisal/").status_code == 200,
            api_client.get(documents).data["count"] == 1,
            api_client.get(f"/api/documents/{case.document.pk}/download/").status_code == 200,
        }
        assert len(answers) == 1
        return answers.pop()

    return check


def test_only_while_it_waits_for_the_financial_review(case, step, sees):
    assert not sees(case.finance)
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    assert sees(case.finance)
    assert not sees(case.health_reviewer)
    passed = step(case.finance, case.pid, "financial_pass")
    assert passed.status_code == 200
    assert passed.data["current_state_code"] == "final_approval"
    assert not sees(case.finance)
    advance(step, case.pid, (case.approver, "final_approve"))
    assert not sees(case.finance)


def test_the_officer_changes_nothing(case, step, api_client, ministries):
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    api_client.force_authenticate(case.finance)
    base = f"{URL}{case.pid}/"
    assert api_client.get(base).data["can_edit"] is False
    assert api_client.patch(base, {"title": "x"}, format="json").status_code in (403, 404)
    assert api_client.delete(base).status_code in (403, 404)
    place = {"latitude": -8.5, "longitude": 125.5}
    assert api_client.post(f"{base}set_location/", place, format="json").status_code in (403, 404)
    document = f"/api/documents/{case.document.pk}/"
    assert api_client.patch(document, {"title": "x"}, format="json").status_code == 404
    assert api_client.delete(document).status_code == 404
    upload = {"file": SimpleUploadedFile("b.txt", b"x")}
    assert api_client.post(f"{document}versions/", upload).status_code == 404
    new = {
        "title": "Mine", "ministry": ministries["moh"].pk, "entity_id": case.pid,
        "entity_type": "proposals.projectproposal", "file": SimpleUploadedFile("c.txt", b"x"),
    }
    assert api_client.post("/api/documents/", new).status_code == 400
    assert ProjectProposal.objects.get(pk=case.pid).title == "Road"
    assert Document.objects.count() == 1


def test_the_own_ministrys_figures_do_not_change(case, step, api_client):
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    api_client.force_authenticate(case.finance)
    summary = api_client.get("/api/dashboard/summary/").data
    assert summary["counts"]["proposals"] == 0 and summary["proposals_by_state"] == []
    # ... but the task is announced.
    assert {a["key"]: a["count"] for a in summary["actions"]}["review"] == 1
    assert api_client.get(f"{URL}municipality_spending/").data["results"] == []
    api_client.force_authenticate(case.health_reviewer)
    actions = api_client.get("/api/dashboard/summary/").data["actions"]
    assert "review" not in {a["key"] for a in actions}


def test_the_officer_is_reminded(case, step):
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    Notification.objects.all().delete()
    WorkflowInstance.objects.update(updated_at=timezone.now() - timedelta(days=30))
    remind_stalled_proposals()
    reminded = set(Notification.objects.values_list("recipient__email", flat=True))
    assert "fin@test.tl" in reminded and "hrev@test.tl" not in reminded


def test_a_municipality_still_limits_the_officer(case, step, sees):
    here = Municipality.objects.create(code="dili", name="Dili")
    there = Municipality.objects.create(code="baucau", name="Baucau")
    ProjectProposal.objects.update(municipality=there)
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    case.finance.region = here
    case.finance.save()
    assert not sees(case.finance)
    ProjectProposal.objects.update(municipality=here)
    assert sees(case.finance)


def test_it_follows_the_configured_steps(case, step, sees):
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    WorkflowTransition.objects.filter(source_state__code="financial_review").update(
        required_roles=["approver"]
    )
    assert not sees(case.finance)


def asked():
    return sorted(
        Notification.objects.filter(template="proposal_review", values__state_code="financial_review"
        ).values_list("recipient__email", flat=True)
    )


def test_officers_of_every_ministry_are_told_on_arrival(
    case, make_user, step, mailoutbox
):
    case.finance.language = "pt"
    case.finance.save()
    make_user("fin2", "financial_officer")
    make_user("gone", "financial_officer", is_active=False)
    assert asked() == []
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    assert asked() == ["fin2@test.tl", "fin@test.tl"]
    note = Notification.objects.get(
        recipient=case.finance, template="proposal_review"
    )
    assert "Análise financeira" in note.message and "MPIE" in note.message
    assert note.url == "/appraisal/reviews"
    mailed = [m.to for m in mailoutbox if m.subject == note.title]
    assert mailed == [["fin@test.tl"]]
    # Leaving the financial review asks nobody again.
    advance(step, case.pid, (case.finance, "financial_pass"))
    assert len(asked()) == 2


def test_who_cannot_review_it_is_not_asked(case, make_user, step):
    here = Municipality.objects.create(code="dili", name="Dili")
    there = Municipality.objects.create(code="baucau", name="Baucau")
    ProjectProposal.objects.update(municipality=there)
    case.finance.region = here
    case.finance.save()
    case.author.roles.add(case.finance.roles.get())  # the author is an officer as well
    advance(step, case.pid, (case.reviewer, "technical_pass"))
    assert asked() == []


def test_a_second_round_asks_again(case, step):
    advance(
        step, case.pid, (case.reviewer, "technical_pass"),
        (case.finance, "request_revision_fin"), (case.author, "resubmit"),
        (case.reviewer, "start_technical"), (case.reviewer, "technical_pass"),
    )
    assert asked() == ["fin@test.tl", "fin@test.tl"]
