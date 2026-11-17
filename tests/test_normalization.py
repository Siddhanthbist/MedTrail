
from src.normalization.name_matcher import match_test_name
from src.normalization.unit_normalizer import normalize_unit

def test_exact_hemoglobin_match():
    result = match_test_name("Hemoglobin")
    assert result["canonical_test"] == "Hemoglobin"
    assert result["needs_review"] is False


def test_hemoglobin_synonym():
    result = match_test_name("Hb")
    assert result["canonical_test"] == "Hemoglobin"


def test_fasting_glucose_synonym():
    result = match_test_name("Glucose (fasting)")
    assert result["canonical_test"] == "Fasting Glucose"


def test_ldl_synonym():
    result = match_test_name("LDL-C")
    assert result["canonical_test"] == "LDL Cholesterol"


def test_total_cholesterol_synonym():
    result = match_test_name("Cholesterol, Total")
    assert result["canonical_test"] == "Total Cholesterol"


def test_unknown_test_requires_review():
    result = match_test_name("Unknown Laboratory Test")
    assert result["needs_review"] is True

def test_hemoglobin_conversion():
    result = normalize_unit("Hemoglobin", 128, "g/L")
    assert result["canonical_value"] == 12.8
    assert result["canonical_unit"] == "g/dL"


def test_glucose_conversion():
    result = normalize_unit("Fasting Glucose", 5.4, "mmol/L")
    assert result["canonical_value"] == 97.3
    assert result["canonical_unit"] == "mg/dL"


def test_creatinine_conversion():
    result = normalize_unit("Creatinine", 82, "µmol/L")
    assert result["canonical_value"] == 0.93


def test_cholesterol_conversion():
    result = normalize_unit("Total Cholesterol", 5.3, "mmol/L")
    assert result["canonical_value"] == 204.95


def test_vitamin_d_conversion():
    result = normalize_unit("Vitamin D", 58, "nmol/L")
    assert result["canonical_value"] == 23.2
    assert result["canonical_unit"] == "ng/mL"


def test_unknown_unit_requires_review():
    result = normalize_unit("Hemoglobin", 128, "unknown")
    assert result["needs_review"] is True