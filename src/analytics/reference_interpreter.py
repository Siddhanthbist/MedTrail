
"""Reference-range parsing and measurement interpretation.

This module is independent of the existing PDF ingestion pipeline.
It preserves inclusive and exclusive range boundaries.
"""

from dataclasses import dataclass
import math
import re
from typing import Optional


@dataclass(frozen=True)
class ReferenceRange:
    low: Optional[float]
    high: Optional[float]
    low_inclusive: bool
    high_inclusive: bool
    valid: bool = True



def parse_reference_range(text: Optional[str]) -> ReferenceRange:
    """Parse numeric laboratory reference ranges."""

    if text is None or not str(text).strip():
        return ReferenceRange(None, None, False, False, False)

    text = str(text).strip()
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = text.replace(" ", "")

    number = r"[-+]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)"

    # Closed interval: 0.6-1.1 or 150,000-200,000
    match = re.fullmatch(
        rf"({number})-({number})", text
    )
    if match:
        low, high = (
            float(value.replace(",", ""))
            for value in match.groups()
        )

        if not all(math.isfinite(x) for x in (low, high)):
            return ReferenceRange(None, None, False, False, False)

        if low > high:
            return ReferenceRange(None, None, False, False, False)

        return ReferenceRange(low, high, True, True)

    # Upper boundary: <50, <=50, <0.5
    match = re.fullmatch(rf"(<=|<|≤)({number})", text)
    if match:
        operator, value = match.groups()
        value = float(value.replace(",", ""))

        if not math.isfinite(value):
            return ReferenceRange(None, None, False, False, False)

        return ReferenceRange(
            None, value, False, operator in ("<=", "≤")
        )

    # Lower boundary: >40, >=40, >0.5
    match = re.fullmatch(rf"(>=|>|≥)({number})", text)
    if match:
        operator, value = match.groups()
        value = float(value.replace(",", ""))

        if not math.isfinite(value):
            return ReferenceRange(None, None, False, False, False)

        return ReferenceRange(
            value, None, operator in (">=", "≥"), False
        )

    return ReferenceRange(None, None, False, False, False)


def interpret_measurement(
    value: Optional[float],
    reference_range: ReferenceRange,
    measurement_unit: Optional[str] = None,
    reference_unit: Optional[str] = None,
) -> str:
    """Classify a measurement against a verified reference range."""

    if value is None or not reference_range.valid:
        return "Needs Review"

    try:
        value = float(value)
    except (TypeError, ValueError):
        return "Needs Review"

    if not math.isfinite(value):
        return "Needs Review"

    # Never compare incompatible or unspecified units.
    if not measurement_unit or not reference_unit:
        return "Needs Review"

    if measurement_unit.strip().casefold() != reference_unit.strip().casefold():
        return "Needs Review"

    low = reference_range.low
    high = reference_range.high

    if low is not None:
        if value < low or (value == low and not reference_range.low_inclusive):
            return "Low"

    if high is not None:
        if value > high or (value == high and not reference_range.high_inclusive):
            return "High"

    return "Normal"
