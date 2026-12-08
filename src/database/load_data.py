# load_data module:It saves extracted lab data into the database and loads it backfor the app
# save_report_data :It saves one report and its measurements and there are no duplicates it skips them
# load_* functions :It gives pandas DataFrames or counts to the Streamlit pages
from __future__ import annotations
import os
import re
from typing import Optional
import pandas as pd
from src.extraction.table_extractor import extract_all_reports
from src.normalization.name_matcher import match_test_name
from src.normalization.unit_normalizer import normalize_unit

from src.database.database import (
    connect,
    delete_report,
    find_patient,
    find_report,
    get_measurements,
    get_measurements_by_patient_and_test,
    get_reports,
    insert_measurements,
    insert_patient,
    insert_report,
)
from src.database.measurement import Measurement
from src.database.patient import Patient
from src.database.report import Report

#Every report belongs to this one sample patient for now
DEFAULT_PATIENT_NAME = "Jordan Sample"

#This are the columns of the tables sent to the Streamlit pages
MEASUREMENT_COLUMNS = [
    "measurement_id", "report_id", "patient_id", "report_date", "source_file",
    "lab_name", "page_number", "raw_test_name", "raw_value", "raw_unit",
    "raw_reference_range", "raw_flag", "canonical_test", "canonical_value",
    "canonical_unit", "ref_low", "ref_high", "status", "confidence",
    "needs_review",
]


#This are the helper functions
def _clean(value):
    if value is None:
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, str):
        return None if value.strip() in ("", "None", "nan", "NaN") else value
    return None if pd.isna(value) else value


def _to_float(value) -> Optional[float]:
    #Here "13.1" becomes 13.1, text like "<0.5" becomes None
    value = _clean(value)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_range(text) -> tuple:
    #Here "12.0 - 15.5" gives (12.0, 15.5), "<200" gives (None, 200.0), ">40" gives (40.0, None)
    text = _clean(text)
    if text is None:
        return None, None
    text = str(text).replace("\u2013", "-").replace("\u2014", "-").replace(" ", "")
    number = r"(\d+(?:\.\d+)?)"
    match = re.fullmatch(number + "-" + number, text)
    if match:
        return float(match.group(1)), float(match.group(2))
    match = re.fullmatch(r"[<\u2264]=?" + number, text)
    if match:
        return None, float(match.group(1))
    match = re.fullmatch(r"[>\u2265]=?" + number, text)
    if match:
        return float(match.group(1)), None
    return None, None


def _scale_factor(raw_value, raw_unit, canonical_value, canonical_unit):
    if raw_unit is not None and raw_unit == canonical_unit:
        return 1.0
    raw = _to_float(raw_value)
    canonical = _to_float(canonical_value)
    if not raw or canonical is None:
        return None
    return canonical / raw


def _get_status(flag, raw_value, low, high) -> Optional[str]:
    flag = _clean(flag)
    if flag is not None:
        names = {"h": "High", "high": "High", "l": "Low", "low": "Low",
                 "n": "Normal", "normal": "Normal"}
        return names.get(str(flag).strip().lower(), str(flag).strip())
    value = _to_float(raw_value)
    if value is None or (low is None and high is None):
        return None
    if low is not None and value < low:
        return "Low"
    if high is not None and value > high:
        return "High"
    return "Normal"


def _date_from_filename(name: str) -> Optional[str]:
    #Here "lab_a_2021-03-15.pdf" gives "2021-03-15"
    match = re.search(r"(\d{4}-\d{2}-\d{2})", name)
    return match.group(1) if match else None


def _lab_from_filename(name: str) -> Optional[str]:
    #Here "lab_a_2021-03-15.pdf" gives "Lab A"
    match = re.match(r"lab[_-]([a-z0-9]+)", name, re.IGNORECASE)
    return "Lab " + match.group(1).upper() if match else None


def _make_measurement(row: dict) -> Measurement:
    #Here we build one measurement from one extracted record
    raw_unit = _clean(row.get("raw_unit"))
    canonical_unit = _clean(row.get("canonical_unit"))
    low, high = _parse_range(row.get("raw_reference_range"))
    status = _get_status(row.get("raw_flag"), row.get("raw_value"), low, high)

    #The reference range is saved in the canonical unit, same as the value
    factor = _scale_factor(row.get("raw_value"), raw_unit,
                           row.get("canonical_value"), canonical_unit)
    ref_low = None if low is None or factor is None else round(low * factor, 4)
    ref_high = None if high is None or factor is None else round(high * factor, 4)

    page = _clean(row.get("page_number"))
    return Measurement(
        raw_test_name=_clean(row.get("raw_test_name")),
        page_number=None if page is None else int(page),
        raw_value=_clean(row.get("raw_value")),
        raw_unit=raw_unit,
        raw_reference_range=_clean(row.get("raw_reference_range")),
        raw_flag=_clean(row.get("raw_flag")),
        canonical_test=_clean(row.get("canonical_test")),
        canonical_value=_to_float(row.get("canonical_value")),
        canonical_unit=canonical_unit,
        ref_low=ref_low,
        ref_high=ref_high,
        status=status,
        confidence=_to_float(row.get("confidence")),
        needs_review=bool(_clean(row.get("needs_review"))),
    )


def _get_or_create_patient(conn, name: str, commit: bool = True) -> int:
    #Here we use the patient if it is already saved, otherwise we add the patient
    patient = find_patient(conn, name)
    if patient is not None:
        return patient.patient_id
    return insert_patient(conn, Patient(display_name=name), commit=commit)


def _to_dataframe(measurements: list) -> pd.DataFrame:
    #List of Measurement objects becomes a DataFrame with the standard columns
    return pd.DataFrame([m.to_dict() for m in measurements],
                        columns=MEASUREMENT_COLUMNS)


