
import pytest

from src.analytics.reference_interpreter import (
    parse_reference_range,
    interpret_measurement,
)


@pytest.mark.parametrize(
    "text, low, high, low_inclusive, high_inclusive",
    [
        ("0.6-1.1", 0.6, 1.1, True, True),
        ("70-99", 70, 99, True, True),
        ("<50", None, 50, False, False),
        ("<=50", None, 50, False, True),
        ("≤50", None, 50, False, True),
        (">40", 40, None, False, False),
        (">=40", 40, None, True, False),
        ("≥40", 40, None, True, False),
        ("-2.5--0.5", -2.5, -0.5, True, True),
    ],
)
def test_parse_reference_range(
    text, low, high, low_inclusive, high_inclusive
):
    result = parse_reference_range(text)

    assert result.valid is True
    assert result.low == low
    assert result.high == high
    assert result.low_inclusive == low_inclusive
    assert result.high_inclusive == high_inclusive


@pytest.mark.parametrize(
    "text",
    [None, "", "not a range", "1.5-0.5", "<", ">"],
)
def test_invalid_reference_range(text):
    result = parse_reference_range(text)
    assert result.valid is False


def test_normal_measurement():
    reference = parse_reference_range("70-99")

    result = interpret_measurement(
        85, reference, "mg/dL", "mg/dL"
    )

    assert result == "Normal"


def test_low_measurement():
    reference = parse_reference_range("70-99")

    result = interpret_measurement(
        60, reference, "mg/dL", "mg/dL"
    )

    assert result == "Low"


def test_high_measurement():
    reference = parse_reference_range("70-99")

    result = interpret_measurement(
        110, reference, "mg/dL", "mg/dL"
    )

    assert result == "High"


def test_exclusive_upper_boundary():
    reference = parse_reference_range("<50")

    assert interpret_measurement(
        50, reference, "mg/dL", "mg/dL"
    ) == "High"


def test_inclusive_upper_boundary():
    reference = parse_reference_range("<=50")

    assert interpret_measurement(
        50, reference, "mg/dL", "mg/dL"
    ) == "Normal"


def test_exclusive_lower_boundary():
    reference = parse_reference_range(">40")

    assert interpret_measurement(
        40, reference, "mg/dL", "mg/dL"
    ) == "Low"


def test_inclusive_lower_boundary():
    reference = parse_reference_range(">=40")

    assert interpret_measurement(
        40, reference, "mg/dL", "mg/dL"
    ) == "Normal"


def test_missing_unit_requires_review():
    reference = parse_reference_range("70-99")

    assert interpret_measurement(
        85, reference, "mg/dL", None
    ) == "Needs Review"


def test_mismatched_units_require_review():
    reference = parse_reference_range("70-99")

    assert interpret_measurement(
        85, reference, "mmol/L", "mg/dL"
    ) == "Needs Review"


def test_missing_value_requires_review():
    reference = parse_reference_range("70-99")

    assert interpret_measurement(
        None, reference, "mg/dL", "mg/dL"
    ) == "Needs Review"
