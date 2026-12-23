"""Small numbers of people never reach the public, nor can they be worked out."""

import random
from fractions import Fraction
from types import SimpleNamespace

import pytest

from apps.datacollection.models import IndicatorValue
from apps.indicators.models import Indicator
from apps.indicators.units import counts_people
from apps.portal.models import SystemSettings

from .small_groups import split


def indicator(unit="people", flag=False, dims=()):
    return SimpleNamespace(unit=unit, counts_people=flag, disaggregations=list(dims))


def cell(pk, value, dimension="", category="", year=2025, quarter=None):
    return SimpleNamespace(
        pk=pk, value=value, dimension=dimension, category=category,
        period_year=year, period_quarter=quarter,
    )


def groups(*numbers, total=None, dimension="municipality"):
    cells = [cell(i, n, dimension, f"c{i}") for i, n in enumerate(numbers)]
    return [cell("total", sum(numbers) if total is None else total), *cells]


def hidden(cells, limit=5):
    return {v.pk for v in split(indicator(), cells, limit)[1]}


@pytest.mark.parametrize(
    ("ind", "expected"),
    [
        (indicator("people"), True),
        (indicator("Students enrolled"), True),
        (indicator("pessoas"), True),
        (indicator("%", dims=["sex"]), False),
        (indicator("per 1,000", dims=["age"]), False),
        (indicator("USD million", dims=["sector"]), False),
        (indicator("number", dims=["disability"]), True),
        (indicator("number"), False),
        (indicator("number", flag=True), True),
        (indicator("people/year", flag=True), True),
    ],
)
def test_which_indicators_count_people(ind, expected):
    assert counts_people(ind) is expected


def test_nothing_small_nothing_hidden():
    assert hidden(groups(5, 0, 30)) == set()


def test_a_second_group_is_hidden_so_the_total_gives_nothing_away():
    assert hidden(groups(3, 40, 20)) == {0, 2}


def test_two_small_groups_whose_sum_says_too_much():
    assert hidden(groups(1, 1, 50, 20)) == {0, 1, 3}
    assert hidden(groups(4, 4, 50)) == {0, 1}


def test_a_zero_is_hidden_only_when_nothing_else_is_left():
    assert hidden(groups(3, 0, 60)) == {0, 2}
    assert hidden(groups(3, 0)) == {"total", 0, 1}


def test_a_hidden_year_or_quarter_cannot_be_subtracted():
    quarters = [cell(q, n, quarter=q) for q, n in enumerate((3, 10, 12, 9), start=1)]
    assert hidden([*quarters, cell("year", 34)]) >= {1, "year"}


def test_amounts_and_rates_are_left_alone():
    cells = groups(1, 2, 3)
    assert split(indicator("USD"), cells, 5) == (cells, [])


def _solvable(cells, gone):
    """Hidden cells that the published ones determine, when every breakdown adds
    up to its total and every four quarters to their year."""
    rows = []
    unknown = {pk: i for i, pk in enumerate(sorted(gone, key=str))}
    lines = {}
    for v in cells:
        period = (v.period_year, v.period_quarter)
        if v.dimension:
            lines.setdefault(("sum", period, v.dimension), []).append((v, 1))
        else:
            for d in {c.dimension for c in cells if c.dimension}:
                lines.setdefault(("sum", period, d), []).append((v, -1))
        lines.setdefault(("year", v.dimension, v.category), []).append(
            (v, -1 if v.period_quarter is None else 1)
        )
    for members in lines.values():
        row = [Fraction(0)] * len(unknown)
        for v, sign in members:
            if v.pk in unknown:
                row[unknown[v.pk]] += sign
        rows.append(row)
    # Gauss-Jordan: a row with one entry left determines that cell.
    pivot = 0
    for col in range(len(unknown)):
        found = next((r for r in range(pivot, len(rows)) if rows[r][col]), None)
        if found is None:
            continue
        rows[pivot], rows[found] = rows[found], rows[pivot]
        rows[pivot] = [x / rows[pivot][col] for x in rows[pivot]]
        for r in range(len(rows)):
            if r != pivot and rows[r][col]:
                factor = rows[r][col]
                rows[r] = [a - factor * b for a, b in zip(rows[r], rows[pivot], strict=True)]
        pivot += 1
    names = sorted(gone, key=str)
    return {names[row.index(1)] for row in rows if sum(1 for x in row if x) == 1}


