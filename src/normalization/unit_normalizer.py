
"""
MedTrail - Health Measurement Unit Normalization

Converts supported laboratory measurements into canonical units
while preserving original values and units.
"""

# Standard units used by MedTrail
CANONICAL_UNITS = {
    "Hemoglobin": "g/dL",
    "Fasting Glucose": "mg/dL",
    "Postprandial Glucose": "mg/dL",
    "Creatinine": "mg/dL",
    "eGFR": "mL/min/1.73 m²",
    "Blood Urea Nitrogen": "mg/dL",
    "Uric Acid": "mg/dL",

    "Total Cholesterol": "mg/dL",
    "LDL Cholesterol": "mg/dL",
    "HDL Cholesterol": "mg/dL",
    "Triglycerides": "mg/dL",
    "VLDL Cholesterol": "mg/dL",
    "Total Cholesterol HDL Ratio": "ratio",
    "LDL HDL Ratio": "ratio",

    "Total Bilirubin": "mg/dL",
    "Direct Bilirubin": "mg/dL",
    "Indirect Bilirubin": "mg/dL",
    "AST": "IU/L",
    "ALT": "IU/L",
    "Alkaline Phosphatase": "IU/L",
    "GGT": "IU/L",

    "Albumin": "g/dL",
    "Globulin": "g/dL",
    "Total Protein": "g/dL",
    "Albumin Globulin Ratio": "ratio",

    "RBC Count": "million/µL",
    "WBC Count": "cells/µL",
    "Hematocrit": "%",
    "MCV": "fL",
    "MCH": "pg",
    "MCHC": "g/dL",
    "RDW": "%",

    "Neutrophils": "%",
    "Lymphocytes": "%",
    "Monocytes": "%",
    "Eosinophils": "%",
    "Basophils": "%",

    "ESR": "mm/hr",
    "Urine pH": "pH",
    "Urine Specific Gravity": "unitless",

    "Vitamin D": "ng/mL",
    "TSH": "mIU/L",
    "Hemoglobin A1c": "%",
}


# Conversion factors:
# canonical_value = raw_value * factor
CONVERSION_FACTORS = {
    # Hemoglobin
    ("Hemoglobin", "g/dl"): 1.0,
    ("Hemoglobin", "g/l"): 0.1,

    # Glucose
    ("Fasting Glucose", "mg/dl"): 1.0,
    ("Fasting Glucose", "mmol/l"): 18.0182,
    ("Postprandial Glucose", "mg/dl"): 1.0,
    ("Postprandial Glucose", "mmol/l"): 18.0182,

    # Kidney
    ("Creatinine", "mg/dl"): 1.0,
    ("Creatinine", "umol/l"): 1 / 88.4,
    ("eGFR", "ml/min/1.73sq.m"): 1.0,
    ("Blood Urea Nitrogen", "mg/dl"): 1.0,
    ("Uric Acid", "mg/dl"): 1.0,

    # Lipids
    ("Total Cholesterol", "mg/dl"): 1.0,
    ("Total Cholesterol", "mmol/l"): 38.67,
    ("LDL Cholesterol", "mg/dl"): 1.0,
    ("LDL Cholesterol", "mmol/l"): 38.67,
    ("HDL Cholesterol", "mg/dl"): 1.0,
    ("HDL Cholesterol", "mmol/l"): 38.67,
    ("Triglycerides", "mg/dl"): 1.0,
    ("Triglycerides", "mmol/l"): 88.57,
    ("VLDL Cholesterol", "mg/dl"): 1.0,

    # Lipid ratios
    ("Total Cholesterol HDL Ratio", ""): 1.0,
    ("LDL HDL Ratio", ""): 1.0,

    # Liver
    ("Total Bilirubin", "mg/dl"): 1.0,
    ("Direct Bilirubin", "mg/dl"): 1.0,
    ("Indirect Bilirubin", "mg/dl"): 1.0,
    ("AST", "iu/l"): 1.0,
    ("ALT", "iu/l"): 1.0,
    ("Alkaline Phosphatase", "iu/l"): 1.0,
    ("GGT", "iu/l"): 1.0,

    # Proteins
    ("Albumin", "g/dl"): 1.0,
    ("Globulin", "g/dl"): 1.0,
    ("Total Protein", "g/dl"): 1.0,
    ("Albumin Globulin Ratio", ""): 1.0,

    # CBC
    ("RBC Count", "million/cu.mm"): 1.0,
    ("WBC Count", "/cu.mm"): 1.0,
    ("Hematocrit", "%"): 1.0,
    ("MCV", "fl"): 1.0,
    ("MCH", "pg"): 1.0,
    ("MCHC", "g/dl"): 1.0,
    ("RDW", "%"): 1.0,

    # Differential counts
    ("Neutrophils", "%"): 1.0,
    ("Lymphocytes", "%"): 1.0,
    ("Monocytes", "%"): 1.0,
    ("Eosinophils", "%"): 1.0,
    ("Basophils", "%"): 1.0,

    # Other
    ("ESR", "/1sthour"): 1.0,
    ("Urine pH", ""): 1.0,
    ("Urine Specific Gravity", ""): 1.0,

    # Existing supported tests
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

    unit = unit.replace("\u00b5", "u")
    unit = unit.replace("\u03bc", "u")

    # Handle common incorrectly encoded micro symbols.
    unit = unit.replace("Ã‚Âµ", "u")
    unit = unit.replace("Âµ", "u")
    unit = unit.replace("Ã®Â¼", "u")
    unit = unit.replace("Ã¢Âµ", "u")

    unit = unit.replace(" ", "")
    return unit


def normalize_unit(canonical_test, raw_value, raw_unit):
    """
    Convert a measurement into its canonical unit.

    Unitless measurements are accepted only for explicitly
    supported ratio, pH, and specific-gravity tests.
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

    if not __import__("math").isfinite(value):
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

    return {
        "canonical_value": round(value * factor,3 if canonical_test == "Urine Specific Gravity" else 2),
        "canonical_unit": CANONICAL_UNITS[canonical_test],
        "confidence": 1.0,
        "needs_review": False,
    }
