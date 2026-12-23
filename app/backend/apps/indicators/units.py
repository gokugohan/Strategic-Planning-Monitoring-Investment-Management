"""What an indicator's figures are: shares and rates, amounts, or people."""

import re

RATE = re.compile(r"%|\bper\b|\bpercent|\brat(e|io)\b|\bindex\b|\bscore\b|/", re.IGNORECASE)
PEOPLE = re.compile(
    r"\b(people|persons?|child(ren)?|wom[ae]n|m[ae]n|girls?|boys?|pupils?|students?|teachers?"
    r"|patients?|workers?|farmers?|trainees?|participants?|graduates?|users?|members?"
    r"|beneficiar(y|ies)|births?|deaths?|cases?|jobs?"
    r"|pessoas?|crianças?|mulher(es)?|homens?|alun[oa]s?|estudantes?|doentes?|utentes?"
    r"|beneficiári[oa]s?|trabalhador(es)?|nascimentos?|mortes?|óbitos?|casos?"
    r"|ema|labarik|feto|mane|alunu|pasiente|benefisiáriu|traballadór)\b",
    re.IGNORECASE,
)
# Only people have these.
PERSONAL_DIMENSIONS = {"sex", "age", "disability"}


def is_rate(indicator) -> bool:
    """Whether groups can be compared with the national figure and target.

    A share or rate can. A count or an amount cannot: a municipality always has
    fewer pupils than the country, which says nothing about being behind.
    """
    return bool(RATE.search(indicator.unit))


def counts_people(indicator) -> bool:
    """Whether the figures are numbers of people, so that a small one can point
    to a person. Marked on the indicator, or clear from its unit or breakdowns."""
    if indicator.counts_people:
        return True
    return not is_rate(indicator) and bool(
        PEOPLE.search(indicator.unit)
        or PERSONAL_DIMENSIONS & set(indicator.disaggregations or [])
    )
