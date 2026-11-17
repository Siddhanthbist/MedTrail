# Patient model: It just holds data, and no database code
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Any, Mapping, Optional


@dataclass
class Patient:
    display_name: str
    patient_id: Optional[int] = None  # Will show None until saved in the database
    date_of_birth: Optional[str] = None  # Format is YYYY-MM-DD
    sex: Optional[str] = None

    def __post_init__(self) -> None:
        # The name cannot be empty
        if not self.display_name or not str(self.display_name).strip():
            raise ValueError("display_name must be a non-empty string")
        self.display_name = str(self.display_name).strip()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Patient":
        # It ignore keys that are not Patient fields
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})

    @classmethod
    def from_row(cls, row: Mapping[str, Any]) -> "Patient":
        # It builds a Patient from a database row
        return cls.from_dict(dict(row))