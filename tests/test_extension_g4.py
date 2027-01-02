import asyncio
import json
from collections.abc import AsyncIterator, MutableMapping
from decimal import Decimal
from typing import Any

import httpx2
from sqlalchemy import select

from src.db.models import ChatMessage
from src.db.session import AsyncSessionLocal
from src.main import app
from tests.finti import stream_openai
from tests.test_g3 import tabelle_vuote  # noqa: F401
from tests.test_g4 import client_con, override_ripristinati  # noqa: F401


class ModelloLento(httpx2.AsyncByteStream):
    def __init__(self, intero: str, pagina_chiusa: asyncio.Event) -> None:
        self.primo, self.resto = intero.split("\n\n", 1)
        self.pagina_chiusa = pagina_chiusa

    async def __aiter__(self) -> AsyncIterator[bytes]:
        yield f"{self.primo}\n\n".encode()
        await self.pagina_chiusa.wait()
        yield self.resto.encode()


async def leggi_un_pezzo_e_chiudi(corpo: dict[str, str]) -> list[bytes]:
    da_mandare = [{"type": "http.request", "body": json.dumps(corpo).encode(), "more_body": False}]
    arrivati: list[bytes] = []
    primo_arrivato = asyncio.Event()

    async def receive() -> dict[str, Any]:
        if da_mandare:
            return da_mandare.pop()
        await primo_arrivato.wait()
        return {"type": "http.disconnect"}

    async def send(messaggio: MutableMapping[str, Any]) -> None:
        if messaggio.get("body"):
            arrivati.append(messaggio["body"])
            primo_arrivato.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/api/ai/chat/stream",
        "raw_path": b"/api/ai/chat/stream",
        "query_string": b"",
        "root_path": "",
        "headers": [(b"host", b"test"), (b"content-type", b"application/json")],
        "client": ("test", 1),
        "server": ("test", 80),
    }
    await app(scope, receive, send)
    return arrivati


async def test_se_la_pagina_si_chiude_la_risposta_e_il_costo_restano():
    pagina_chiusa = asyncio.Event()
    intero = stream_openai(["Il saldo ", "di Paolo ", "è 48.200 euro."]).text

    def gestore(r: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            200,
            stream=ModelloLento(intero, pagina_chiusa),
            headers={"content-type": "text/event-stream"},
        )

    client_con(gestore)
    arrivati = await leggi_un_pezzo_e_chiudi({"session_id": "new", "message": "Saldo?"})
    pagina_chiusa.set()

    salvati: list[ChatMessage] = []
    for _ in range(40):
        async with AsyncSessionLocal() as s:
            salvati = list(await s.scalars(select(ChatMessage).order_by(ChatMessage.seq)))
        if salvati:
            break
        await asyncio.sleep(0.05)

    assert len(arrivati) == 1 and b"Il saldo" in arrivati[0]
    assert [m.content for m in salvati] == ["Saldo?", "Il saldo di Paolo è 48.200 euro."]
    assert salvati[1].tokens == 92 and salvati[1].cost_eur == Decimal("0.000018")
