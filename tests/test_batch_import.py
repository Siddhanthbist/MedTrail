#This is a test file for import_all_synthetic_reports (batch import of the synthetic reports)
#Here all tests use a temporary database, never the real MedTrail database

from pathlib import Path

import pandas as pd
import pytest

from src.database import load_data
from src.database.database import (
    connect, get_reports, get_measurements, insert_report, insert_measurements,
)
from src.database.load_data import (
    DEFAULT_PATIENT_NAME, _get_or_create_patient, import_all_synthetic_reports,
)
from src.database.measurement import Measurement
from src.database.report import Report
from src.extraction.table_extractor import extract_measurements

GROUND_TRUTH = Path(__file__).resolve().parents[1] / "scripts" / "ground_truth_measurements.csv"
UNKNOWN_TESTS = ["Adipo-Resistin Index", "Lumenin Binding Capacity", "Cortiflex Marker"]


@pytest.fixture
def db_file(tmp_path):
    #Each test gets its own empty database file
    return str(tmp_path / "test_medtrail.db")


def add_demo_report(db_file):
    #Here we make the demo report with 4 measurements, like the one in the real database
    with connect(db_file) as conn:
        patient_id = _get_or_create_patient(conn, DEFAULT_PATIENT_NAME)
        report = Report(
            patient_id=patient_id,
            source_file="demo_manual_review.pdf",
            lab_name="Demo Lab",
            report_date="2024-01-01",
            page_count=1,
            is_synthetic=False,
        )
        report_id = insert_report(conn, report)
        measurements = [
            Measurement(
                raw_test_name=f"Demo Test {i}",
                page_number=1,
                raw_value=float(i),
                raw_unit="mg/dL",
                raw_reference_range="1 - 10",
                raw_flag="",
                canonical_test=None,
                canonical_value=None,
                canonical_unit=None,
                confidence=0.3,
                needs_review=True,
            )
            for i in range(1, 5)
        ]
        insert_measurements(conn, report_id, measurements)


def count_rows(db_file):
    with connect(db_file) as conn:
        return len(get_reports(conn)), len(get_measurements(conn))


#Here importing twice must not create duplicates
def test_repeated_import_does_not_duplicate(db_file):
    import_all_synthetic_reports(db_path=db_file)
    first = count_rows(db_file)

    import_all_synthetic_reports(db_path=db_file)
    second = count_rows(db_file)

    assert first == second

    with connect(db_file) as conn:
        files = [r.source_file for r in get_reports(conn)]
    assert len(files) == len(set(files))


#This is a test for unknown tests that stay unmapped and need review
def test_unknown_tests_are_unmapped_and_need_review(db_file):
    import_all_synthetic_reports(db_path=db_file)

    with connect(db_file) as conn:
        measurements = get_measurements(conn)

    unknown = [m for m in measurements if m.raw_test_name in UNKNOWN_TESTS]
    assert len(unknown) == 3
    for m in unknown:
        assert m.canonical_test is None
        assert m.needs_review


#This is the demo report that is already in the database is kept
def test_existing_demo_report_is_preserved(db_file):
    add_demo_report(db_file)

    import_all_synthetic_reports(db_path=db_file)
    import_all_synthetic_reports(db_path=db_file)

    with connect(db_file) as conn:
        reports = get_reports(conn)
        demo = [r for r in reports if r.source_file == "demo_manual_review.pdf"]
        assert len(demo) == 1
        assert len(get_measurements(conn, demo[0].report_id)) == 4
        assert len(reports) == 13


#Here all reports are imported
def test_all_reports_are_imported(db_file):
    expected = pd.read_csv(GROUND_TRUTH)

    summary = import_all_synthetic_reports(db_path=db_file)

    assert len(summary) == expected["source_file"].nunique()
    assert sum(item["measurements_saved"] for item in summary) == len(expected)
    assert count_rows(db_file) == (expected["source_file"].nunique(), len(expected))


#This is a test for broken pdf or no data must not give wrong records
def test_invalid_pdf_gives_no_records(tmp_path):
    bad_pdf = tmp_path / "broken.pdf"
    bad_pdf.write_text("this is not a real pdf")

    try:
        records = extract_measurements(str(bad_pdf))
    except Exception:
        return
    assert records == []


def test_import_with_no_records_saves_nothing(db_file, monkeypatch):
    monkeypatch.setattr(load_data, "extract_all_reports", lambda: [])

    with pytest.raises(ValueError):
        import_all_synthetic_reports(db_path=db_file)

    assert count_rows(db_file) == (0, 0)


#Here if the import fails in the middle, nothing should stay in the database
def test_failed_import_leaves_no_partial_records(db_file, monkeypatch):
    real_insert = load_data.insert_measurements
    calls = {"count": 0}

    def failing_insert(conn, report_id, measurements, **kwargs):
        calls["count"] += 1
        if calls["count"] == 3:
            raise RuntimeError("fake failure")
        return real_insert(conn, report_id, measurements, **kwargs)

    monkeypatch.setattr(load_data, "insert_measurements", failing_insert)

    with pytest.raises(RuntimeError):
        import_all_synthetic_reports(db_path=db_file)

    assert count_rows(db_file) == (0, 0)


#Here a failed import must not change the data which was already in the database
def test_failed_import_keeps_existing_data(db_file, monkeypatch):
    add_demo_report(db_file)
    import_all_synthetic_reports(db_path=db_file)
    before = count_rows(db_file)

    real_insert = load_data.insert_measurements
    calls = {"count": 0}

    def failing_insert(conn, report_id, measurements, **kwargs):
        calls["count"] += 1
        if calls["count"] == 5:
            raise RuntimeError("fake failure")
        return real_insert(conn, report_id, measurements, **kwargs)

    monkeypatch.setattr(load_data, "insert_measurements", failing_insert)

    with pytest.raises(RuntimeError):
        import_all_synthetic_reports(db_path=db_file)

    assert count_rows(db_file) == before


#Here the failure happens while a report is saved, nothing should stay in the database
def test_failed_report_insert_leaves_no_partial_records(db_file, monkeypatch):
    real_insert = load_data.insert_report
    calls = {"count": 0}

    def failing_insert(conn, report, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("fake failure")
        return real_insert(conn, report, **kwargs)

    monkeypatch.setattr(load_data, "insert_report", failing_insert)

    with pytest.raises(RuntimeError):
        import_all_synthetic_reports(db_path=db_file)

    assert count_rows(db_file) == (0, 0)