@pytest.mark.parametrize("seed", range(300))
def test_no_small_number_can_be_calculated(seed):
    rnd = random.Random(seed)
    count = rnd.randint(2, 6)
    cells = []
    table = [[rnd.choice([0, 1, 2, 4, 7, 15, 60]) for _ in range(count)] for _ in range(4)]
    table.append([sum(col) for col in zip(*table, strict=True)])
    for quarter, row in enumerate(table, start=1):
        q = None if quarter == 5 else quarter
        cells.append(cell(f"t{quarter}", sum(row), quarter=q))
        cells += [
            cell(f"m{quarter}-{i}", n, "municipality", f"c{i}", quarter=q)
            for i, n in enumerate(row)
        ]
    gone = hidden(cells)
    values = {v.pk: v.value for v in cells}
    assert {pk for pk, n in values.items() if 0 < n < 5} <= gone
    exposed = {pk for pk in _solvable(cells, gone) if 0 < values[pk] < 5}
    assert not exposed


# --- over the public addresses --------------------------------------------------


@pytest.fixture
def published(db, ministries):
    ind = Indicator.objects.create(
        code="PWD", name="People supported", unit="people", ministry=ministries["mpie"],
        is_public=True, baseline_value=2, baseline_year=2020, target_value=100, target_year=2030,
    )
    for category, value in (("dili", 3), ("baucau", 40), ("ermera", 20)):
        IndicatorValue.objects.create(
            indicator=ind, period_year=2025, dimension="municipality", category=category,
            value=value, status="approved",
        )
    IndicatorValue.objects.create(indicator=ind, period_year=2025, value=63, status="approved")
    IndicatorValue.objects.create(indicator=ind, period_year=2026, value=4, status="approved")
    return ind


def test_public_exports_and_pages_hide_small_groups(published, api_client):
    rows = api_client.get("/api/open-data/values/").json()["rows"]
    shown = {(r["year"], r["category"]): (r["value"], r["hidden"]) for r in rows}
    assert shown[2025, "dili"] == (None, "yes") and shown[2025, "ermera"] == (None, "yes")
    assert float(shown[2025, "baucau"][0]) == 40 and shown[2026, ""] == (None, "yes")

    page = api_client.get("/api/open-data/indicators/PWD/").data
    assert [r["value"] for r in page["breakdowns"][0]["rows"]] == [40.0, None, None]
    assert (page["latest"], page["totals_hidden"]) == (63.0, True)
    assert page["baseline"] is None and page["achievement"] is None
    row = api_client.get("/api/open-data/indicators/").json()["rows"][0]
    assert row["baseline"] is None


def test_the_threshold_is_a_setting_with_a_floor(published, api_client, admin_user):
    api_client.force_authenticate(admin_user)
    url = "/api/portal/settings/"
    assert api_client.patch(url, {"small_group_threshold": 1}).status_code == 400
    assert api_client.patch(url, {"small_group_threshold": 3}).status_code == 200
    assert SystemSettings.load().small_group_threshold == 3
    rows = api_client.get("/api/open-data/values/").json()["rows"]
    assert {r["hidden"] for r in rows} == {""}


def test_a_ministry_cannot_unmark_a_published_indicator(published, api_client, me_user):
    published.counts_people = True
    published.save()
    api_client.force_authenticate(me_user)
    url = f"/api/indicators/{published.pk}/"
    assert api_client.patch(url, {"counts_people": False}, format="json").status_code == 400
