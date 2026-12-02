import sqlite3

import pytest

from src.database.database import (
    DuplicateReportError,
    add_synonym,
    add_unit_conversion,
    close_connection,
    connect,
    find_patient,
    find_report,
    get_canonical_test,
    get_connection,
    get_measurements,
    get_measurements_by_patient_and_test,
    get_patient,
    get_reports,
    get_unit_conversion,
    initialize_database,
    insert_measurements,
    insert_patient,
    insert_report,
)
from src.database.measurement import Measurement
from src.database.patient import Patient
from src.database.report import Report


@pytest.fixture
def conn(tmp_path):
    c = get_connection(tmp_path / "test.db")
    initialize_database(c)
    yield c
    close_connection(c)


def make_patient(conn):
    return insert_patient(conn, Patient(display_name="Jordan Sample"))


def make_report(conn, patient_id, source_file="lab_a.pdf", report_date="2021-03-04"):
    return insert_report(conn, Report(patient_id=patient_id, source_file=source_file,
                                      lab_name="Lab A", report_date=report_date,
                                      page_count=1, is_synthetic=True))


def hb(value, canonical_value):
    return Measurement(raw_test_name="Hb", raw_value=value, raw_unit="g/L",
                       canonical_test="Hemoglobin", canonical_value=canonical_value,
                       canonical_unit="g/dL", confidence=1.0, page_number=1)


def test_database_creation_and_tables(conn):
    names = {r["name"] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"patients", "reports", "measurements",
            "test_synonyms", "unit_conversions"} <= names


def test_initialize_twice_is_safe(conn):
    initialize_database(conn)
    initialize_database(conn)


def test_foreign_keys_are_on(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_connect_creates_file(tmp_path):
    path = tmp_path / "new_folder" / "x.db"
    with connect(path) as c:
        assert c.execute("SELECT COUNT(*) FROM patients").fetchone()[0] == 0
    assert path.exists()


def test_insert_and_get_patient(conn):
    p = Patient(display_name="Jordan Sample", date_of_birth="1990-05-01", sex="F")
    pid = insert_patient(conn, p)
    assert p.patient_id == pid
    saved = get_patient(conn, pid)
    assert saved.display_name == "Jordan Sample"
    assert saved.date_of_birth == "1990-05-01"
    assert get_patient(conn, 999) is None


def test_find_patient(conn):
    insert_patient(conn, Patient(display_name="Jordan Sample", date_of_birth="1990-05-01"))
    assert find_patient(conn, "Jordan Sample", "1990-05-01") is not None
    assert find_patient(conn, "Jordan Sample") is None 
    assert find_patient(conn, "Someone Else", "1990-05-01") is None


def test_insert_and_get_report(conn):
    pid = make_patient(conn)
    rid = make_report(conn, pid)
    reports = get_reports(conn, pid)
    assert len(reports) == 1
    assert reports[0].report_id == rid
    assert reports[0].is_synthetic is True
    assert reports[0].ingested_at is not None
    assert find_report(conn, pid, "lab_a.pdf").report_id == rid
    assert find_report(conn, pid, "other.pdf") is None


def test_duplicate_report_is_rejected(conn):
    pid = make_patient(conn)
    make_report(conn, pid)
    with pytest.raises(DuplicateReportError):
        make_report(conn, pid)
    assert len(get_reports(conn)) == 1


def test_report_needs_existing_patient(conn):
    with pytest.raises(sqlite3.IntegrityError):
        make_report(conn, 999)


def test_insert_and_get_measurements(conn):
    pid = make_patient(conn)
    rid = make_report(conn, pid)
    assert insert_measurements(conn, rid, [hb("128", 12.8)]) == 1
    saved = get_measurements(conn, rid)[0]
    assert saved.raw_test_name == "Hb"
    assert saved.raw_value == "128"
    assert saved.raw_unit == "g/L"
    assert saved.canonical_test == "Hemoglobin"
    assert saved.canonical_value == 12.8
    assert saved.canonical_unit == "g/dL"
    assert saved.needs_review is False
    assert saved.source_file == "lab_a.pdf"
    assert saved.lab_name == "Lab A"
    assert saved.patient_id == pid


def test_measurement_needs_existing_report(conn):
    with pytest.raises(sqlite3.IntegrityError):
        insert_measurements(conn, 999, [hb("128", 12.8)])
    assert get_measurements(conn) == []


def test_insert_no_measurements(conn):
    pid = make_patient(conn)
    rid = make_report(conn, pid)
    assert insert_measurements(conn, rid, []) == 0


def test_measurements_by_patient_and_test_sorted_by_date(conn):
    pid = make_patient(conn)
    r2025 = make_report(conn, pid, "c.pdf", "2025-01-10")
    r2021 = make_report(conn, pid, "a.pdf", "2021-03-04")
    r2023 = make_report(conn, pid, "b.pdf", "2023-06-15")
    insert_measurements(conn, r2025, [hb("138", 13.8)])
    insert_measurements(conn, r2021, [hb("135", 13.5)])
    insert_measurements(conn, r2023, [hb("140", 14.0),
                                      Measurement(raw_test_name="TSH",
                                                  canonical_test="TSH")])
    result = get_measurements_by_patient_and_test(conn, pid, "Hemoglobin")
    assert [m.canonical_value for m in result] == [13.5, 14.0, 13.8]
    assert [m.report_date for m in result] == ["2021-03-04", "2023-06-15", "2025-01-10"]


def test_measurements_by_test_empty_results(conn):
    pid = make_patient(conn)
    assert get_measurements_by_patient_and_test(conn, pid, "Hemoglobin") == []
    assert get_measurements_by_patient_and_test(conn, 999, "Hemoglobin") == []


def test_measurements_only_for_the_selected_patient(conn):
    p1 = make_patient(conn)
    p2 = insert_patient(conn, Patient(display_name="Other Person"))
    insert_measurements(conn, make_report(conn, p1, "a.pdf"), [hb("135", 13.5)])
    insert_measurements(conn, make_report(conn, p2, "a.pdf"), [hb("100", 10.0)])
    result = get_measurements_by_patient_and_test(conn, p1, "Hemoglobin")
    assert [m.canonical_value for m in result] == [13.5]


def test_sql_injection_text_is_just_text(conn):
    bad = "x'; DROP TABLE patients; --"
    insert_patient(conn, Patient(display_name=bad))
    assert find_patient(conn, bad) is not None


def test_synonyms(conn):
    add_synonym(conn, " Hb ", "Hemoglobin")
    assert get_canonical_test(conn, "HB") == "Hemoglobin"
    assert get_canonical_test(conn, "unknown") is None


def test_unit_conversions(conn):
    add_unit_conversion(conn, "Hemoglobin", "g/L", "g/dL", 0.1)
    row = get_unit_conversion(conn, "Hemoglobin", "g/L")
    assert row["to_unit"] == "g/dL"
    assert row["factor"] == 0.1
    assert get_unit_conversion(conn, "Hemoglobin", "mmol/L") is None

def test_delete_report_removes_its_measurements(conn):
    from src.database.database import delete_report
    pid = make_patient(conn)
    rid = make_report(conn, pid)
    insert_measurements(conn, rid, [hb("128", 12.8)])
    delete_report(conn, rid)
    assert get_reports(conn) == []
    assert get_measurements(conn) == []