#Here are the functions which are used by the Streamlit pages

def save_report_data(records, source_file, report_date=None, lab_name=None,
                     patient_name=DEFAULT_PATIENT_NAME, is_synthetic=True,
                     db_path=None) -> dict:
    #It saves one report and all its measurements
    #Here records can be a pandas DataFrame or a list of dictionaries
    rows = records.to_dict("records") if hasattr(records, "to_dict") else list(records)
    if not rows:
        raise ValueError("There are no measurements to save")

    #Here only file name is used, so the same file is always recognized
    file_name = os.path.basename(str(source_file))

    #Build all measurements first, so a bad row stops before anything is saved
    measurements = [_make_measurement(row) for row in rows]
    pages = [m.page_number for m in measurements if m.page_number is not None]

    with connect(db_path) as conn:
        patient_id = _get_or_create_patient(conn, patient_name)

        #The same report file is not saved twice
        existing = find_report(conn, patient_id, file_name)
        if existing is not None:
            return {"status": "duplicate", "report_id": existing.report_id,
                    "measurements_saved": 0}

        report = Report(
            patient_id=patient_id,
            source_file=file_name,
            lab_name=lab_name or _lab_from_filename(file_name),
            report_date=report_date or _date_from_filename(file_name),
            page_count=max(pages) if pages else None,
            is_synthetic=is_synthetic,
        )
        report_id = insert_report(conn, report)
        try:
            saved = insert_measurements(conn, report_id, measurements)
        except Exception:
            delete_report(conn, report_id)
            raise
    return {"status": "success", "report_id": report_id, "measurements_saved": saved}


def load_all_measurements(db_path=None) -> pd.DataFrame:
    with connect(db_path) as conn:
        measurements = get_measurements(conn)
    return _to_dataframe(measurements)


def load_dashboard_stats(db_path=None) -> dict:
    with connect(db_path) as conn:
        reports = get_reports(conn)
        measurements = get_measurements(conn)
    tests = {m.canonical_test for m in measurements if m.canonical_test}
    return {
        "reports": len(reports),
        "measurements": len(measurements),
        "unique_tests": len(tests),
        "needs_review": sum(1 for m in measurements if m.needs_review),
    }


def load_patient_trends(patient_name=DEFAULT_PATIENT_NAME, canonical_test=None,
                        db_path=None) -> pd.DataFrame:
    #History of one patient, sorted by test and then by report date
    #canonical_test gives only that test, None gives all tests
    #canonical_unit stays in every row, so units are never mixed up
    with connect(db_path) as conn:
        patient = find_patient(conn, patient_name)
        if patient is None:
            return _to_dataframe([])
        if canonical_test:
            measurements = get_measurements_by_patient_and_test(
                conn, patient.patient_id, canonical_test)
        else:
            measurements = [m for m in get_measurements(conn)
                            if m.patient_id == patient.patient_id]
    data = _to_dataframe(measurements)
    data["report_date"] = pd.to_datetime(data["report_date"])
    return data.sort_values(["canonical_test", "report_date"]).reset_index(drop=True)

# Importing synthetic data
def import_all_synthetic_reports(
    patient_name=DEFAULT_PATIENT_NAME,
    db_path=None,
):
    """
    Extract, normalize, and import all synthetic PDF reports.

    Existing synthetic reports are refreshed to prevent stale records.
    Other reports, including the manual-review demo, are preserved.
    """

    records = extract_all_reports()

    if not records:
        raise ValueError("No measurements extracted from synthetic PDFs.")

    grouped = {}

    for row in records:
        grouped.setdefault(row["source_file"], []).append(row)

    summary = []


    with connect(db_path) as conn:
        try:
            with conn:
                patient_id = _get_or_create_patient(conn, patient_name, commit=False)

                for source_file, rows in sorted(grouped.items()):
                    report_date = _date_from_filename(source_file)
                    lab_name = _lab_from_filename(source_file)

                    measurements = []

                    for row in rows:
                        match = match_test_name(row["raw_test_name"])
                        canonical_test = match["canonical_test"]

                        normalized = normalize_unit(
                            canonical_test,
                            row["raw_value"],
                            row["raw_unit"],
                        )

                        needs_review = (
                            match["needs_review"]
                            or normalized["needs_review"]
                        )

                        confidence = (
                            min(match["confidence"], normalized["confidence"])
                            if canonical_test
                            and normalized["canonical_value"] is not None
                            else match["confidence"]
                        )

                        measurements.append(Measurement(
                            raw_test_name=row["raw_test_name"],
                            page_number=row["page_number"],
                            raw_value=row["raw_value"],
                            raw_unit=row["raw_unit"],
                            raw_reference_range=row["raw_reference_range"],
                            raw_flag=row["raw_flag"],
                            canonical_test=canonical_test,
                            canonical_value=normalized["canonical_value"],
                            canonical_unit=normalized["canonical_unit"],
                            confidence=confidence,
                            needs_review=needs_review,
                        ))

                    existing = find_report(conn, patient_id, source_file)

                    if existing is not None:
                        delete_report(conn, existing.report_id, commit=False)

                    report = Report(
                        patient_id=patient_id,
                        source_file=source_file,
                        lab_name=lab_name,
                        report_date=report_date,
                        page_count=max(
                            (m.page_number or 0 for m in measurements),
                            default=0,
                        ) or None,
                        is_synthetic=True,
                    )

                    report_id = insert_report(conn, report, commit=False)
                    saved = insert_measurements(
                        conn, report_id, measurements, commit=False)

                    summary.append({
                        "source_file": source_file,
                        "measurements_saved": saved,
                        "needs_review": sum(
                            1 for m in measurements if m.needs_review
                        ),
                    })

        except Exception:
            raise

    return summary
