"""Indicator Management vocab (Unified Spec §8.4)."""

# Disaggregation dimensions an indicator's data can be broken down by.
DISAGGREGATION_DIMENSIONS = [
    ("sex", "Sex"),
    ("age", "Age"),
    ("municipality", "Municipality"),
    ("disability", "Disability"),
    ("sector", "Sector"),
    ("institution", "Institution"),
]

VALID_DIMENSION_CODES = {code for code, _ in DISAGGREGATION_DIMENSIONS}
