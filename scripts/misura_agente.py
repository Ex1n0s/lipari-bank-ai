import asyncio
import json
import logging
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import cast

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletion
from openai.types.chat.completion_create_params import CompletionCreateParamsNonStreaming
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.deps import get_deps
from src.agents.loop import BUDGET_PER_RUN, MAX_STEPS, PREZZI_PER_1K, RunResult, run_agent
from src.agents.prompts import AGENT_SYSTEM
from src.agents.tools import build_tools_for
from src.auth.deps import UserContext
from src.db.session import engine
from src.llm.types import stima_token

DOMANDE = Path("data/domande_agente.json")
OPERATORE = UserContext(username="mbianchi", role="operator")
TETTO_DI_PROVA = 20


class Chiamate(logging.Handler):
    def __init__(self, client: AsyncOpenAI) -> None:
        super().__init__()
        self.client = client
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.stimati: list[int] = []
        self.a_caratteri: list[int] = []
        self.entrata: list[int] = []
        self.uscita: list[int] = []

    async def create(self, **richiesta: object) -> ChatCompletion:
        corpo = cast(CompletionCreateParamsNonStreaming, richiesta)
        testo = json.dumps([corpo["messages"], corpo["tools"]], ensure_ascii=False)
        risposta = await self.client.chat.completions.create(**corpo)
        assert risposta.usage is not None
        self.a_caratteri.append(stima_token(testo))
        self.entrata.append(risposta.usage.prompt_tokens)
        self.uscita.append(risposta.usage.completion_tokens)
        return risposta

    def emit(self, record: logging.LogRecord) -> None:
        if record.msg == "agent_call":
            self.stimati.append(record.__dict__["token_stimati"])

    def costo(self, modello: str) -> Decimal:
        entrata, uscita = PREZZI_PER_1K[modello]
        return (sum(self.entrata) * entrata + sum(self.uscita) * uscita) / 1000


async def chiedi(domanda: str) -> tuple[RunResult, Chiamate]:
    async with engine.connect() as conn:
        transazione = await conn.begin()
        async with AsyncSession(
            conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            deps = await get_deps(session)
            chiamate = Chiamate(deps.openai.with_options(timeout=900, max_retries=0))
            registro = logging.getLogger("src.agents.loop")
            registro.setLevel(logging.INFO)
            registro.addHandler(chiamate)
            try:
                run = await run_agent(
                    messaggi=[
                        {"role": "system", "content": AGENT_SYSTEM},
                        {"role": "user", "content": domanda},
                    ],
                    tools=build_tools_for(OPERATORE, deps),
                    client=cast(AsyncOpenAI, chiamate),
                    model=deps.model,
                    max_steps=TETTO_DI_PROVA,
                )
            finally:
                registro.removeHandler(chiamate)
        await transazione.rollback()
    return run, chiamate


async def main() -> None:
    domande: list[str] = json.loads(await asyncio.to_thread(DOMANDE.read_text, encoding="utf-8"))
    passi: list[int] = []
    tutte: list[Chiamate] = []
    for domanda in domande:
        inizio = time.perf_counter()
        run, chiamate = await chiedi(domanda)
        passi.append(run.steps)
        tutte.append(chiamate)
        print(f"{run.steps} passi, {time.perf_counter() - inizio:.0f} s: {domanda}")
        print(f"   tool: {', '.join(run.tool_calls) or 'nessuno'}")
        print(f"   {' '.join(run.reply.split())[:300]}", flush=True)
    await engine.dispose()

    print(f"\nPassi, su {len(passi)} domande (il tetto è {MAX_STEPS})")
    for n, quante in sorted(Counter(passi).items()):
        print(f"  {n:>2} passi: {quante}")

    veri = [v for c in tutte for v in c.entrata]
    print(f"\nToken stimati prima di ogni chiamata, su {len(veri)} chiamate")
    for nome, stime in (
        ("a caratteri, tutto", [s for c in tutte for s in c.a_caratteri]),
        ("ultimo conto vero", [s for c in tutte for s in c.stimati]),
    ):
        sotto = sum(s < v for s, v in zip(stime, veri, strict=True))
        scarto = sum(stime) / sum(veri) - 1
        print(f"  {nome:<19} sotto il vero {sotto:>2} volte, in media {scarto:+.0%}")

    print(f"\nCosto di una domanda ai prezzi del listino (il tetto è {BUDGET_PER_RUN} euro)")
    for modello in ("gpt-4o-mini", "gpt-4o"):
        costi = [c.costo(modello) for c in tutte]
        print(f"  {modello:<12} in media {sum(costi) / len(costi):.4f}, massimo {max(costi):.4f}")


if __name__ == "__main__":
    asyncio.run(main())
