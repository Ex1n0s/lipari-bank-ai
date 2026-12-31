#la ricerca vettoriale sui passaggi dei documenti
import re

from pydantic import BaseModel
from sqlalchemy import text as sql
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.acl import visible_to

SOGLIA_PREDEFINITA = 0.35  # da tarare sui propri documenti: non è un numero universale
CODICE = re.compile(r"\b(?=[\w-]*\d)[A-Za-z][\w-]*|\b[A-Z]{2,}\b")
CANDIDATI = 20
K_RRF = 60


class RetrievalResult(BaseModel):
    chunk_id: str
    document_id: str
    content: str
    similarity: float


def codici(domanda: str) -> list[str]:
    trovati = dict.fromkeys(CODICE.findall(domanda))
    return [t for t in trovati if re.search(r"\d", t) or not domanda.isupper()]


def fondi(*elenchi: list[RetrievalResult]) -> list[RetrievalResult]:
    passaggi: dict[str, RetrievalResult] = {}
    punti: dict[str, float] = {}
    for elenco in elenchi:
        for posto, p in enumerate(elenco, start=1):
            passaggi.setdefault(p.chunk_id, p)
            punti[p.chunk_id] = punti.get(p.chunk_id, 0.0) + 1 / (K_RRF + posto)
    return sorted(passaggi.values(), key=lambda p: punti[p.chunk_id], reverse=True)


class RetrievalService:
    """La ricerca vettoriale sui passaggi dei documenti."""

    SQL = sql(
        """
        SELECT id, document_id, content,
               1 - (embedding <=> CAST(:q AS vector)) AS similarity
        FROM document_chunks
        WHERE 1 - (embedding <=> CAST(:q AS vector)) >= :soglia
        ORDER BY embedding <=> CAST(:q AS vector)
        LIMIT :k
        """
    )

    SQL_SCANSIONE = sql("SET LOCAL hnsw.iterative_scan = strict_order")

    SQL_PER_RUOLO = sql(
        """
        SELECT id, document_id, content,
               1 - (embedding <=> CAST(:q AS vector)) AS similarity
        FROM document_chunks
        WHERE 1 - (embedding <=> CAST(:q AS vector)) >= :soglia
          AND visibility = ANY(:livelli)
        ORDER BY embedding <=> CAST(:q AS vector)
        LIMIT :k
        """
    )

    SQL_CODICI = sql(
        """
        SELECT id, document_id, content,
               1 - (embedding <=> CAST(:q AS vector)) AS similarity
        FROM document_chunks, websearch_to_tsquery('simple', :codici) AS cercati
        WHERE ricerca @@ cercati
          AND visibility = ANY(:livelli)
        ORDER BY ts_rank(ricerca, cercati) DESC, embedding <=> CAST(:q AS vector)
        LIMIT :k
        """
    )

    def __init__(self, session: AsyncSession, soglia: float = SOGLIA_PREDEFINITA) -> None:
        self.session = session
        self.soglia = soglia

    async def release(self) -> None:
        await self.session.close()

    async def search(self, query_vec: list[float], top_k: int = 5) -> list[RetrievalResult]:
        """I passaggi più vicini al vettore della domanda, dal più vicino.

        Prende il **vettore**, non la domanda: vettorizzare è compito di chi chiama, e
        così la stessa ricerca serve l'advisor e gli eval del Giorno 9 senza pagare un
        embedding che qualcuno ha già fatto.

        Sotto la soglia non torna niente: una lista vuota è una risposta, e il chiamante
        deve poterla distinguere da cinque passaggi irrilevanti.
        """
        righe = await self.session.execute(
            self.SQL, {"q": str(query_vec), "k": top_k, "soglia": self.soglia}
        )
        return [
            RetrievalResult(
                chunk_id=str(r.id),
                document_id=r.document_id,
                content=r.content,
                similarity=float(r.similarity),
            )
            for r in righe
        ]

    async def search_ibrida(
        self, domanda: str, query_vec: list[float], top_k: int = 5
    ) -> list[RetrievalResult]:
        vicini = await self.search(query_vec, CANDIDATI)
        esatti = await self._per_codice(codici(domanda), query_vec, visible_to("admin"))
        return fondi(esatti, vicini)[:top_k]

    async def search_ibrida_for_user(
        self, domanda: str, query_vec: list[float], role: str, top_k: int = 5
    ) -> list[RetrievalResult]:
        vicini = await self.search_for_user(query_vec, role, CANDIDATI, self.soglia)
        esatti = await self._per_codice(codici(domanda), query_vec, visible_to(role))
        return fondi(esatti, vicini)[:top_k]

    async def _per_codice(
        self, cercati: list[str], query_vec: list[float], livelli: list[str]
    ) -> list[RetrievalResult]:
        if not cercati:
            return []
        parole = " OR ".join(f'"{c}"' for c in cercati)
        righe = await self.session.execute(
            self.SQL_CODICI,
            {"q": str(query_vec), "codici": parole, "k": CANDIDATI, "livelli": livelli},
        )
        return [
            RetrievalResult(
                chunk_id=str(r.id),
                document_id=r.document_id,
                content=r.content,
                similarity=float(r.similarity),
            )
            for r in righe
        ]

    async def search_for_user(
        self,
        query_vec: list[float],
        role: str,
        top_k: int = 5,
        soglia: float = SOGLIA_PREDEFINITA,
    ) -> list[RetrievalResult]:
        """I passaggi più vicini FRA QUELLI che questo ruolo può vedere.

        Il filtro sui livelli sta DENTRO la query, non dopo: il database non deve
        nemmeno restituire i passaggi che questo ruolo non può vedere.
        """
        await self.session.execute(self.SQL_SCANSIONE)
        righe = await self.session.execute(
            self.SQL_PER_RUOLO,
            {"q": str(query_vec), "k": top_k, "soglia": soglia, "livelli": visible_to(role)},
        )
        return [
            RetrievalResult(
                chunk_id=str(r.id),
                document_id=r.document_id,
                content=r.content,
                similarity=float(r.similarity),
            )
            for r in righe
        ]
