#Here we test for review.py
import pytest

from src.database.load_data import load_all_measurements, save_report_data
from src.review.review import (
    approve_measurement,
    correct_measurement,
    count_needing_review,
    get_review_queue,
)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    records = [
        {"raw_test_name": "Hemoglobin", "raw_value": 13.1, "raw_unit": "g/dL",
         "raw_reference_range": "12.0 - 15.5", "canonical_test": "Hemoglobin",
         "canonical_value": 13.1, "canonical_unit": "g/dL", "confidence": 1.0,
         "needs_review": False},
        {"raw_test_name": "Gluc", "raw_value": 99, "raw_unit": "mg/dL",
         "raw_reference_range": "70-99", "canonical_test": "Fasting Glucose",
         "canonical_value": 99.0, "canonical_unit": "mg/dL", "confidence": 0.8,
         "needs_review": True},
        {"raw_test_name": "Mystery Test", "raw_value": 5, "raw_unit": "xyz",
         "canonical_test": None, "canonical_value": None, "canonical_unit": None,
         "confidence": 0.2, "needs_review": True},
        {"raw_test_name": "LDL", "raw_value": 120, "raw_unit": "mg/dL",
         "raw_reference_range": "<100", "canonical_test": "LDL Cholesterol",
         "canonical_value": 120.0, "canonical_unit": "mg/dL", "confidence": 1.0,
         "needs_review": False},
    ]
    save_report_data(records, "lab_a_2021-03-15.pdf", db_path=path)
    return path


def row_for(db, raw_test_name):
    data = load_all_measurements(db)
    return data[data["raw_test_name"] == raw_test_name].iloc[0]


def test_review_queue_only_has_flagged_rows(db):
    queue = get_review_queue(db)
    assert sorted(queue["raw_test_name"]) == ["Gluc", "Mystery Test"]


def test_review_queue_lowest_confidence_first(db):
    queue = get_review_queue(db)
    assert list(queue["raw_test_name"]) == ["Mystery Test", "Gluc"]


def test_review_queue_empty_database(tmp_path):
    queue = get_review_queue(tmp_path / "empty.db")
    assert queue.empty
    assert count_needing_review(tmp_path / "empty.db") == 0


def test_count_needing_review(db):
    assert count_needing_review(db) == 2


def test_approve_removes_row_from_queue(db):
    gluc_id = int(row_for(db, "Gluc")["measurement_id"])
    approve_measurement(gluc_id, db)
    assert count_needing_review(db) == 1
    assert row_for(db, "Gluc")["canonical_test"] == "Fasting Glucose"


def test_approve_unknown_id_raises(db):
    with pytest.raises(ValueError):
        approve_measurement(9999, db)


def test_correct_sets_canonical_fields_and_keeps_raw(db):
    mystery_id = int(row_for(db, "Mystery Test")["measurement_id"])
    correct_measurement(mystery_id, canonical_test="TSH", canonical_value=5.0,
                        canonical_unit="mIU/L", db_path=db)
    row = row_for(db, "Mystery Test")
    assert row["canonical_test"] == "TSH"
    assert row["canonical_value"] == 5.0
    assert row["canonical_unit"] == "mIU/L"
    assert bool(row["needs_review"]) is False
    assert row["raw_test_name"] == "Mystery Test"
    assert row["raw_value"] == "5"
    assert row["raw_unit"] == "xyz"


def test_correct_only_changes_given_fields(db):
    gluc_id = int(row_for(db, "Gluc")["measurement_id"])
    correct_measurement(gluc_id, canonical_unit="mg/dL", db_path=db)
    row = row_for(db, "Gluc")
    assert row["canonical_test"] == "Fasting Glucose"
    assert row["canonical_value"] == 99.0
    assert bool(row["needs_review"]) is False


def test_correct_value_updates_status_from_range(db):
    gluc_id = int(row_for(db, "Gluc")["measurement_id"])
    assert row_for(db, "Gluc")["status"] == "Normal"
    correct_measurement(gluc_id, canonical_value=130.0, db_path=db)
    assert row_for(db, "Gluc")["status"] == "High"


def test_correct_does_not_change_other_rows(db):
    mystery_id = int(row_for(db, "Mystery Test")["measurement_id"])
    correct_measurement(mystery_id, canonical_test="TSH", db_path=db)
    assert row_for(db, "Hemoglobin")["canonical_test"] == "Hemoglobin"
    assert row_for(db, "LDL")["canonical_value"] == 120.0


def test_correct_empty_test_name_raises(db):
    mystery_id = int(row_for(db, "Mystery Test")["measurement_id"])
    with pytest.raises(ValueError):
        correct_measurement(mystery_id, canonical_test="  ", db_path=db)


def test_correct_unknown_id_raises(db):
    with pytest.raises(ValueError):
        correct_measurement(9999, db_path=db)