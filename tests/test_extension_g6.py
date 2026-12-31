import asyncio
import time
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from src.api.advice import get_rewriter, limiter
from src.config import settings
from src.db.session import AsyncSessionLocal, engine
from src.llm.embedding_client import EmbeddingClient
from src.llm.factory import get_embedder, get_llm_provider
from src.llm.rewriter import QueryRewriter
from src.llm.types import LLMResponse, Message, ToolSpec
from src.main import app
from src.services.ingest_service import IngestService
from src.services.rag_service import SENZA_RISCRITTURA, RAGService
from tests.finti import ModelloFisso, embedder_finto
from tests.test_g6 import indice_vuoto, override_ripristinati  # noqa: F401


@pytest.fixture(autouse=True)
async def connessioni_chiuse(indice_vuoto: None) -> AsyncIterator[None]:  # noqa: F811
    yield
    await engine.dispose()


class ModelloFermo(ModelloFisso):
    async def complete(
        self, messages: list[Message], max_tokens: int = 500, tools: list[ToolSpec] | None = None
    ) -> LLMResponse:
        await asyncio.sleep(30)
        return await super().complete(messages, max_tokens, tools)


class EmbedderFermo(EmbeddingClient):
    async def embed_one(self, text: str) -> list[float]:
        await asyncio.sleep(30)
        return await super().embed_one(text)


async def test_ogni_fase_ferma_si_interrompe_e_la_risposta_lo_dice(
    monkeypatch: pytest.MonkeyPatch,
):
    async with AsyncSessionLocal() as s:
        await IngestService(s, embedder_finto()).ingest(
            "commissioni", "# Bonifici\nIl bonifico istantaneo costa €1.00."
        )
    monkeypatch.setattr(RAGService, "TIMEOUT_RISCRITTURA_S", 0.2)
    monkeypatch.setattr(RAGService, "TIMEOUT_EMBEDDING_S", 0.2)
    app.dependency_overrides[get_llm_provider] = lambda: ModelloFisso("Costa €1.00 [fonte-1].")
    app.dependency_overrides[get_rewriter] = lambda: QueryRewriter(ModelloFermo("x"), "PROMPT")
    limiter.reset()
    domanda = {"question": "quanto costa il bonifico istantaneo"}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        inizio = time.perf_counter()
        saltata = await c.post("/api/ai/advice", json=domanda)
        app.dependency_overrides[get_embedder] = lambda: EmbedderFermo(
            embedder_finto().client, settings.embedding_model
        )
        senza_vettore = await c.post("/api/ai/advice", json=domanda)
        durata = time.perf_counter() - inizio

    assert saltata.status_code == 200
    assert saltata.json()["answer"] == f"{SENZA_RISCRITTURA}\n\nCosta €1.00 [fonte-1]."
    assert saltata.json()["rewritten_query"] == domanda["question"]
    assert senza_vettore.status_code == 502
    assert senza_vettore.json()["error"] == "LLM_PROVIDER_ERROR"
    assert durata < 5
