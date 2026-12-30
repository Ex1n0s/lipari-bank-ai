import asyncio
import json
from pathlib import Path

from src.config import settings
from src.db.session import AsyncSessionLocal, engine
from src.llm.factory import get_embedder
from src.services.retrieval_service import RetrievalResult, RetrievalService

DOMANDE = Path("data/domande_recupero.json")


def posto(passaggi: list[RetrievalResult], atteso: str) -> int | None:
    return next((i for i, p in enumerate(passaggi, start=1) if atteso in p.content), None)


def riga(nome: str, posti: list[int | None]) -> str:
    primi = sum(p == 1 for p in posti)
    trovati = sum(p is not None for p in posti)
    return f"  {nome:<18} al primo posto {primi:>2}, nei primi 5 {trovati:>2}, su {len(posti)}"


async def main() -> None:
    domande = json.loads(await asyncio.to_thread(DOMANDE.read_text, encoding="utf-8"))
    embedder = get_embedder()
    prima: dict[str, list[list[RetrievalResult]]] = {}
    dopo: dict[str, list[list[RetrievalResult]]] = {}
    async with AsyncSessionLocal() as session:
        ricerca = RetrievalService(session, settings.soglia_similarita)
        for d in domande:
            vettore = await embedder.embed_one(d["domanda"])
            prima.setdefault(d["tipo"], []).append(await ricerca.search(vettore))
            dopo.setdefault(d["tipo"], []).append(
                await ricerca.search_ibrida(d["domanda"], vettore)
            )
    await engine.dispose()

    for tipo in ("codice", "normale"):
        attesi = [d["passaggio"] for d in domande if d["tipo"] == tipo]
        print(f"Domande di tipo {tipo}")
        for nome, esiti in (("solo significato", prima), ("anche i codici", dopo)):
            print(riga(nome, [posto(e, a) for e, a in zip(esiti[tipo], attesi, strict=True)]))

    print("Domande senza risposta nei documenti")
    for nome, esiti in (("solo significato", prima), ("anche i codici", dopo)):
        fermate = sum(not e for e in esiti["senza risposta"])
        print(f"  {nome:<18} fermate {fermate:>2} su {len(esiti['senza risposta'])}")


if __name__ == "__main__":
    asyncio.run(main())
