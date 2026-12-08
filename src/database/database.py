# SQLite database:It creates tables and saves,reads the data
import sqlite3
from contextlib import contextmanager, nullcontext
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.database.measurement import DB_COLUMNS, Measurement
from src.database.patient import Patient
from src.database.report import Report

#Default file: database/health_reports.db in the project root
DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "database" / "health_reports.db"

#All 5 tables, created only if they do not exist yet
SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    patient_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    display_name    TEXT NOT NULL,
    date_of_birth   TEXT,
    sex             TEXT
);

CREATE TABLE IF NOT EXISTS reports (
    report_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL REFERENCES patients(patient_id),
    source_file     TEXT NOT NULL,
    lab_name        TEXT,
    report_date     TEXT,
    page_count      INTEGER,
    is_synthetic    INTEGER NOT NULL DEFAULT 0,
    ingested_at     TEXT NOT NULL,
    UNIQUE (patient_id, source_file)
);

CREATE TABLE IF NOT EXISTS measurements (
    measurement_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id           INTEGER NOT NULL REFERENCES reports(report_id) ON DELETE CASCADE,
    page_number         INTEGER,
    raw_test_name       TEXT NOT NULL,
    raw_value           TEXT,
    raw_unit            TEXT,
    raw_reference_range TEXT,
    raw_flag            TEXT,
    canonical_test      TEXT,
    canonical_value     REAL,
    canonical_unit      TEXT,
    ref_low             REAL,
    ref_high            REAL,
    status              TEXT,
    confidence          REAL CHECK (confidence IS NULL OR (confidence >= 0 AND confidence <= 1)),
    needs_review        INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS test_synonyms (
    synonym         TEXT PRIMARY KEY,
    canonical_test  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS unit_conversions (
    conversion_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_test  TEXT NOT NULL,
    from_unit       TEXT NOT NULL,
    to_unit         TEXT NOT NULL,
    factor          REAL NOT NULL,
    UNIQUE (canonical_test, from_unit, to_unit)
);

CREATE INDEX IF NOT EXISTS idx_measurements_report ON measurements(report_id);
CREATE INDEX IF NOT EXISTS idx_measurements_test ON measurements(canonical_test);
"""


#It raises when same report file is added twice for one patient
class DuplicateReportError(Exception):
    pass


def get_connection(db_path=None) -> sqlite3.Connection:
    # open the database and create the file if it does not exist yet
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row  # rows can be used like dictionaries
    conn.execute("PRAGMA foreign_keys = ON")  # turn on foreign key checks
    return conn


def initialize_database(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def close_connection(conn: Optional[sqlite3.Connection]) -> None:
    if conn is not None:
        conn.close()


@contextmanager
def connect(db_path=None):
    #Use as: with connect() as conn:  (it closes by itself)
    conn = get_connection(db_path)
    try:
        initialize_database(conn)
        yield conn
    finally:
        close_connection(conn)


def _save_changes(conn, commit):
    #commit=True saves the change right away (normal use)
    #commit=False leaves it open, so the caller can save or undo many changes together
    return conn if commit else nullcontext()


# For Patients

def insert_patient(conn: sqlite3.Connection, patient: Patient, commit: bool = True) -> int:
    #It saves patient and return the new patient_id
    with _save_changes(conn, commit):  
        cur = conn.execute(
            "INSERT INTO patients (display_name, date_of_birth, sex) VALUES (?, ?, ?)",
            (patient.display_name, patient.date_of_birth, patient.sex),
        )
    patient.patient_id = cur.lastrowid
    return cur.lastrowid


def get_patient(conn: sqlite3.Connection, patient_id: int) -> Optional[Patient]:
    row = conn.execute(
        "SELECT * FROM patients WHERE patient_id = ?", (patient_id,)
    ).fetchone()
    return Patient.from_row(row) if row else None


def find_patient(conn: sqlite3.Connection, display_name: str,
                 date_of_birth: Optional[str] = None) -> Optional[Patient]:
    #It looks for patient with same name and date of birth
    row = conn.execute(
        "SELECT * FROM patients WHERE display_name = ? AND date_of_birth IS ?",
        (display_name.strip(), date_of_birth),
    ).fetchone()
    return Patient.from_row(row) if row else None


# ---------- reports ----------

def insert_report(conn: sqlite3.Connection, report: Report, commit: bool = True) -> int:
    #It saves report and return the new report_id
    ingested_at = report.ingested_at or datetime.now().isoformat(timespec="seconds")
    try:
        with _save_changes(conn, commit):
            cur = conn.execute(
                "INSERT INTO reports (patient_id, source_file, lab_name, report_date, "
                "page_count, is_synthetic, ingested_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (report.patient_id, report.source_file, report.lab_name,
                 report.report_date, report.page_count, int(report.is_synthetic),
                 ingested_at),
            )
    except sqlite3.IntegrityError as error:
        if "UNIQUE" in str(error):
            raise DuplicateReportError(
                f"Report already exists: {report.source_file}") from error
        raise
    report.report_id = cur.lastrowid
    report.ingested_at = ingested_at
    return cur.lastrowid


def find_report(conn: sqlite3.Connection, patient_id: int,
                source_file: str) -> Optional[Report]:
    #It is used to check if file was already imported
    row = conn.execute(
        "SELECT * FROM reports WHERE patient_id = ? AND source_file = ?",
        (patient_id, source_file),
    ).fetchone()
    return Report.from_row(row) if row else None


def get_reports(conn: sqlite3.Connection,
                patient_id: Optional[int] = None) -> list[Report]:
    #All reports or only one patient's reports, oldest first
    rows = conn.execute(
        "SELECT * FROM reports WHERE (? IS NULL OR patient_id = ?) "
        "ORDER BY report_date, report_id",
        (patient_id, patient_id),
    ).fetchall()
    return [Report.from_row(r) for r in rows]


#For Measurements

_MEASUREMENT_SELECT = (
    "SELECT m.*, r.patient_id, r.source_file, r.report_date, r.lab_name "
    "FROM measurements m JOIN reports r ON r.report_id = m.report_id "
)


def insert_measurements(conn: sqlite3.Connection, report_id: int,
                        measurements: list[Measurement], commit: bool = True) -> int:
    #It saves all measurements of one report, all or nothing
    columns = [c for c in DB_COLUMNS if c != "measurement_id"]
    sql = (f"INSERT INTO measurements ({', '.join(columns)}) "
           f"VALUES ({', '.join(':' + c for c in columns)})")
    rows = []
    for m in measurements:
        row = m.to_db_dict()
        row["report_id"] = report_id
        row["needs_review"] = int(row["needs_review"])
        rows.append(row)
    with _save_changes(conn, commit):
        conn.executemany(sql, rows)
    return len(rows)


def get_measurements(conn: sqlite3.Connection,
                     report_id: Optional[int] = None) -> list[Measurement]:
    #All measurements, or only one report's measurements
    rows = conn.execute(
        _MEASUREMENT_SELECT + "WHERE (? IS NULL OR m.report_id = ?) "
        "ORDER BY r.report_date, m.measurement_id",
        (report_id, report_id),
    ).fetchall()
    return [Measurement.from_row(r) for r in rows]


def get_measurements_by_patient_and_test(conn: sqlite3.Connection, patient_id: int,
                                         canonical_test: str) -> list[Measurement]:
    rows = conn.execute(
        _MEASUREMENT_SELECT + "WHERE r.patient_id = ? AND m.canonical_test = ? "
        "ORDER BY r.report_date, m.measurement_id",
        (patient_id, canonical_test),
    ).fetchall()
    return [Measurement.from_row(r) for r in rows]


#For Synonyms and Unit conversions

def add_synonym(conn: sqlite3.Connection, synonym: str, canonical_test: str) -> None:
    #Here the synonyms are saved in lowercase, like "hb" = "Hemoglobin"
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO test_synonyms (synonym, canonical_test) VALUES (?, ?)",
            (synonym.strip().lower(), canonical_test),
        )


def get_canonical_test(conn: sqlite3.Connection, synonym: str) -> Optional[str]:
    row = conn.execute(
        "SELECT canonical_test FROM test_synonyms WHERE synonym = ?",
        (synonym.strip().lower(),),
    ).fetchone()
    return row["canonical_test"] if row else None


def add_unit_conversion(conn: sqlite3.Connection, canonical_test: str,
                        from_unit: str, to_unit: str, factor: float) -> None:
    #value in to_unit = value in from_unit * factor
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO unit_conversions "
            "(canonical_test, from_unit, to_unit, factor) VALUES (?, ?, ?, ?)",
            (canonical_test, from_unit, to_unit, factor),
        )


def get_unit_conversion(conn: sqlite3.Connection, canonical_test: str,
                        from_unit: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM unit_conversions WHERE canonical_test = ? AND from_unit = ?",
        (canonical_test, from_unit),
    ).fetchone()


def delete_report(conn: sqlite3.Connection, report_id: int, commit: bool = True) -> None:
    with _save_changes(conn, commit):
        conn.execute("DELETE FROM reports WHERE report_id = ?", (report_id,))