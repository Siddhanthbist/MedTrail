import sqlite3
import pytest
from src.analytics.reference_interpreter import parse_reference_range

from src.database.database import (
    get_connection,
    initialize_database,
    _migrate_reference_ranges_classification,
)

from src.database.reference_repository import (
    add_reference_source,
    add_reference_range,
    get_reference_ranges,
    update_verification_status,
)

@pytest.fixture
def conn(tmp_path):
    db_path = tmp_path / "test_reference_library.db"
    connection = get_connection(db_path)
    initialize_database(connection)

    yield connection
    connection.close()


@pytest.fixture
def source_id(conn):
    return add_reference_source(
        conn=conn,
        organization="Test Clinical Organization",
        document_title="Test Laboratory Reference Guide",
        source_type="guideline",
        source_url="https://example.org/test-reference-guide",
        publication_date="2025",
        version="1.0",
    )


def test_add_reference_source(conn):
    source_id = add_reference_source(
        conn,
        "Test Organization",
        "Test Document",
        "guideline",
        "https://example.org/test",
    )

    row = conn.execute(
        "SELECT * FROM reference_sources WHERE source_id = ?",
        (source_id,),
    ).fetchone()

    assert row is not None
    assert row["organization"] == "Test Organization"


def test_add_reference_range_starts_pending(conn, source_id):
    range_id = add_reference_range(
        conn=conn,
        source_id=source_id,
        canonical_test="Hemoglobin",
        record_type="reference_interval",
        unit="g/dL",
        ref_low=12.0,
        ref_high=16.0,
        specimen_type="Whole blood",
        population="Test population",
    )

    row = conn.execute(
        "SELECT * FROM reference_ranges WHERE range_id = ?",
        (range_id,),
    ).fetchone()

    assert row["canonical_test"] == "Hemoglobin"
    assert row["verification_status"] == "Pending"
    assert row["ref_low"] == 12.0
    assert row["ref_high"] == 16.0


def test_get_reference_ranges(conn, source_id):
    add_reference_range(
        conn,
        source_id,
        "Hemoglobin",
        "reference_interval",
        "g/dL",
        ref_low=12.0,
        ref_high=16.0,
    )

    results = get_reference_ranges(
        conn,
        canonical_test="Hemoglobin",
        verified_only=False,
    )

    assert len(results) == 1
    assert results[0]["organization"] == "Test Clinical Organization"


def test_verified_range_is_audited(conn, source_id):
    range_id = add_reference_range(
        conn,
        source_id,
        "Creatinine",
        "reference_interval",
        "mg/dL",
        ref_low=0.6,
        ref_high=1.1,
    )

    update_verification_status(
        conn,
        range_id,
        "Verified",
        reviewer="Test Reviewer",
        reason="Test verification only.",
    )

    row = conn.execute(
        "SELECT verification_status, verified_by "
        "FROM reference_ranges WHERE range_id = ?",
        (range_id,),
    ).fetchone()

    assert row["verification_status"] == "Verified"
    assert row["verified_by"] == "Test Reviewer"

    audit = conn.execute(
        "SELECT * FROM reference_range_audit WHERE range_id = ? "
        "ORDER BY audit_id",
        (range_id,),
    ).fetchall()

    assert len(audit) == 2
    assert audit[0]["action"] == "Created"
    assert audit[1]["action"] == "Verified"
    assert audit[1]["previous_status"] == "Pending"
    assert audit[1]["new_status"] == "Verified"


def test_verified_only_filter(conn, source_id):
    range_id = add_reference_range(
        conn,
        source_id,
        "ALT",
        "reference_interval",
        "U/L",
        ref_low=7.0,
        ref_high=56.0,
    )

    assert len(get_reference_ranges(conn, verified_only=True)) == 0

    update_verification_status(
        conn,
        range_id,
        "Verified",
        "Test Reviewer",
        "Test verification only.",
    )

    results = get_reference_ranges(conn, verified_only=True)

    assert len(results) == 1
    assert results[0]["canonical_test"] == "ALT"


def test_invalid_range_is_rejected(conn, source_id):
    with pytest.raises(ValueError):
        add_reference_range(
            conn,
            source_id,
            "ALT",
            "reference_interval",
            "U/L",
            ref_low=60.0,
            ref_high=10.0,
        )


def test_invalid_status_is_rejected(conn, source_id):
    range_id = add_reference_range(
        conn,
        source_id,
        "ALT",
        "reference_interval",
        "U/L",
        ref_low=7.0,
        ref_high=56.0,
    )

    with pytest.raises(ValueError):
        update_verification_status(
            conn,
            range_id,
            "Approved",
            "Test Reviewer",
            "Invalid status test.",
        )


