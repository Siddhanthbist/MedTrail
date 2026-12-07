
import re
from rapidfuzz import process, fuzz


# CANONICAL TEST NAMES AND VERIFIED SYNONYMS

TEST_SYNONYMS = {
    # Blood and glucose
    "Hemoglobin": [
        "hemoglobin", "hb", "haemoglobin",
        "haemoglobin photometric method",
    ],
    "Fasting Glucose": [
        "fasting glucose", "glucose fasting", "glucose fasting hexokinase",
        "plasma glucose fasting", "plasma glucose fasting hexokinase",
    ],
    "Postprandial Glucose": [
        "postprandial glucose", "post prandial glucose",
        "glucose pp", "plasma glucose pp",
        "plasma glucose pp hexokinase",
    ],
    "Hemoglobin A1c": [
        "hemoglobin a1c", "hba1c", "glycosylated hemoglobin",
        "haemoglobin a1c", "hba1c glycosylated hemoglobin",
    ],

    # Kidney
    "Creatinine": [
        "creatinine", "serum creatinine",
        "serum creatinine modified jaffe",
    ],
    "eGFR": [
        "egfr", "estimated glomerular filtration rate",
        "egfr calculated",
    ],
    "Blood Urea Nitrogen": [
        "blood urea nitrogen", "bun",
        "blood urea nitrogen calculated",
    ],
    "Uric Acid": [
        "uric acid", "serum uric acid",
        "serum uric acid uricase",
    ],

    # Liver
    "Total Bilirubin": [
        "total bilirubin", "bilirubin total",
        "bilirubin total diazo",
    ],
    "Direct Bilirubin": [
        "direct bilirubin", "bilirubin direct",
        "bilirubin direct diazo",
    ],
    "Indirect Bilirubin": [
        "indirect bilirubin", "bilirubin indirect",
        "bilirubin indirect calculated",
    ],
    "AST": [
        "ast", "sgot", "sgot ast",
        "sgot ast without p5p ifcc",
    ],
    "ALT": [
        "alt", "sgpt", "sgpt alt",
        "sgpt alt without p5p ifcc",
    ],
    "Alkaline Phosphatase": [
        "alkaline phosphatase", "alp",
        "alp p npp amp buffer ifcc",
    ],
    "GGT": [
        "ggt", "gamma glutamyl transferase",
        "serum ggt", "ggt gcna ifcc",
        "serum ggt gcna ifcc",
    ],

    # Lipids
    "Total Cholesterol": [
        "total cholesterol", "cholesterol total",
        "cholesterol total chod pod",
    ],
    "LDL Cholesterol": [
        "ldl cholesterol", "ldl c", "ldl cholesterol calc",
    ],
    "HDL Cholesterol": [
        "hdl cholesterol", "hdl c",
    ],
    "Triglycerides": [
        "triglyceride", "triglycerides",
        "triglycerides gpo pod",
    ],
    "VLDL Cholesterol": [
        "vldl", "vldl cholesterol",
        "vldl cholesterol calculated",
    ],
    "Total Cholesterol HDL Ratio": [
        "total cholesterol hdl ratio",
        "t chol hdl chol ratio",
        "t chol hdl chol ratio calculated",
        "cholesterol hdl ratio",
    ],
    "LDL HDL Ratio": [
        "ldl hdl ratio",
        "ldl chol hdl chol ratio",
        "ldl chol hdl chol ratio calculated",
    ],

    # Proteins
    "Albumin": [
        "albumin", "serum albumin",
        "serum albumin bcg dye",
    ],
    "Globulin": [
        "globulin", "serum globulin",
        "serum globulin calculated",
    ],
    "Total Protein": [
        "total protein", "total protein modified biuret",
    ],
    "Albumin Globulin Ratio": [
        "albumin globulin ratio", "a g ratio",
        "alb glob a g ratio",
        "alb glob a g ratio calculated",
    ],

    # Complete blood count
    "RBC Count": [
        "rbc", "rbc count",
        "rbc count electrical impedance",
    ],
    "WBC Count": [
        "wbc", "wbc count", "total leukocyte count",
        "wbc count tc coulter principle",
    ],
    "Hematocrit": [
        "hematocrit", "haematocrit",
        "haematocrit calculated",
    ],
    "MCV": ["mcv", "mean corpuscular volume", "mcv calculated"],
    "MCH": ["mch", "mean corpuscular hemoglobin", "mch calculated"],
    "MCHC": ["mchc", "mean corpuscular hemoglobin concentration",
             "mchc calculated"],
    "RDW": ["rdw", "rdw cv", "rdw cv calculated"],
    "Neutrophils": ["neutrophils", "neutrophil"],
    "Lymphocytes": ["lymphocytes", "lymphocyte"],
    "Monocytes": ["monocytes", "monocyte"],
    "Eosinophils": ["eosinophils", "eosinophil"],
    "Basophils": ["basophils", "basophil"],

    # Other
    "ESR": ["esr", "erythrocyte sedimentation rate", "esr westergren"],
    "Urine pH": ["urine ph", "reaction ph"],
    "Urine Specific Gravity": [
        "specific gravity", "urine specific gravity",
        "specific gravity ionic concentration",
    ],
    "TSH": [
        "tsh", "thyroid stimulating hormone", "serum tsh",
    ],

    # Existing catalog item retained
    "Vitamin D": [
        "vitamin d", "vitamin d 25 oh",
        "25 hydroxy vitamin d", "vitamin d 25 hydroxy",
    ],
}


