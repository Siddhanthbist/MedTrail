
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


def test_real_pdf_tsh_method():
    result = match_test_name("Serum TSH (CLIA)")
    assert result["canonical_test"] == "TSH"


def test_real_pdf_creatinine_method():
    result = match_test_name("SERUM CREATININE (mod.Jaffe)")
    assert result["canonical_test"] == "Creatinine"


def test_real_pdf_total_cholesterol_method():
    result = match_test_name("TOTAL CHOLESTEROL (CHOD/POD)")
    assert result["canonical_test"] == "Total Cholesterol"


def test_real_pdf_haemoglobin():
    result = match_test_name("Haemoglobin (Photometric method)")
    assert result["canonical_test"] == "Hemoglobin"


def test_tsh_conversion_from_micro_units():
    result = normalize_unit("TSH", 2.68, "µIU/mL")

    assert result["canonical_value"] == 2.68
    assert result["canonical_unit"] == "mIU/L"
    assert result["needs_review"] is False

def test_vldl_must_not_match_ldl():
    result = match_test_name("VLDL - Cholesterol (Calculated)")

    assert result["canonical_test"] == "VLDL Cholesterol"
    assert result["canonical_test"] != "LDL Cholesterol"
    assert result["needs_review"] is False
    assert result["match_type"] == "exact"


def test_postprandial_glucose_must_not_match_fasting():
    result = match_test_name("Plasma GLUCOSE - PP (Hexokinase)")

    assert result["canonical_test"] == "Postprandial Glucose"
    assert result["canonical_test"] != "Fasting Glucose"
    assert result["needs_review"] is False
    assert result["match_type"] == "exact"

def test_egfr_unit_normalization():
    result = normalize_unit("eGFR", 112.1, "ml/min/1.73sq.m")
    assert result["canonical_value"] == 112.1
    assert result["needs_review"] is False


def test_bilirubin_unit_normalization():
    result = normalize_unit("Direct Bilirubin", 0.46, "mg/dl")
    assert result["canonical_value"] == 0.46
    assert result["canonical_unit"] == "mg/dL"
    assert result["needs_review"] is False


def test_rbc_unit_normalization():
    result = normalize_unit("RBC Count", 4.94, "million/cu.mm")
    assert result["canonical_value"] == 4.94
    assert result["needs_review"] is False


def test_wbc_unit_normalization():
    result = normalize_unit("WBC Count", 5500, "/cu.mm")
    assert result["canonical_value"] == 5500
    assert result["needs_review"] is False


def test_esr_unit_normalization():
    result = normalize_unit("ESR", 2.0, "/1sthour")
    assert result["canonical_value"] == 2.0
    assert result["needs_review"] is False


def test_unitless_lipid_ratio():
    result = normalize_unit("LDL HDL Ratio", 2.0, None)
    assert result["canonical_value"] == 2.0
    assert result["needs_review"] is False


def test_unitless_urine_ph():
    result = normalize_unit("Urine pH", 7.5, None)
    assert result["canonical_value"] == 7.5
    assert result["needs_review"] is False


def test_missing_required_unit_requires_review():
    result = normalize_unit("Hemoglobin", 14.3, None)
    assert result["needs_review"] is True

def test_specific_gravity_preserves_precision():
    result = normalize_unit("Urine Specific Gravity", 1.005, None)

    assert result["canonical_value"] == 1.005
    assert result["canonical_unit"] == "unitless"
    assert result["needs_review"] is False