
import re
from rapidfuzz import process, fuzz


# CANONICAL TEST NAMES AND SYNONYMS

TEST_SYNONYMS = {
    "Hemoglobin": [
        "hemoglobin",
        "hb",
        "haemoglobin",
    ],

    "Fasting Glucose": [
        "fasting glucose",
        "glucose fasting",
        "glucose (fasting)",
    ],

    "Creatinine": [
        "creatinine",
    ],

    "Total Cholesterol": [
        "total cholesterol",
        "cholesterol total",
        "cholesterol, total",
        "cholesterol (total)",
    ],

    "LDL Cholesterol": [
        "ldl cholesterol",
        "ldl-c",
        "ldl cholesterol (calc)",
    ],

    "HDL Cholesterol": [
        "hdl cholesterol",
        "hdl-c",
    ],

    "Triglycerides": [
        "triglycerides",
    ],

    "Vitamin D": [
        "vitamin d",
        "vitamin d, 25-oh",
        "25-hydroxy vitamin d",
        "vitamin d (25-hydroxy)",
    ],

    "TSH": [
        "tsh",
        "thyroid stimulating hormone",
    ],

    "Hemoglobin A1c": [
        "hemoglobin a1c",
        "hba1c",
    ],
}


# NORMALIZE TEST NAME TEXT

def clean_test_name(name):
    """Normalize a test name for consistent comparison."""

    if not isinstance(name, str):
        return ""

    name = name.lower().strip()
    name = name.replace(",", " ")
    name = name.replace("-", " ")

    name = re.sub(r"[()]", " ", name)
    name = re.sub(r"\s+", " ", name)

    return name.strip()


# CREATE FLAT SYNONYM LOOKUP

def build_synonym_lookup():
    """Map normalized synonyms to canonical test names."""

    lookup = {}

    for canonical_name, synonyms in TEST_SYNONYMS.items():

        lookup[clean_test_name(canonical_name)] = canonical_name

        for synonym in synonyms:
            lookup[clean_test_name(synonym)] = canonical_name

    return lookup


SYNONYM_LOOKUP = build_synonym_lookup()


# MATCH TEST NAME

def match_test_name(test_name, auto_accept_score=90,
                    review_score=75):
    """
    Match a laboratory test name to its canonical name.

    Exact synonym matches are preferred.
    RapidFuzz handles approximate matches.

    Returns:
        canonical_test
        confidence
        needs_review
        match_type
    """

    cleaned_name = clean_test_name(test_name)

    if not cleaned_name:

        return {
            "canonical_test": None,
            "confidence": 0.0,
            "needs_review": True,
            "match_type": "unknown",
        }

    # 1. Exact synonym matching
    if cleaned_name in SYNONYM_LOOKUP:

        return {
            "canonical_test": SYNONYM_LOOKUP[cleaned_name],
            "confidence": 1.0,
            "needs_review": False,
            "match_type": "exact",
        }

    # 2. Fuzzy matching
    choices = list(SYNONYM_LOOKUP.keys())

    result = process.extractOne(
        cleaned_name,
        choices,
        scorer=fuzz.token_sort_ratio,
    )

    if result is None:

        return {
            "canonical_test": None,
            "confidence": 0.0,
            "needs_review": True,
            "match_type": "unknown",
        }

    matched_synonym, score, _ = result

    canonical_name = SYNONYM_LOOKUP[matched_synonym]

    confidence = score / 100.0

    # 3. High-confidence match
    if score >= auto_accept_score:

        return {
            "canonical_test": canonical_name,
            "confidence": confidence,
            "needs_review": False,
            "match_type": "fuzzy",
        }

    # 4. Possible match requiring review
    if score >= review_score:

        return {
            "canonical_test": canonical_name,
            "confidence": confidence,
            "needs_review": True,
            "match_type": "fuzzy",
        }

    # 5. Unknown or weak match
    return {
        "canonical_test": None,
        "confidence": confidence,
        "needs_review": True,
        "match_type": "unknown",
    }
