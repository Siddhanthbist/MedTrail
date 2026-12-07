
import re
from rapidfuzz import process, fuzz


# CANONICAL TEST NAMES AND VERIFIED SYNONYMS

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
        "plasma glucose fasting",
        "plasma glucose fasting hexokinase",
    ],

    "Creatinine": [
        "creatinine",
        "serum creatinine",
        "serum creatinine modified jaffe",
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
        "ldl cholesterol calc",
    ],

    "HDL Cholesterol": [
        "hdl cholesterol",
        "hdl-c",
    ],

    "Triglycerides": [
        "triglycerides",
        "triglyceride",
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
        "serum tsh",
    ],

    "Hemoglobin A1c": [
        "hemoglobin a1c",
        "hba1c",
        "glycosylated hemoglobin",
        "haemoglobin a1c",
    ],
}


# REMOVE NON-IDENTIFYING LABORATORY METHOD DESCRIPTIONS

def clean_test_name(name):
    """Normalize test names and remove common method annotations."""

    if not isinstance(name, str):
        return ""

    name = name.lower().strip()

    # Remove known laboratory method descriptions.
    method_patterns = [
        r"\(hexokinase\)",
        r"\(clia\)",
        r"\(enzymatic\)",
        r"\(calculated\)",
        r"\(photometric method\)",
        r"\(mod\.?\s*jaffe\)",
        r"\(chod/pod\)",
        r"\(glycosylated hemoglobin\)",
    ]

    for pattern in method_patterns:
        name = re.sub(pattern, " ", name, flags=re.IGNORECASE)

    name = name.replace(",", " ")
    name = name.replace("-", " ")
    name = re.sub(r"[()]", " ", name)
    name = re.sub(r"\s+", " ", name)

    return name.strip()


# CREATE FLAT SYNONYM LOOKUP

def build_synonym_lookup():
    lookup = {}

    for canonical_name, synonyms in TEST_SYNONYMS.items():
        lookup[clean_test_name(canonical_name)] = canonical_name

        for synonym in synonyms:
            lookup[clean_test_name(synonym)] = canonical_name

    return lookup


SYNONYM_LOOKUP = build_synonym_lookup()


# MATCH TEST NAME

def match_test_name(test_name, auto_accept_score=90, review_score=75):
    """
    Match a laboratory test name to a canonical name.

    Exact matches are preferred.
    Fuzzy matching is restricted to avoid dangerous substitutions.

    Returns canonical_test, confidence, needs_review and match_type.
    """

    cleaned_name = clean_test_name(test_name)

    unknown_result = {
        "canonical_test": None,
        "confidence": 0.0,
        "needs_review": True,
        "match_type": "unknown",
    }

    if not cleaned_name:
        return unknown_result.copy()

    # Identify important test categories that must never be confused.
    tokens = set(cleaned_name.split())

    if "vldl" in tokens:
        return unknown_result.copy()

    if "ldl" in tokens and "hdl" in tokens:
        return unknown_result.copy()

    # Postprandial glucose is not fasting glucose.
    if any(term in cleaned_name for term in [
        "post prandial", "postprandial", "pp glucose"
    ]):
        return unknown_result.copy()

    # Remove common specimen prefixes.
    for prefix in ("plasma ", "serum ", "blood "):
        if cleaned_name.startswith(prefix):
            cleaned_name = cleaned_name[len(prefix):]
            break

    # Exact synonym matching.
    if cleaned_name in SYNONYM_LOOKUP:
        return {
            "canonical_test": SYNONYM_LOOKUP[cleaned_name],
            "confidence": 1.0,
            "needs_review": False,
            "match_type": "exact",
        }

    # Fuzzy matching.
    choices = list(SYNONYM_LOOKUP.keys())

    result = process.extractOne(
        cleaned_name,
        choices,
        scorer=fuzz.token_sort_ratio,
    )

    if result is None:
        return unknown_result.copy()

    matched_synonym, score, _ = result
    canonical_name = SYNONYM_LOOKUP[matched_synonym]

    confidence = score / 100.0

    # Require review for fuzzy matches, even when confidence is high.
    if score >= review_score:
        return {
            "canonical_test": canonical_name,
            "confidence": confidence,
            "needs_review": True,
            "match_type": "fuzzy",
        }

    return {
        "canonical_test": None,
        "confidence": confidence,
        "needs_review": True,
        "match_type": "unknown",
    }
