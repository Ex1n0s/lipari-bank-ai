# src/types/movements.py — una riga dell'estratto, e l'esito dell'importazione
import datetime as dt
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from src.types.categorize import FORMA_VALUTA, Importo
from src.types.error import FieldProblem


class MovementRow(BaseModel):
    """Una riga del CSV: le stesse regole del singolo movimento, più la data."""

    model_config = ConfigDict(str_strip_whitespace=True)

    date: dt.date
    description: str = Field(min_length=1, max_length=200)
    amount: Importo
    currency: str = Field(pattern=FORMA_VALUTA)

    @field_validator("date", mode="before")
    @classmethod
    def solo_aaaa_mm_gg(cls, v: object) -> object:
        # Da solo Pydantic accetterebbe anche "1756684800" (un timestamp: il 2025-09-01) e
        # "2026-09-01T00:00:00": il contratto ne ammette una. Che la data esista lo controlla
        # poi il tipo: il 2026-02-30 non passa.
        if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v.strip()):
            raise PydanticCustomError("date_format", "la data va scritta AAAA-MM-GG")
        return v.strip()  # quella che si è controllata: lo spazio davanti non arriva al tipo


class ImportProblem(BaseModel):
    row: int = Field(description="Il numero di riga nel file: la 1 è l'intestazione")
    reason: str = Field(description="Il motivo in una riga, da leggere")
    details: list[FieldProblem] = Field(description="Gli stessi problemi, come nel 422")


class ImportResult(BaseModel):
    imported_count: int
    problems: list[ImportProblem]
