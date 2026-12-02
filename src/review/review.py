# review module:It lists measurements that needs check and lets user fix or approve them
#Here only canonical fields can be changed, the raw values from the PDF are never changed
from __future__ import annotations

from typing import Optional

import pandas as pd

from src.database.database import connect
from src.database.load_data import load_all_measurements

#Columns are shown on the review page
REVIEW_COLUMNS = [
    "measurement_id", "source_file", "report_date", "page_number", "raw_test_name",
    "raw_value", "raw_unit", "canonical_test", "canonical_value", "canonical_unit",
    "confidence",
]


def get_review_queue(db_path=None) -> pd.DataFrame:
    data = load_all_measurements(db_path)
    queue = data[data["needs_review"] == True]
    queue = queue.sort_values("confidence", na_position="first")
    return queue[REVIEW_COLUMNS].reset_index(drop=True)


def count_needing_review(db_path=None) -> int:
    #This are number of measurements still waiting for a check
    return len(get_review_queue(db_path))


def _status_from_range(value, ref_low, ref_high) -> Optional[str]:
    #It shows Low, High or Normal from the reference range, empty when there is no range
    if value is None or (ref_low is None and ref_high is None):
        return None
    if ref_low is not None and value < ref_low:
        return "Low"
    if ref_high is not None and value > ref_high:
        return "High"
    return "Normal"


def approve_measurement(measurement_id: int, db_path=None) -> None:
    #Here user checked the measurement and it is correct as it is
    with connect(db_path) as conn:
        cursor = conn.execute(
            "UPDATE measurements SET needs_review = 0 WHERE measurement_id = ?",
            (measurement_id,),
        )
        conn.commit()
        if cursor.rowcount == 0:
            raise ValueError(f"No measurement with id {measurement_id}")


def correct_measurement(measurement_id: int, canonical_test: Optional[str] = None,
                        canonical_value: Optional[float] = None,
                        canonical_unit: Optional[str] = None, db_path=None) -> None:
    #Here user fixes the canonical fields, only the fields that are given are changed
    #After fixing the measurement does not need a review anymore
    if canonical_test is not None and not canonical_test.strip():
        raise ValueError("canonical_test cannot be empty")
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT ref_low, ref_high FROM measurements WHERE measurement_id = ?",
            (measurement_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"No measurement with id {measurement_id}")

        changes = {"needs_review": 0}
        if canonical_test is not None:
            changes["canonical_test"] = canonical_test.strip()
        if canonical_unit is not None:
            changes["canonical_unit"] = canonical_unit.strip()
        if canonical_value is not None:
            changes["canonical_value"] = float(canonical_value)
            #Here status is worked out again from the reference range
            changes["status"] = _status_from_range(
                float(canonical_value), row["ref_low"], row["ref_high"])

        assignments = ", ".join(f"{column} = ?" for column in changes)
        conn.execute(
            f"UPDATE measurements SET {assignments} WHERE measurement_id = ?",
            (*changes.values(), measurement_id),
        )
        conn.commit()