#i vettori, dallo stesso modello per documenti e domande
import openai
from openai import AsyncOpenAI

from src.exceptions import LLMProviderError

PREFISSI = {"nomic-embed-text": ("search_document: ", "search_query: ")}


class EmbeddingClient:
    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        self.client = client  # lo stesso della factory: un pool di connessioni per processo
        self.model = model
        self.documento, self.domanda = PREFISSI.get(model.split(":")[0], ("", ""))

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """I vettori di più testi in una chiamata, nello stesso ordine dei testi."""
        return await self._vettori([self.documento + t for t in texts])

    async def embed_one(self, text: str) -> list[float]:
        return (await self._vettori([self.domanda + text]))[0]

    async def _vettori(self, texts: list[str]) -> list[list[float]]:
        try:
            response = await self.client.embeddings.create(
                model=self.model, input=texts, dimensions=768
            )
        except openai.APIError as e:  # come la chat: un guasto del fornitore è un 502, non un bug
            raise LLMProviderError("openai", str(e)) from e
        return [item.embedding for item in response.data]
