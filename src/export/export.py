#export module:It saves the measurements as CSV file or Excel file
#Here we export the raw values from the PDF and the canonical values
#The get_*_bytes functions are made for the Streamlit download button
from __future__ import annotations

import io
from pathlib import Path

import pandas as pd

from src.analytics.trends import summarize_trends
from src.database.load_data import load_all_measurements
from src.review.review import get_review_queue


def _safe_cells(data: pd.DataFrame) -> pd.DataFrame:
    #Text starting with = or @ would be run as a formula in Excel, so a ' is put in front
    data = data.copy()
    for column in data.columns:
        if not pd.api.types.is_numeric_dtype(data[column]):
            data[column] = data[column].apply(
                lambda cell: "'" + cell
                if isinstance(cell, str) and cell.startswith(("=", "@")) else cell)
    return data


def _sheets(db_path) -> dict:
    #Here are three tables of the Excel file
    measurements = load_all_measurements(db_path)
    return {
        "Measurements": measurements,
        "Summary": summarize_trends(measurements),
        "Needs review": get_review_queue(db_path),
    }


def export_measurements_csv(path, db_path=None) -> int:
    #Here we save all measurements in one CSV file and return the number of rows
    data = load_all_measurements(db_path)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _safe_cells(data).to_csv(path, index=False)
    return len(data)


def export_measurements_excel(path, db_path=None) -> int:
    #Here we save Excel file with the sheets Measurements, Summary and Needs review
    #And then return the number of measurements
    sheets = _sheets(db_path)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, table in sheets.items():
            _safe_cells(table).to_excel(writer, sheet_name=name, index=False)
    return len(sheets["Measurements"])


def get_csv_bytes(db_path=None) -> bytes:
    #Here we get the CSV file as bytes used by Streamlit download button
    data = load_all_measurements(db_path)
    return _safe_cells(data).to_csv(index=False).encode("utf-8")


def get_excel_bytes(db_path=None) -> bytes:
    #Here we get the Excel file as bytes used by the Streamlit download button
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, table in _sheets(db_path).items():
            _safe_cells(table).to_excel(writer, sheet_name=name, index=False)
    return buffer.getvalue()