def test_missing_range_is_rejected(conn, source_id):
    with pytest.raises(ValueError):
        add_reference_range(
            conn,
            source_id,
            "ALT",
            "reference_interval",
            "U/L",
        )


def test_nonexistent_range_cannot_be_verified(conn):
    with pytest.raises(ValueError):
        update_verification_status(
            conn,
            9999,
            "Verified",
            "Test Reviewer",
            "Testing nonexistent record.",
        )

def test_migration_preserves_separate_age_units_and_audit_records(tmp_path):
    db_path = tmp_path / "legacy_reference.db"
    conn = get_connection(db_path)

    try:
        conn.execute("""
            CREATE TABLE reference_sources (
                source_id INTEGER PRIMARY KEY,
                organization TEXT NOT NULL,
                document_title TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_url TEXT NOT NULL,
                accessed_on TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE reference_ranges (
                range_id INTEGER PRIMARY KEY,
                source_id INTEGER NOT NULL REFERENCES reference_sources(source_id),
                canonical_test TEXT NOT NULL,
                specimen_type TEXT,
                record_type TEXT NOT NULL CHECK (
                    record_type IN (
                        'reference_interval',
                        'decision_limit',
                        'critical_threshold'
                    )
                ),
                unit TEXT NOT NULL,
                ref_low REAL,
                ref_high REAL,
                low_inclusive INTEGER NOT NULL DEFAULT 1,
                high_inclusive INTEGER NOT NULL DEFAULT 1,
                age_min REAL,
                age_max REAL,
                age_unit TEXT,
                age_min_unit TEXT,
                age_max_unit TEXT,
                sex TEXT,
                population TEXT,
                method TEXT,
                verification_status TEXT NOT NULL DEFAULT 'Pending',
                verified_by TEXT,
                verified_on TEXT,
                notes TEXT,
                interpretation_label TEXT,
                threshold_operator TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE reference_range_audit (
                audit_id INTEGER PRIMARY KEY,
                range_id INTEGER NOT NULL
                    REFERENCES reference_ranges(range_id) ON DELETE RESTRICT,
                action TEXT NOT NULL,
                previous_status TEXT,
                new_status TEXT,
                reviewer TEXT,
                reason TEXT,
                changed_on TEXT NOT NULL
            )
        """)

        conn.execute("""
            INSERT INTO reference_sources (
                source_id, organization, document_title,
                source_type, source_url, accessed_on
            ) VALUES (1, 'Test Org', 'Test Guide',
                      'guideline', 'https://example.org', '2026-12-08')
        """)

        conn.execute("""
            INSERT INTO reference_ranges (
                range_id, source_id, canonical_test, record_type,
                unit, ref_low, ref_high, age_min, age_max,
                age_unit, age_min_unit, age_max_unit,
                verification_status
            ) VALUES (
                42, 1, 'Test Measurement', 'reference_interval',
                'U/L', 10, 50, 18, 65,
                'years', 'months', 'years', 'Verified'
            )
        """)

        conn.execute("""
            INSERT INTO reference_range_audit (
                audit_id, range_id, action,
                previous_status, new_status, reviewer,
                reason, changed_on
            ) VALUES (
                7, 42, 'Verified', 'Pending', 'Verified',
                'Test Reviewer', 'Migration test', '2026-12-08'
            )
        """)

        conn.commit()

        # Verify that migration preserves the original OFF setting.
        conn.execute("PRAGMA foreign_keys = OFF")

        _migrate_reference_ranges_classification(conn)

        assert conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0] == 0

        range_row = conn.execute(
            "SELECT * FROM reference_ranges WHERE range_id = 42"
        ).fetchone()

        audit_row = conn.execute(
            "SELECT * FROM reference_range_audit WHERE audit_id = 7"
        ).fetchone()

        assert range_row is not None
        assert range_row["age_min_unit"] == "months"
        assert range_row["age_max_unit"] == "years"
        assert range_row["record_type"] == "reference_interval"
        assert range_row["verification_status"] == "Verified"

        assert audit_row is not None
        assert audit_row["range_id"] == 42

        assert conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall() == []

        assert "'classification_category'" in conn.execute(
            "SELECT sql FROM sqlite_master "
            "WHERE type = 'table' AND name = 'reference_ranges'"
        ).fetchone()[0]

    finally:
        conn.close()
