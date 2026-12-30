import math
from collections.abc import AsyncIterator

import pytest

from src.db.models import DocumentChunk
from src.db.session import AsyncSessionLocal, engine
from src.services.retrieval_service import RetrievalService
from tests.test_g5 import indice_vuoto  # noqa: F401


@pytest.fixture(autouse=True)
async def connessioni_chiuse(indice_vuoto: None) -> AsyncIterator[None]:  # noqa: F811
    yield
    await engine.dispose()


def direzione(gradi: float) -> list[float]:
    angolo = math.radians(gradi)
    return [math.cos(angolo), math.sin(angolo)] + [0.0] * 766


def passaggio(numero: int, testo: str, gradi: float) -> DocumentChunk:
    return DocumentChunk(
        document_id="procedure_sportello",
        chunk_index=numero,
        content=testo,
        embedding=direzione(gradi),
    )


async def test_il_codice_trova_il_passaggio_che_il_significato_perde():
    domanda = direzione(0)
    async with AsyncSessionLocal() as s:
        s.add_all([passaggio(i, f"PS-10{i} Procedura di sportello", i * 5) for i in range(1, 7)])
        s.add(passaggio(7, "PS-114 Blocco della carta di debito", 90))
        await s.commit()

        ricerca = RetrievalService(s)
        solo_significato = await ricerca.search(domanda)
        con_codice = await ricerca.search_ibrida("Cosa prevede la PS-114?", domanda)
        senza_codice = await ricerca.search_ibrida("Cosa prevede la procedura?", domanda)
        codice_inesistente = await ricerca.search_ibrida("Cosa prevede la PS-999?", domanda)

    assert len(solo_significato) == 5
    assert all("PS-114" not in p.content for p in solo_significato)
    assert con_codice[0].content.startswith("PS-114") and len(con_codice) == 5
    assert senza_codice == codice_inesistente == solo_significato
