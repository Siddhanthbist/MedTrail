#Here we test for export.py
import pandas as pd
import pytest

from src.database.load_data import save_report_data
from src.export.export import (
    export_measurements_csv,
    export_measurements_excel,
    get_csv_bytes,
    get_excel_bytes,
)


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    records = [
        {"raw_test_name": "Hemoglobin", "raw_value": 13.1, "raw_unit": "g/dL",
         "raw_reference_range": "12.0 - 15.5", "canonical_test": "Hemoglobin",
         "canonical_value": 13.1, "canonical_unit": "g/dL", "confidence": 1.0,
         "needs_review": False},
        {"raw_test_name": "Vitamin D", "raw_value": "<4", "raw_unit": "ng/mL",
         "canonical_test": "Vitamin D", "canonical_value": None,
         "canonical_unit": "ng/mL", "confidence": 0.7, "needs_review": True},
        {"raw_test_name": "=HYPERLINK(\"http://x\")", "raw_value": 5, "raw_unit": "xyz",
         "canonical_test": None, "confidence": 0.1, "needs_review": True},
    ]
    save_report_data(records, "lab_a_2021-03-15.pdf", db_path=path)
    return path


def test_csv_has_all_rows_and_returns_count(db, tmp_path):
    out = tmp_path / "out" / "measurements.csv"
    count = export_measurements_csv(out, db)
    assert count == 3
    assert len(pd.read_csv(out)) == 3


def test_csv_keeps_raw_and_canonical_columns(db, tmp_path):
    out = tmp_path / "measurements.csv"
    export_measurements_csv(out, db)
    data = pd.read_csv(out, dtype=str)
    for column in ["raw_test_name", "raw_value", "raw_unit", "canonical_test",
                   "canonical_value", "canonical_unit", "ref_low", "ref_high"]:
        assert column in data.columns


def test_csv_keeps_raw_text_values(db, tmp_path):
    out = tmp_path / "measurements.csv"
    export_measurements_csv(out, db)
    data = pd.read_csv(out, dtype=str)
    assert "<4" in list(data["raw_value"])


def test_csv_does_not_start_a_formula(db, tmp_path):
    out = tmp_path / "measurements.csv"
    export_measurements_csv(out, db)
    names = list(pd.read_csv(out, dtype=str)["raw_test_name"])
    assert not any(name.startswith("=") for name in names)
    assert "'=HYPERLINK(\"http://x\")" in names


def test_csv_empty_database_has_only_header(tmp_path):
    out = tmp_path / "empty.csv"
    count = export_measurements_csv(out, tmp_path / "empty.db")
    assert count == 0
    assert "raw_test_name" in pd.read_csv(out).columns


def test_excel_has_three_sheets(db, tmp_path):
    out = tmp_path / "measurements.xlsx"
    count = export_measurements_excel(out, db)
    assert count == 3
    sheets = pd.read_excel(out, sheet_name=None)
    assert list(sheets) == ["Measurements", "Summary", "Needs review"]
    assert len(sheets["Measurements"]) == 3
    assert len(sheets["Needs review"]) == 2
    assert sheets["Summary"].iloc[0]["canonical_test"] == "Hemoglobin"


def test_excel_empty_database(tmp_path):
    out = tmp_path / "empty.xlsx"
    assert export_measurements_excel(out, tmp_path / "empty.db") == 0
    assert list(pd.read_excel(out, sheet_name=None)) == [
        "Measurements", "Summary", "Needs review"]


def test_get_csv_bytes(db):
    content = get_csv_bytes(db)
    assert isinstance(content, bytes)
    assert content.decode("utf-8").splitlines()[0].startswith("measurement_id")


def test_get_excel_bytes_can_be_read_back(db, tmp_path):
    out = tmp_path / "from_bytes.xlsx"
    out.write_bytes(get_excel_bytes(db))
    assert len(pd.read_excel(out, sheet_name="Measurements")) == 3