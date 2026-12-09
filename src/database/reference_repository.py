
"""Database operations for MedTrail's clinical reference library."""

import sqlite3
from datetime import date, datetime
from typing import Optional


VALID_STATUSES = {
    "Pending",
    "Verified",
    "Not Applicable",
    "Conflicting Evidence",
    "Rejected",
}

VALID_RECORD_TYPES = {
    "reference_interval",
    "decision_limit",
    "critical_threshold",
    "classification_category",
}

VALID_THRESHOLD_OPERATORS = {"<", "<=", ">", ">=", "≤", "≥"}

def add_reference_source(
    conn: sqlite3.Connection,
    organization: str,
    document_title: str,
    source_type: str,
    source_url: str,
    publication_date: Optional[str] = None,
    version: Optional[str] = None,
    notes: Optional[str] = None,
) -> int:
    """Save a source document and return its ID."""

    if not organization or not organization.strip():
        raise ValueError("Organization is required.")

    if not document_title or not document_title.strip():
        raise ValueError("Document title is required.")

    if not source_type or not source_type.strip():
        raise ValueError("Source type is required.")

    if not source_url or not source_url.strip():
        raise ValueError("Source URL is required.")

    accessed_on = date.today().isoformat()

    with conn:
        cursor = conn.execute(
            """
            INSERT INTO reference_sources (
                organization,
                document_title,
                source_type,
                source_url,
                publication_date,
                version,
                accessed_on,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                organization.strip(),
                document_title.strip(),
                source_type.strip(),
                source_url.strip(),
                publication_date,
                version,
                accessed_on,
                notes,
            ),
        )

    return cursor.lastrowid


def add_reference_range(
    conn: sqlite3.Connection,
    source_id: int,
    canonical_test: str,
    record_type: str,
    unit: str,
    interpretation_label: Optional[str] = None,
    threshold_operator: Optional[str] = None,
    ref_low: Optional[float] = None,
    ref_high: Optional[float] = None,
    low_inclusive: bool = True,
    high_inclusive: bool = True,
    specimen_type: Optional[str] = None,
    age_min: Optional[float] = None,
    age_max: Optional[float] = None,
    age_unit: Optional[str] = None,
    age_min_unit: Optional[str] = None,
    age_max_unit: Optional[str] = None,
    sex: Optional[str] = None,
    population: Optional[str] = None,
    method: Optional[str] = None,
    notes: Optional[str] = None,
) -> int:
    """Save a sourced interval or threshold as Pending."""

    if record_type not in VALID_RECORD_TYPES:
        raise ValueError("Invalid reference record type.")

    if not canonical_test or not canonical_test.strip():
        raise ValueError("Canonical test is required.")

    if not unit or not unit.strip():
        raise ValueError("Unit is required.")

    if threshold_operator not in (None, *VALID_THRESHOLD_OPERATORS):
        raise ValueError("Invalid threshold operator.")

    if ref_low is None and ref_high is None:
        raise ValueError("At least one reference boundary is required.")

    if ref_low is not None and ref_high is not None:
        if ref_low > ref_high:
            raise ValueError("Lower boundary cannot exceed upper boundary.")

    if age_min is not None and age_max is not None:
        if age_min > age_max:
            raise ValueError("Minimum age cannot exceed maximum age.")

    if record_type in {"decision_limit", "critical_threshold"}:
        if threshold_operator is None:
            raise ValueError(
                f"{record_type} requires a threshold operator."
            )

    if threshold_operator in {"<", "<=", "≤"}:
        if ref_high is None or ref_low is not None:
            raise ValueError(
                "Upper-bound thresholds require ref_high only."
            )

    elif threshold_operator in {">", ">=", "≥"}:
        if ref_low is None or ref_high is not None:
            raise ValueError(
                "Lower-bound thresholds require ref_low only."
            )

    if record_type == "classification_category":
        if not interpretation_label:
            raise ValueError("Classification categories require an interpretation label.")

    with conn:
        cursor = conn.execute(
            """
            INSERT INTO reference_ranges (
                source_id,
                canonical_test,
                record_type,
                interpretation_label,
                threshold_operator,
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
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                'Pending', ?
                )
            """,
            (
                source_id,
                canonical_test.strip(),
                record_type,
                interpretation_label,
                threshold_operator,
                specimen_type,
                unit.strip(),
                ref_low,
                ref_high,
                int(low_inclusive),
                int(high_inclusive),
                age_min,
                age_max,
                age_unit,
                age_min_unit or age_unit,
                age_max_unit or age_unit,
                sex,
                population,
                method,
                notes,
            ),
        )

        range_id = cursor.lastrowid

        conn.execute(
            """
            INSERT INTO reference_range_audit (
                range_id,
                action,
                new_status,
                reason,
                changed_on
            )
            VALUES (?, 'Created', 'Pending', ?, ?)
            """,
            (
                range_id,
                "Reference record created.",
                datetime.now().isoformat(timespec="seconds"),
            ),
        )

    return range_id


def get_reference_ranges(
    conn: sqlite3.Connection,
    canonical_test: Optional[str] = None,
    verified_only: bool = True,
) -> list[sqlite3.Row]:
    """Retrieve reference records, optionally filtering by test."""

    query = """
        SELECT
            rr.*,
            rs.organization,
            rs.document_title,
            rs.source_url,
            rs.publication_date,
            rs.version
        FROM reference_ranges rr
        JOIN reference_sources rs
            ON rs.source_id = rr.source_id
        WHERE 1 = 1
    """

    params = []

    if canonical_test:
        query += " AND rr.canonical_test = ?"
        params.append(canonical_test)

    if verified_only:
        query += " AND rr.verification_status = 'Verified'"

    query += " ORDER BY rr.canonical_test, rr.range_id"

    return conn.execute(query, params).fetchall()


def update_verification_status(
    conn: sqlite3.Connection,
    range_id: int,
    new_status: str,
    reviewer: str,
    reason: str,
) -> None:
    """Update verification status and record the decision."""

    if new_status not in VALID_STATUSES:
        raise ValueError("Invalid verification status.")

    if not reviewer or not reviewer.strip():
        raise ValueError("Reviewer is required.")

    if not reason or not reason.strip():
        raise ValueError("A verification reason is required.")

    with conn:
        row = conn.execute(
            """
            SELECT verification_status
            FROM reference_ranges
            WHERE range_id = ?
            """,
            (range_id,),
        ).fetchone()

        if row is None:
            raise ValueError(
                f"Reference range {range_id} does not exist."
            )

        previous_status = row["verification_status"]
        today = date.today().isoformat()

        conn.execute(
            """
            UPDATE reference_ranges
            SET verification_status = ?,
                verified_by = ?,
                verified_on = ?
            WHERE range_id = ?
            """,
            (new_status, reviewer.strip(), today, range_id),
        )

        action = (
            "Verified"
            if new_status == "Verified"
            else "Rejected"
            if new_status == "Rejected"
            else "Status Changed"
        )

        conn.execute(
            """
            INSERT INTO reference_range_audit (
                range_id,
                action,
                previous_status,
                new_status,
                reviewer,
                reason,
                changed_on
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                range_id,
                action,
                previous_status,
                new_status,
                reviewer.strip(),
                reason.strip(),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
