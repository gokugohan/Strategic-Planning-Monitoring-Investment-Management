"""Exported reports are written in the language of the person's account."""

import re
from pathlib import Path

import pytest

from apps.indicators.constants import DISAGGREGATION_DIMENSIONS
from apps.indicators.disaggregation import category_choices
from apps.indicators.models import Direction, Frequency, Indicator
from apps.planning.models import Framework, PlanStatus
from apps.reporting import references, sheets
from apps.reporting.compare import RESULTS
from apps.reporting.reports import REPORTS
from apps.reporting.words import WORDS, say, speak


@pytest.mark.django_db
def test_list_of_reports_is_in_the_language_of_the_account(api_client, planner_user):
    planner_user.language = "pt"
    planner_user.save()
    api_client.force_authenticate(planner_user)
    first = api_client.get("/api/reports/").json()[0]
    assert first["name"] == "Progresso dos indicadores"
    assert "Indicador" in first["columns"]


@pytest.mark.django_db
def test_every_fixed_text_has_its_words():
    needed = {
        *(text for r in REPORTS.values() for text in (r.name, r.description, *r.column_labels)),
        *(label for choices in (Direction, Frequency, Framework, PlanStatus) for label in choices.labels),
        *(code for code, _ in DISAGGREGATION_DIMENSIONS),
        *(label for d in ("sex", "disability") for _, label in category_choices(d)),
        *RESULTS.values(),
        *(references.TITLE, references.NOTE, *references.HEADINGS, *references.STATUS.values()),
        *(
            text
            for file in Path(sheets.__file__).parent.glob("*.py")
            if not file.name.startswith("test_")
            for text in re.findall(r'say\("([^"]+)"', file.read_text(encoding="utf-8"))
        ),
    }
    assert needed - set(WORDS) == set()
    for english, others in WORDS.items():
        fields = {frozenset(re.findall(r"{\w+}", text)) for text in (english, *others)}
        assert len(fields) == 1, english


def test_unknown_words_stay_as_they_are():
    speak("pt")
    assert say("Ministry") == "Ministério"
    assert say("Maternal health") == "Maternal health"
    speak("")
    assert say("Ministry") == "Ministry"


@pytest.mark.django_db
def test_report_follows_the_account_language(api_client, planner_user):
    Indicator.objects.create(code="i", name="Indicator 1", unit="%", ministry=planner_user.ministry)
    planner_user.language = "tet"
    planner_user.save()
    api_client.force_authenticate(planner_user)
    csv = api_client.get("/api/reports/indicators-progress/export/?fmt=csv").content.decode()
    assert csv.splitlines()[0].startswith("\ufeffKódigu,Indikadór,Ministériu")
    assert "Indicator 1" in csv
    for url in ("indicators-progress/export/?fmt=pdf", "indicator-sheets/"):
        assert api_client.get(f"/api/reports/{url}").content.startswith(b"%PDF")
    # Data for other systems keeps its fixed names.
    data = api_client.get("/api/reports/indicators-progress/export/?fmt=json").json()
    assert data["rows"][0]["code"] == "i"
