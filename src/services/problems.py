# src/services/problems.py — un errore di validazione, detto a chi ha scritto il dato
# Lo usano sia il 422 di una richiesta sia le righe del file: è per questo che si leggono uguali.
# Non sa niente di HTTP: si può chiamare anche da uno script.
import json

from pydantic_core import ErrorDetails

from src.types.categorize import FORMA_VALUTA
from src.types.error import FieldProblem

MAX_RICEVUTO = 40  # quanto basta a ritrovare il valore nel file, senza rimandarlo indietro intero

DATA = "una data che esiste, scritta AAAA-MM-GG, per esempio 2026-09-01"
NUMERO = "un numero con il punto per i decimali, per esempio 87.40"

# Dal tipo di errore di Pydantic a cosa ci si aspettava. I limiti fra graffe li riempie il vincolo
# dichiarato nel modello: se domani max_length cambia, cambia anche il messaggio.
ATTESI = {
    "missing": "un valore: il campo è obbligatorio",
    "json_invalid": "un corpo scritto in JSON valido",
    "model_attributes_type": "un oggetto JSON, fra parentesi graffe",
    "string_type": "un testo",
    "string_unicode": "un testo senza caratteri danneggiati",
    "string_too_short": "un testo di almeno {min_length} caratteri",
    "string_too_long": "un testo di al massimo {max_length} caratteri",
    "greater_than": "un numero maggiore di {gt}",
    "decimal_type": NUMERO,
    "decimal_parsing": NUMERO,
    "finite_number": NUMERO,
    "date_format": DATA,  # il nostro, in MovementRow
    "date_parsing": DATA,
    "date_from_datetime_parsing": DATA,
}
# Un'espressione regolare non si mostra a un ufficio: ogni forma ha la sua frase
FORME = {FORMA_VALUTA: "tre lettere maiuscole, per esempio EUR"}


def anteprima(testo: str) -> str:
    """L'inizio di quello che c'era. I caratteri che non si possono riscrivere diventano «?»."""
    corto = testo if len(testo) <= MAX_RICEVUTO else testo[:MAX_RICEVUTO] + "…"
    return corto.encode("utf-8", "replace").decode("utf-8")


def _ricevuto(e: ErrorDetails) -> str | None:
    if e["type"] in ("missing", "json_invalid"):
        return None  # qui Pydantic dà l'oggetto che sta intorno, non il valore del campo
    valore = e["input"]
    if isinstance(valore, str):
        return anteprima(valore)
    if isinstance(valore, list):
        return "[…]"
    if isinstance(valore, dict):
        return "{…}"
    return anteprima(json.dumps(valore, default=str))  # true e null, come li ha scritti lui


def _atteso(e: ErrorDetails) -> str:
    ctx = e.get("ctx", {})
    if e["type"] == "string_pattern_mismatch":
        return FORME.get(ctx["pattern"], f"un testo nella forma {ctx['pattern']}")
    if e["type"] == "string_too_short" and ctx["min_length"] == 1:
        return "un testo non vuoto"
    if e["type"] == "value_error" and "UploadFile" in e["msg"]:
        return "un file, non un testo (con curl: file=@estratto.csv)"
    if e["type"] not in ATTESI:
        return e["msg"]  # un tipo che la tabella non conosce resta in inglese, ma non sparisce
    return ATTESI[e["type"]].format_map(ctx)


def traduci(e: ErrorDetails, campo: str) -> FieldProblem:
    return FieldProblem(field=campo, received=_ricevuto(e), expected=_atteso(e))


def in_parole(p: FieldProblem) -> str:
    """Lo stesso problema in una riga, per chi legge e non per chi programma."""
    if p.received is None:
        trovato = "manca"
    elif not p.received.strip():
        trovato = "è vuoto"
    else:
        trovato = f"c'è «{p.received}»"
    return f"{p.field}: {trovato}, serve {p.expected}"
