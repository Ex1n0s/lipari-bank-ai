import json
from decimal import Decimal
from unittest.mock import AsyncMock

from openai.types.chat import ChatCompletion
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.deps import Deps
from src.agents.loop import run_agent
from src.agents.tools import build_tools_for
from src.auth.deps import UserContext
from src.db.models import ComplianceAlert
from tests.conftest import CONTO_DI_MARCO, risposta


async def test_il_run_si_ferma_prima_di_superare_il_budget(
    deps_reali: Deps, session: AsyncSession, marco: UserContext
):
    async def modello(**richiesta: object) -> ChatCompletion:
        messaggi = richiesta["messages"]
        token = len(json.dumps([messaggi, richiesta["tools"]])) // 2
        if isinstance(messaggi, list) and len(messaggi) == 1:
            return risposta(
                tool="apri_segnalazione_compliance",
                argomenti=f'{{"account_id": "{CONTO_DI_MARCO}", "motivo": "Bonifico a rischio"}}',
                prompt_tokens=token,
            )
        return risposta(
            tool="list_recent_movements",
            argomenti=f'{{"account_id": "{CONTO_DI_MARCO}", "n": 20}}',
            prompt_tokens=token,
        )

    client = AsyncMock()
    client.chat.completions.create.side_effect = modello
    passi = set()
    for centesimi in range(4, 13):
        budget = Decimal(centesimi) / 100
        run = await run_agent(
            messaggi=[{"role": "user", "content": "controlla il conto e segnala " * 150}],
            tools=build_tools_for(marco, deps_reali),
            client=client,
            model="gpt-4o",
            max_steps=100,
            budget=budget,
        )
        pratica = await session.scalar(select(ComplianceAlert.id))
        assert run.stopped_by == "budget"
        assert run.cost_eur <= budget
        assert run.steps == len(run.tool_calls) > 0
        assert pratica is not None and pratica in run.reply
        passi.add(run.steps)
    assert len(passi) > 3