def test_initialize_database_migrates_legacy_reference_schema(tmp_path):
    db_path = tmp_path / "legacy_reference.db"
    conn = get_connection(db_path)

    try:
        conn.execute("""
            CREATE TABLE reference_sources (
                source_id INTEGER PRIMARY KEY AUTOINCREMENT,
                organization TEXT NOT NULL,
                document_title TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_url TEXT NOT NULL,
                publication_date TEXT,
                version TEXT,
                accessed_on TEXT NOT NULL,
                notes TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE reference_ranges (
                range_id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL
                    REFERENCES reference_sources(source_id)
                    ON DELETE RESTRICT,
                canonical_test TEXT NOT NULL,
                record_type TEXT NOT NULL CHECK (
                    record_type IN (
                        'reference_interval',
                        'decision_limit',
                        'critical_threshold'
                    )
                ),
                specimen_type TEXT,
                unit TEXT NOT NULL,
                ref_low REAL,
                ref_high REAL,
                low_inclusive INTEGER NOT NULL DEFAULT 1,
                high_inclusive INTEGER NOT NULL DEFAULT 1,
                age_min REAL,
                age_max REAL,
                age_unit TEXT,
                sex TEXT,
                population TEXT,
                method TEXT,
                verification_status TEXT NOT NULL DEFAULT 'Pending',
                verified_by TEXT,
                verified_on TEXT,
                notes TEXT,
                CHECK (ref_low IS NOT NULL OR ref_high IS NOT NULL)
            )
        """)

        conn.execute("""
            CREATE TABLE reference_range_audit (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                range_id INTEGER NOT NULL
                    REFERENCES reference_ranges(range_id)
                    ON DELETE RESTRICT,
                action TEXT NOT NULL,
                previous_status TEXT,
                new_status TEXT,
                reviewer TEXT,
                reason TEXT,
                changed_on TEXT NOT NULL
            )
        """)

        conn.execute("""
            INSERT INTO reference_sources (
                organization, document_title, source_type,
                source_url, accessed_on
            ) VALUES (
                'Test Organization', 'Legacy Guide',
                'guideline', 'https://example.org', '2026-12-08'
            )
        """)

        conn.execute("""
            INSERT INTO reference_ranges (
                range_id, source_id, canonical_test, record_type,
                specimen_type, unit, ref_low, ref_high,
                age_min, age_max, age_unit, verification_status
            ) VALUES (
                51, 1, 'Hemoglobin', 'reference_interval',
                'Blood', 'g/dL', 12.0, 17.0,
                18, 65, 'years', 'Verified'
            )
        """)

        conn.execute("""
            INSERT INTO reference_range_audit (
                range_id, action, previous_status,
                new_status, reviewer, reason, changed_on
            ) VALUES (
                51, 'Verified', 'Pending', 'Verified',
                'Test Reviewer', 'Legacy migration test', '2026-12-08'
            )
        """)

        conn.commit()

        initialize_database(conn)

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(reference_ranges)"
            ).fetchall()
        }

        assert "age_min_unit" in columns
        assert "age_max_unit" in columns
        assert "interpretation_label" in columns
        assert "threshold_operator" in columns

        migrated = conn.execute(
            "SELECT * FROM reference_ranges WHERE range_id = 51"
        ).fetchone()

        assert migrated is not None
        assert migrated["canonical_test"] == "Hemoglobin"
        assert migrated["age_unit"] == "years"
        assert migrated["age_min_unit"] == "years"
        assert migrated["age_max_unit"] == "years"
        assert migrated["verification_status"] == "Verified"

        audit = conn.execute(
            "SELECT * FROM reference_range_audit WHERE range_id = 51"
        ).fetchone()

        assert audit is not None
        assert audit["new_status"] == "Verified"

        assert conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall() == []

    finally:
        conn.close()

def test_get_reference_ranges_defaults_to_verified_only(conn, source_id):
    pending_id = add_reference_range(
        conn,
        source_id,
        "ALT",
        "reference_interval",
        "U/L",
        ref_low=7.0,
        ref_high=56.0,
    )

    rejected_id = add_reference_range(
        conn,
        source_id,
        "ALT",
        "reference_interval",
        "U/L",
        ref_low=8.0,
        ref_high=55.0,
    )

    verified_id = add_reference_range(
        conn,
        source_id,
        "ALT",
        "reference_interval",
        "U/L",
        ref_low=9.0,
        ref_high=54.0,
    )

    update_verification_status(
        conn, rejected_id, "Rejected",
        "Test Reviewer", "Rejected for testing.",
    )

    update_verification_status(
        conn, verified_id, "Verified",
        "Test Reviewer", "Verified for testing.",
    )

    default_results = get_reference_ranges(
        conn, canonical_test="ALT"
    )

    assert len(default_results) == 1
    assert default_results[0]["range_id"] == verified_id

    all_results = get_reference_ranges(
        conn, canonical_test="ALT", verified_only=False
    )

    assert len(all_results) == 3
    assert {row["range_id"] for row in all_results} == {
        pending_id, rejected_id, verified_id
    }

@pytest.mark.parametrize(
    ("value", "expected_low", "expected_high"),
    [
        ("0.6-1.1", 0.6, 1.1),
        ("150,000-200,000", 150000.0, 200000.0),
        ("-2.5--1.5", -2.5, -1.5),
        ("<0.5", None, 0.5),
        ("<=0.5", None, 0.5),
        (">0.5", 0.5, None),
        (">=0.5", 0.5, None),
    ],
)

