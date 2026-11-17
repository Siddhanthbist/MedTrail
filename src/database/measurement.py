# Measurement model:It has one lab value taken from a report, just holds data
# raw_ fields :It has exactly what was in the PDF 
# canonical_ fields :The standardized values used for analysis
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping, Optional

#Columns that exist in the measurements table
DB_COLUMNS = (
    "measurement_id",
    "report_id",
    "page_number",
    "raw_test_name",
    "raw_value",
    "raw_unit",
    "raw_reference_range",
    "raw_flag",
    "canonical_test",
    "canonical_value",
    "canonical_unit",
    "ref_low",
    "ref_high",
    "status",
    "confidence",
    "needs_review",
)


@dataclass
class Measurement:
    raw_test_name: str
    measurement_id: Optional[int] = None  #Will show None until saved in the database
    patient_id: Optional[int] = None
    source_file: Optional[str] = None
    report_date: Optional[str] = None
    lab_name: Optional[str] = None
    report_id: Optional[int] = None
    page_number: Optional[int] = None
    raw_value: Optional[str] = None  #Kept as text, like "14.0" or "<0.5"
    raw_unit: Optional[str] = None
    raw_reference_range: Optional[str] = None
    raw_flag: Optional[str] = None
    canonical_test: Optional[str] = None 
    canonical_value: Optional[float] = None
    canonical_unit: Optional[str] = None
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    status: Optional[str] = None
    confidence: Optional[float] = None 
    needs_review: bool = False

    def __post_init__(self) -> None:
        #The test name cannot be empty
        if not self.raw_test_name or not str(self.raw_test_name).strip():
            raise ValueError("raw_test_name must be a non-empty string")
        #Confidence must be between 0 and 1
        if self.confidence is not None and not 0.0 <= float(self.confidence) <= 1.0:
            raise ValueError("confidence must be between 0 and 1")
        if self.raw_value is not None:
            self.raw_value = str(self.raw_value)
        self.needs_review = bool(self.needs_review)

    def to_dict(self) -> dict[str, Any]:
        #For all fields
        return asdict(self)

    def to_db_dict(self) -> dict[str, Any]:
        #For fields that are columns in the database table
        d = asdict(self)
        return {k: d[k] for k in DB_COLUMNS}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Measurement":
        #Ignore keys that are not Measurement fields
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Measurement":
        #Build a Measurement from a database row
        return cls.from_dict(dict(row))