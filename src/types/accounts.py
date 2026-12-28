# src/types/accounts.py — i movimenti di un conto, e la spesa per mese
import datetime as dt
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticCustomError

from src.types.categorize import solo_cifre_e_punto


def non_zero(v: Decimal) -> Decimal:
    if v == 0:
        raise PydanticCustomError("amount_zero", "un importo diverso da zero")
    return v


class MovementIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    booking_date: dt.date
    description: str = Field(min_length=1, max_length=200)
    amount: Annotated[
        Decimal,
        Field(max_digits=11, decimal_places=2, description="Negativo se è un'uscita"),
        BeforeValidator(solo_cifre_e_punto),
        AfterValidator(non_zero),
    ]


class MovementRegistered(BaseModel):
    id: str
    booking_date: dt.date
    description: str
    amount: Decimal
    balance: Decimal = Field(description="Il saldo del conto dopo questo movimento")


class MovementOut(BaseModel):
    booking_date: dt.date
    description: str
    amount: Decimal  # nel JSON esce come stringa, "-87.40": un importo non passa da un float
    owner: str  # l'intestatario del conto, dalla JOIN


class MonthlySpending(BaseModel):
    month: str  # "2026-07"
    spent: Decimal


class Spending(BaseModel):
    account_id: str
    date_from: dt.date
    date_to: dt.date
    months: list[MonthlySpending]
    total: Decimal
