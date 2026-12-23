"""Limits shared by the serializers, given to them as ``extra_kwargs``."""

from decimal import Decimal


def _between(low, high):
    wrong = "Enter a year with four digits."
    return {
        "min_value": low,
        "max_value": high,
        "error_messages": {"min_value": wrong, "max_value": wrong},
    }


ZERO_OR_MORE = {
    "min_value": Decimal("0"),
    "error_messages": {"min_value": "The amount cannot be negative."},
}
POSITIVE_AMOUNT = {
    "min_value": Decimal("0.01"),
    "error_messages": {"min_value": "The amount must be more than zero."},
}
FISCAL_YEAR = _between(2000, 2100)
# Baselines and results can be older than the system.
TARGET_YEAR = _between(1990, 2100)
