# src/types/categorize.py — il contratto della categorizzazione
import re
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticKnownError

Category = Literal["UTILITIES", "GROCERIES", "TRANSPORT", "RESTAURANTS", "ENTERTAINMENT", "OTHER"]
FORMA_VALUTA = r"^[A-Z]{3}$"  # una sola, per il singolo movimento e per la riga del file


def solo_cifre_e_punto(v: object) -> object:
    # Decimal legge i numeri come li scrive Python: «1_000» sarebbe 1000, e «1.23457E+05», che
    # Excel scrive al posto di 123456.78, sarebbe 123457. In un estratto sono righe sbagliate.
    if isinstance(v, str) and not re.fullmatch(r"[+-]?[0-9.]+", v.strip()):
        raise PydanticKnownError("decimal_parsing")
    return v


# uno solo, per il singolo movimento e per la riga del file
Importo = Annotated[Decimal, Field(gt=0), BeforeValidator(solo_cifre_e_punto)]


class CategorizeRequest(BaseModel):
    # gli spazi ai bordi si tolgono prima dei vincoli: «   » non passa per una descrizione
    model_config = ConfigDict(str_strip_whitespace=True)

    description: str = Field(min_length=1, max_length=200, description="Il testo del movimento")
    amount: Importo = Field(description="L'importo, maggiore di zero")
    currency: str = Field(default="EUR", pattern=FORMA_VALUTA, description="Tre lettere, es. EUR")


class CategorizeResponse(BaseModel):
    category: Category = Field(description="La categoria, una sola fra le sei ammesse")
    subcategory: str = Field(description="Un'etichetta più precisa, per esempio ENERGY o FUEL")
    confidence: float = Field(ge=0.0, le=1.0, description="Quanto è sicura la scelta, da 0 a 1")
    reasoning: str = Field(description="Una o due frasi che spiegano la scelta")
