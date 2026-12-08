
import pytest

from src.database.database import get_connection, initialize_database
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