# REMOVE KNOWN LABORATORY METHOD ANNOTATIONS

METHOD_PATTERNS = [
    r"\(hexokinase\)",
    r"\(clia\)",
    r"\(enzymatic\)",
    r"\(calculated\)",
    r"\(photometric method\)",
    r"\(mod\.?\s*jaffe\)",
    r"\(chod/pod\)",
    r"\(glycosylated hemoglobin\)",
    r"\(electrical impedance\)",
    r"\(without p5p\s*,?\s*ifcc\)",
    r"\(p-npp\s*,?\s*amp buffer-ifcc\)",
    r"\(diazo\)",
    r"\(uricase\)",
    r"\(gcna\s*-?\s*ifcc\)",
    r"\(westergren\)",
    r"\(ionic concentration\)",
    r"\(strip double indicator\)",
    r"\(bcg-dye\)",
    r"\(mod\.?\s*biuret\)",
    r"\(tc\)\s*\(coulter principle\)",
]


def clean_test_name(name):
    """Normalize test labels while preserving clinically meaningful terms."""

    if not isinstance(name, str):
        return ""

    name = name.lower().strip()

    for pattern in METHOD_PATTERNS:
        name = re.sub(pattern, " ", name, flags=re.IGNORECASE)

    # Remove footnote markers.
    name = re.sub(r"\*+", " ", name)

    # Normalize punctuation and separators.
    name = re.sub(r"[^a-z0-9]+", " ", name)

    return re.sub(r"\s+", " ", name).strip()


# BUILD FLAT SYNONYM LOOKUP

def build_synonym_lookup():
    lookup = {}

    for canonical_name, synonyms in TEST_SYNONYMS.items():
        all_names = [canonical_name] + synonyms

        for synonym in all_names:
            cleaned = clean_test_name(synonym)

            if cleaned in lookup and lookup[cleaned] != canonical_name:
                raise ValueError(
                    f"Duplicate synonym '{cleaned}' maps to "
                    f"both '{lookup[cleaned]}' and '{canonical_name}'"
                )

            lookup[cleaned] = canonical_name

    return lookup


SYNONYM_LOOKUP = build_synonym_lookup()


# MATCH TEST NAME

def match_test_name(test_name, auto_accept_score=90, review_score=75):
    """
    Match a laboratory test to its canonical name.

    Exact verified aliases are automatically accepted.
    Fuzzy matches are returned for manual review.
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

    # Exact match first. This permits explicitly defined VLDL,
    # postprandial glucose, and lipid-ratio categories.
    if cleaned_name in SYNONYM_LOOKUP:
        return {
            "canonical_test": SYNONYM_LOOKUP[cleaned_name],
            "confidence": 1.0,
            "needs_review": False,
            "match_type": "exact",
        }

    # Protect against unsafe fuzzy substitutions.
    tokens = set(cleaned_name.split())

    if "vldl" in tokens:
        return unknown_result.copy()

    if "ldl" in tokens and "hdl" in tokens:
        return unknown_result.copy()

    if any(term in cleaned_name for term in [
        "post prandial", "postprandial",
    ]):
        return unknown_result.copy()

    # Remove specimen prefixes before fuzzy matching.
    for prefix in ("plasma ", "serum ", "blood "):
        if cleaned_name.startswith(prefix):
            cleaned_name = cleaned_name[len(prefix):]
            break

    result = process.extractOne(
        cleaned_name,
        list(SYNONYM_LOOKUP.keys()),
        scorer=fuzz.token_sort_ratio,
    )

    if result is None:
        return unknown_result.copy()

    matched_synonym, score, _ = result
    confidence = score / 100.0

    if score >= review_score:
        return {
            "canonical_test": SYNONYM_LOOKUP[matched_synonym],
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
