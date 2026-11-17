# Report model: It has one uploaded lab report, just holds data
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping, Optional


@dataclass
class Report:
    patient_id: int
    source_file: str  #Name of the PDF file
    report_id: Optional[int] = None  #Will show None until saved in the database
    lab_name: Optional[str] = None
    report_date: Optional[str] = None  #Format is YYYY-MM-DD
    page_count: Optional[int] = None
    is_synthetic: bool = False  #Shows True for the fake test reports
    ingested_at: Optional[str] = None  

    def __post_init__(self) -> None:
        #The file name cannot be empty
        if not self.source_file:
            raise ValueError("source_file must be a non-empty string")
        self.is_synthetic = bool(self.is_synthetic)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Report":
        #Ignore keys that are not Report fields
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Report":
        #It build a Report from a database row
        return cls.from_dict(dict(row))