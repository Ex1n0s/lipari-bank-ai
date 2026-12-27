from datetime import datetime

from pydantic import BaseModel, Field


class FieldProblem(BaseModel):
    """Un campo che non va: la stessa forma nel 422 e nelle righe scartate di un file."""

    field: str = Field(description="Il campo, col nome che ha nella richiesta o nel file")
    received: str | None = Field(description="Cosa c'era, accorciato; null se il campo mancava")
    expected: str = Field(description="Cosa ci si aspettava, in parole")


class ErrorResponse(BaseModel):
    timestamp: datetime
    status: int
    error: str
    message: str
    path: str
    details: list[FieldProblem] | None = None
