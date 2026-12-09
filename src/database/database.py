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

#Database tables, created only if they do not exist yet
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

-- Stores the original source documents and their traceable details.
CREATE TABLE IF NOT EXISTS reference_sources (
    source_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    organization        TEXT NOT NULL,
    document_title      TEXT NOT NULL,
    source_type         TEXT NOT NULL,
    source_url          TEXT NOT NULL,
    publication_date    TEXT,
    version             TEXT,
    accessed_on         TEXT NOT NULL,
    notes               TEXT
);

-- Stores sourced clinical intervals and thresholds.
CREATE TABLE IF NOT EXISTS reference_ranges (
    range_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id           INTEGER NOT NULL
                        REFERENCES reference_sources(source_id)
                        ON DELETE RESTRICT,

    canonical_test      TEXT NOT NULL,
    record_type         TEXT NOT NULL CHECK (
        record_type IN (
            'reference_interval',
            'decision_limit',
            'critical_threshold',
            'classification_category'
        )
    ),

    interpretation_label TEXT,
    threshold_operator TEXT CHECK (
        threshold_operator IS NULL OR
        threshold_operator IN ('<', '<=', '>', '>=', '≤', '≥')
    ),

    specimen_type       TEXT,
    unit                TEXT NOT NULL,

    ref_low             REAL,
    ref_high            REAL,
    low_inclusive       INTEGER NOT NULL DEFAULT 1
                        CHECK (low_inclusive IN (0, 1)),
    high_inclusive      INTEGER NOT NULL DEFAULT 1
                        CHECK (high_inclusive IN (0, 1)),

    age_min             REAL,
    age_max             REAL,
    age_unit            TEXT,
    age_min_unit        TEXT,
    age_max_unit        TEXT,
    sex                 TEXT,
    population          TEXT,
    method              TEXT,

    verification_status TEXT NOT NULL DEFAULT 'Pending'
                        CHECK (
                            verification_status IN (
                                'Pending',
                                'Verified',
                                'Not Applicable',
                                'Conflicting Evidence',
                                'Rejected'
                            )
                        ),

    verified_by         TEXT,
    verified_on         TEXT,
    notes               TEXT,

    CHECK (ref_low IS NOT NULL OR ref_high IS NOT NULL),
    CHECK (
        ref_low IS NULL OR ref_high IS NULL OR ref_low <= ref_high
    ),
    CHECK (age_min IS NULL OR age_min >= 0),
    CHECK (age_max IS NULL OR age_max >= 0),
    CHECK (
        age_min IS NULL OR age_max IS NULL OR age_min <= age_max
    )
);

