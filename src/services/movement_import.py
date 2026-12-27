# src/services/movement_import.py — il CSV riga per riga: ogni riga importata o spiegata
import csv

from pydantic import ValidationError

from src.exceptions import InvalidFileError
from src.services.problems import anteprima, in_parole, traduci
from src.types.error import FieldProblem
from src.types.movements import ImportProblem, ImportResult, MovementRow

INTESTAZIONE = ["date", "description", "amount", "currency"]


def scarta(numero: int, dettagli: list[FieldProblem]) -> ImportProblem:
    """Tutti i campi che non vanno, non solo il primo: la riga si corregge una volta sola."""
    return ImportProblem(
        row=numero, reason="; ".join(in_parole(d) for d in dettagli), details=dettagli
    )


def problema_di_riga(ricevuto: str, atteso: str) -> FieldProblem:
    """Quando la riga non si divide nemmeno in campi, il campo che non va è la riga."""
    return FieldProblem(field="riga", received=ricevuto, expected=atteso)


def importa_csv(contenuto: bytes) -> ImportResult:
    if not contenuto.strip():
        raise InvalidFileError("Il file è vuoto")
    try:
        testo = contenuto.decode("utf-8-sig")  # -sig: toglie il BOM che Excel mette in testa
    except UnicodeDecodeError:
        raise InvalidFileError("Il file non è testo UTF-8: non è un CSV") from None

    # Un movimento per riga del file, e ogni riga si legge da sola: una virgoletta aperta e mai
    # chiusa, o un campo oltre il limite del modulo csv, rovinano la loro riga e non le successive
    righe = [r.rstrip("\r") for r in testo.split("\n")]
    if next(csv.reader(righe[:1]), []) != INTESTAZIONE:
        raise InvalidFileError(f"L'intestazione deve essere {','.join(INTESTAZIONE)}")

    importate, problemi = 0, []
    for numero, linea in enumerate(righe[1:], start=2):  # la riga nel file: la 1 è l'intestazione
        if not linea.strip():
            continue  # una riga vuota non è un movimento
        try:
            campi = next(csv.reader([linea], strict=True))
        except csv.Error:  # sollevato nel codice: se nessuno lo cattura, è un 500
            atteso = "una riga CSV leggibile: virgolette chiuse e nessun campo smisurato"
            problemi.append(scarta(numero, [problema_di_riga(anteprima(linea), atteso)]))
            continue
        if len(campi) != len(INTESTAZIONE):
            # i casi più comuni: 12,50 senza virgolette fa un campo in più, il «;» ne fa uno solo
            quanti = "1 campo" if len(campi) == 1 else f"{len(campi)} campi"
            atteso = f"{len(INTESTAZIONE)} campi ({','.join(INTESTAZIONE)}), separati da virgola"
            problemi.append(scarta(numero, [problema_di_riga(quanti, atteso)]))
            continue
        try:
            MovementRow.model_validate(dict(zip(INTESTAZIONE, campi, strict=True)))
        except ValidationError as e:  # costruito nel codice: se nessuno lo cattura, è un 500
            dettagli = [traduci(d, ".".join(str(p) for p in d["loc"])) for d in e.errors()]
            problemi.append(scarta(numero, dettagli))
            continue
        importate += 1
    return ImportResult(imported_count=importate, problems=problemi)
