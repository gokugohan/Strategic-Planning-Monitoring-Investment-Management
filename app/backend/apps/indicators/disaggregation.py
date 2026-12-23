"""Categories of the disaggregation dimensions that have a fixed list.

Sex, disability and municipality are compared across indicators (cross-cutting
dashboard), so their categories must be spelled one way. Other dimensions
(age, sector, institution) differ per indicator and stay free text.
"""

import re
import unicodedata

from apps.organization.models import Municipality

FIXED_CATEGORIES = {
    "sex": [("female", "Female"), ("male", "Male")],
    "disability": [
        ("with_disability", "With disability"),
        ("without_disability", "Without disability"),
    ],
}


def category_choices(dimension: str) -> list[tuple[str, str]] | None:
    """(code, label) pairs, or None when the dimension accepts free text."""
    if dimension == "municipality":
        return list(Municipality.objects.values_list("code", "name"))
    return FIXED_CATEGORIES.get(dimension)


def _key(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return re.sub(r"[\s_-]+", " ", plain).strip().casefold()


def match_category(choices, text: str) -> str | None:
    """The code whose code or label equals ``text``, ignoring case, accents,
    spaces, hyphens and underscores; None when there is none."""
    wanted = _key(text)
    return next((code for code, label in choices if wanted in (_key(code), _key(label))), None)