-- Records verification decisions and changes to reference records.
CREATE TABLE IF NOT EXISTS reference_range_audit (
    audit_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    range_id            INTEGER NOT NULL
                        REFERENCES reference_ranges(range_id)
                        ON DELETE RESTRICT,

    action              TEXT NOT NULL CHECK (
        action IN (
            'Created',
            'Verified',
            'Rejected',
            'Status Changed',
            'Updated',
            'Reviewed'
        )
    ),

    previous_status     TEXT,
    new_status          TEXT,
    reviewer            TEXT,
    reason              TEXT,
    changed_on          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reference_test
    ON reference_ranges(canonical_test);

CREATE INDEX IF NOT EXISTS idx_reference_status
    ON reference_ranges(verification_status);

CREATE INDEX IF NOT EXISTS idx_reference_source
    ON reference_ranges(source_id);

CREATE INDEX IF NOT EXISTS idx_reference_audit_range
    ON reference_range_audit(range_id);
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



def _migrate_reference_ranges_classification(conn: sqlite3.Connection) -> None:
    """Migrate reference_ranges for classification, age units, and Unicode thresholds."""

    table = conn.execute("""
        SELECT sql
        FROM sqlite_master
        WHERE type = 'table' AND name = 'reference_ranges'
    """).fetchone()

    if table is None:
        return

    existing_columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(reference_ranges)"
        ).fetchall()
    }

    supports_classification = (
        "'classification_category'" in table["sql"]
    )

    supports_unicode_thresholds = (
        "'\u2264'" in table["sql"]
        and "'\u2265'" in table["sql"]
    )

    has_separate_age_units = (
        "age_min_unit" in existing_columns
        and "age_max_unit" in existing_columns
    )
    age_min_unit_expr = (
        "age_min_unit" if "age_min_unit" in existing_columns else "age_unit"
    )
    age_max_unit_expr = (
        "age_max_unit" if "age_max_unit" in existing_columns else "age_unit"
    )

    # Nothing to migrate if both features are already supported.
    if (supports_classification and has_separate_age_units and supports_unicode_thresholds):
        return

    original_foreign_keys = conn.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0]

    conn.commit()

    if original_foreign_keys:
        conn.execute("PRAGMA foreign_keys = OFF")

    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DROP TABLE IF EXISTS reference_ranges_new")

        conn.execute("""
            CREATE TABLE reference_ranges_new (
                range_id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL
                    REFERENCES reference_sources(source_id)
                    ON DELETE RESTRICT,

                canonical_test TEXT NOT NULL,
                record_type TEXT NOT NULL CHECK (
                    record_type IN (
                        'reference_interval',
                        'decision_limit',
                        'critical_threshold',
                        'classification_category'
                    )
                ),

                specimen_type TEXT,
                unit TEXT NOT NULL,
                ref_low REAL,
                ref_high REAL,

                low_inclusive INTEGER NOT NULL DEFAULT 1
                    CHECK (low_inclusive IN (0, 1)),
                high_inclusive INTEGER NOT NULL DEFAULT 1
                    CHECK (high_inclusive IN (0, 1)),

                age_min REAL,
                age_max REAL,
                age_unit TEXT,
                age_min_unit TEXT,
                age_max_unit TEXT,

                sex TEXT,
                population TEXT,
                method TEXT,

                verification_status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (
                        verification_status IN (
                            'Pending',
                            'Verified',
                            'Not Applicable',
                            'Conflicting Evidence',
                            'Rejected'
                        )
                    ),

                verified_by TEXT,
                verified_on TEXT,
                notes TEXT,
                interpretation_label TEXT,

                threshold_operator TEXT CHECK (
                    threshold_operator IS NULL OR
                    threshold_operator IN ('<', '<=', '>', '>=', '≤', '≥')
                ),

                CHECK (ref_low IS NOT NULL OR ref_high IS NOT NULL),
                CHECK (
                    ref_low IS NULL OR
                    ref_high IS NULL OR
                    ref_low <= ref_high
                ),
                CHECK (age_min IS NULL OR age_min >= 0),
                CHECK (age_max IS NULL OR age_max >= 0),
                CHECK (
                    age_min IS NULL OR
                    age_max IS NULL OR
                    age_min <= age_max
                )
            )
        """)

        conn.execute(f"""
            INSERT INTO reference_ranges_new (
                range_id,
                source_id,
                canonical_test,
                record_type,
                specimen_type,
                unit,
                ref_low,
                ref_high,
                low_inclusive,
                high_inclusive,
                age_min,
                age_max,
                age_unit,
                age_min_unit,
                age_max_unit,
                sex,
                population,
                method,
                verification_status,
                verified_by,
                verified_on,
                notes,
                interpretation_label,
                threshold_operator
            )
            SELECT
                range_id,
                source_id,
                canonical_test,
                record_type,
                specimen_type,
                unit,
                ref_low,
                ref_high,
                low_inclusive,
                high_inclusive,
                age_min,
                age_max,
                age_unit,
                {age_min_unit_expr},
                {age_max_unit_expr},
                sex,
                population,
                method,
                verification_status,
                verified_by,
                verified_on,
                notes,
                interpretation_label,
                threshold_operator
            FROM reference_ranges
        """)

        old_count = conn.execute(
            "SELECT COUNT(*) FROM reference_ranges"
        ).fetchone()[0]

        new_count = conn.execute(
            "SELECT COUNT(*) FROM reference_ranges_new"
        ).fetchone()[0]

        if old_count != new_count:
            raise sqlite3.IntegrityError(
                f"Reference range row count changed during migration: "
                f"{old_count} -> {new_count}"
            )

        conn.execute("DROP TABLE reference_ranges")

        conn.execute("""
            ALTER TABLE reference_ranges_new
            RENAME TO reference_ranges
        """)

        conn.execute("""
            CREATE INDEX idx_reference_test
            ON reference_ranges(canonical_test)
        """)

        conn.execute("""
            CREATE INDEX idx_reference_status
            ON reference_ranges(verification_status)
        """)

        conn.execute("""
            CREATE INDEX idx_reference_source
            ON reference_ranges(source_id)
        """)

        for table_name in ("reference_ranges", "reference_range_audit"):
            violations = conn.execute(
                f"PRAGMA foreign_key_check({table_name})"
            ).fetchall()

            if violations:
                raise sqlite3.IntegrityError(
                    f"Foreign key violations in {table_name} after migration: "
                    f"{violations}"
                )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.execute(
            f"PRAGMA foreign_keys = {original_foreign_keys}"
        )



def initialize_database(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)

    existing_columns = {
        row["name"]
        for row in conn.execute(
            "PRAGMA table_info(reference_ranges)"
        ).fetchall()
    }

    if "interpretation_label" not in existing_columns:
        conn.execute(
            "ALTER TABLE reference_ranges "
            "ADD COLUMN interpretation_label TEXT"
        )

    if "threshold_operator" not in existing_columns:
        conn.execute("""
            ALTER TABLE reference_ranges
            ADD COLUMN threshold_operator TEXT
            CHECK (
                threshold_operator IS NULL OR
                threshold_operator IN ('<', '<=', '>', '>=', '≤', '≥')
            )
        """)

    conn.commit()

    _migrate_reference_ranges_classification(conn)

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