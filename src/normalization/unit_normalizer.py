"""
MedTrail - Health Measurement Unit Normalization

Converts supported laboratory measurements into standard units
while preserving the original value and unit.
"""


# Standard units used by MedTrail
CANONICAL_UNITS = {
    "Hemoglobin": "g/dL",
    "Fasting Glucose": "mg/dL",
    "Creatinine": "mg/dL",
    "Total Cholesterol": "mg/dL",
    "LDL Cholesterol": "mg/dL",
    "HDL Cholesterol": "mg/dL",
    "Triglycerides": "mg/dL",
    "Vitamin D": "ng/mL",
    "TSH": "mIU/L",
    "Hemoglobin A1c": "%",
}


# Conversion factors:
# canonical_value = raw_value * factor
CONVERSION_FACTORS = {
    ("Hemoglobin", "g/dl"): 1.0,
    ("Hemoglobin", "g/l"): 0.1,

    ("Fasting Glucose", "mg/dl"): 1.0,
    ("Fasting Glucose", "mmol/l"): 18.0182,

    ("Creatinine", "mg/dl"): 1.0,
    ("Creatinine", "umol/l"): 1 / 88.4,

    ("Total Cholesterol", "mg/dl"): 1.0,
    ("Total Cholesterol", "mmol/l"): 38.67,

    ("LDL Cholesterol", "mg/dl"): 1.0,
    ("LDL Cholesterol", "mmol/l"): 38.67,

    ("HDL Cholesterol", "mg/dl"): 1.0,
    ("HDL Cholesterol", "mmol/l"): 38.67,

    ("Triglycerides", "mg/dl"): 1.0,
    ("Triglycerides", "mmol/l"): 88.57,

    ("Vitamin D", "ng/ml"): 1.0,
    ("Vitamin D", "nmol/l"): 0.4,

    ("TSH", "miu/l"): 1.0,
    ("TSH", "uiu/ml"): 1.0,

    ("Hemoglobin A1c", "%"): 1.0,
}


def clean_unit(unit):
    """Normalize unit spelling for conversion lookup."""

    if not isinstance(unit, str):
        return ""

    unit = unit.strip().lower()

    # Normalize micro symbols using Unicode escape sequences.
    unit = unit.replace("\u00b5", "u")
    unit = unit.replace("\u03bc", "u")

    # Handle incorrectly encoded micro symbols.
    unit = unit.replace("î¼", "u").replace("âµ", "u")

    unit = unit.replace(" ", "")

    return unit


def normalize_unit(canonical_test, raw_value, raw_unit):
    """
    Convert a measurement into its canonical unit.

    Parameters:
        canonical_test: Standardized test name.
        raw_value: Original numerical measurement.
        raw_unit: Original laboratory unit.

    Returns:
        Dictionary containing canonical_value,
        canonical_unit, confidence, and needs_review.
    """

    if canonical_test not in CANONICAL_UNITS:
        return {
            "canonical_value": None,
            "canonical_unit": None,
            "confidence": 0.0,
            "needs_review": True,
        }

    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        return {
            "canonical_value": None,
            "canonical_unit": CANONICAL_UNITS[canonical_test],
            "confidence": 0.0,
            "needs_review": True,
        }

    unit = clean_unit(raw_unit)

    factor = CONVERSION_FACTORS.get((canonical_test, unit))

    if factor is None:
        return {
            "canonical_value": None,
            "canonical_unit": CANONICAL_UNITS[canonical_test],
            "confidence": 0.0,
            "needs_review": True,
        }

    canonical_value = value * factor

    return {
        "canonical_value": round(canonical_value, 2),
        "canonical_unit": CANONICAL_UNITS[canonical_test],
        "confidence": 1.0,
        "needs_review": False,
    }
