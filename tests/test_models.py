import pytest

from src.database.measurement import DB_COLUMNS, Measurement
from src.database.patient import Patient
from src.database.report import Report


def test_patient_basic_and_roundtrip():
    p = Patient(display_name="  Jordan Sample ", sex="F")
    assert p.display_name == "Jordan Sample"
    assert p.patient_id is None
    assert Patient.from_dict(p.to_dict()) == p


def test_patient_requires_name():
    with pytest.raises(ValueError):
        Patient(display_name="   ")


def test_report_defaults_and_roundtrip():
    r = Report(patient_id=1, source_file="lab_a_2021.pdf", lab_name="Lab A",
               report_date="2021-03-04", page_count=1, is_synthetic=1)
    assert r.is_synthetic is True
    assert r.report_id is None and r.ingested_at is None
    assert Report.from_dict(r.to_dict()) == r


def test_report_requires_source_file():
    with pytest.raises(ValueError):
        Report(patient_id=1, source_file="")


def test_measurement_preserves_raw_and_canonical():
    m = Measurement(raw_test_name="Hb", raw_value=128, raw_unit="g/L",
                    canonical_test="Hemoglobin", canonical_value=12.8,
                    canonical_unit="g/dL", confidence=1.0)
    assert m.raw_value == "128"
    assert m.raw_test_name == "Hb" and m.canonical_value == 12.8
    assert m.needs_review is False


def test_measurement_db_dict_excludes_join_fields():
    m = Measurement(raw_test_name="Hb", patient_id=3, source_file="x.pdf",
                    report_date="2021-01-01", lab_name="Lab A", report_id=2)
    d = m.to_db_dict()
    assert tuple(d) == DB_COLUMNS
    for k in ("patient_id", "source_file", "report_date", "lab_name"):
        assert k not in d
        assert k in m.to_dict()


def test_measurement_validation():
    with pytest.raises(ValueError):
        Measurement(raw_test_name="")
    with pytest.raises(ValueError):
        Measurement(raw_test_name="Hb", confidence=1.5)


def test_measurement_from_dict_ignores_unknown_keys():
    m = Measurement.from_dict({"raw_test_name": "TSH", "match_type": "exact"})
    assert m.raw_test_name == "TSH"