def test_parse_reference_range_decimal_formats(
    value, expected_low, expected_high
):
    result = parse_reference_range(value)

    assert result.valid is True
    assert result.low == expected_low
    assert result.high == expected_high


def test_parse_reference_range_rejects_invalid_or_reversed_ranges():
    invalid_values = [
        "1.1-0.6",
        "invalid",
        None,
        "0,6-1,1",
        "<0,5",
        ">0,5",
    ]

    for value in invalid_values:
        assert parse_reference_range(value).valid is False


@pytest.mark.parametrize(
    ("operator", "ref_low", "ref_high"),
    [
        ("<", None, 50),
        ("<=", None, 50),
        (">", 40, None),
        (">=", 40, None),
        ("≤", None, 50),
        ("≥", 40, None),
    ],
)
def test_threshold_operator_accepts_matching_boundary(
    conn, source_id, operator, ref_low, ref_high
):
    range_id = add_reference_range(
        conn=conn,
        source_id=source_id,
        canonical_test="Glucose",
        record_type="decision_limit",
        unit="mg/dL",
        threshold_operator=operator,
        ref_low=ref_low,
        ref_high=ref_high,
    )

    assert range_id is not None

@pytest.mark.parametrize(
    ("operator", "ref_low", "ref_high"),
    [
        ("<", 40, None),
        ("<", 40, 50),
        ("<=", 40, None),
        (">", None, 50),
        (">", 40, 50),
        (">=", None, 50),
    ],
)
def test_threshold_operator_rejects_mismatched_boundary(
    conn, source_id, operator, ref_low, ref_high
):
    with pytest.raises(ValueError):
        add_reference_range(
            conn=conn,
            source_id=source_id,
            canonical_test="Glucose",
            record_type="decision_limit",
            unit="mg/dL",
            threshold_operator=operator,
            ref_low=ref_low,
            ref_high=ref_high,
        )



def test_failed_migration_rolls_back_and_restores_foreign_keys(tmp_path):
    db_path = tmp_path / "failed_migration.db"
    conn = get_connection(db_path)

    try:
        conn.execute("PRAGMA foreign_keys = OFF")

        conn.execute("""
            CREATE TABLE reference_sources (
                source_id INTEGER PRIMARY KEY,
                organization TEXT NOT NULL,
                document_title TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_url TEXT NOT NULL,
                accessed_on TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE reference_ranges (
                            range_id INTEGER PRIMARY KEY AUTOINCREMENT,
                            source_id INTEGER NOT NULL
                                REFERENCES reference_sources(source_id)
                                ON DELETE RESTRICT,
                            canonical_test TEXT NOT NULL,
                            record_type TEXT NOT NULL CHECK (
                                record_type IN (
                                    'reference_interval',
                                    'decision_limit',
                                    'critical_threshold'
                                )
                            ),
                            specimen_type TEXT,
                            unit TEXT NOT NULL,
                            ref_low REAL,
                            ref_high REAL,
                            low_inclusive INTEGER NOT NULL DEFAULT 1,
                            high_inclusive INTEGER NOT NULL DEFAULT 1,
                            age_min REAL,
                            age_max REAL,
                            age_unit TEXT,
                            sex TEXT,
                            population TEXT,
                            method TEXT,
                            verification_status TEXT NOT NULL DEFAULT 'Pending',
                            verified_by TEXT,
                            verified_on TEXT,
                            notes TEXT,
                            interpretation_label TEXT,
                            threshold_operator TEXT,
                            CHECK (ref_low IS NOT NULL OR ref_high IS NOT NULL)
                        )
                    """)

        conn.execute("""
            INSERT INTO reference_ranges (
                range_id, source_id, canonical_test,
                record_type, unit, ref_low, ref_high
            ) VALUES (
                1, 999, 'Hemoglobin',
                'reference_interval', 'g/dL', 12.0, 17.0
            )
        """)

        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON")

        with pytest.raises(sqlite3.IntegrityError):
            _migrate_reference_ranges_classification(conn)

        # Original table and row must survive the failed migration.
        row = conn.execute("""
            SELECT * FROM reference_ranges WHERE range_id = 1
        """).fetchone()

        assert row is not None
        assert row["source_id"] == 999

        # The legacy schema must remain unchanged.
        sql = conn.execute("""
            SELECT sql FROM sqlite_master
            WHERE type = 'table' AND name = 'reference_ranges'
        """).fetchone()["sql"]

        assert "classification_category" not in sql

        # Foreign-key enforcement must be restored.
        assert conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0] == 1

    finally:
        conn.close()
