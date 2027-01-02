# src/api/agent.py
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.deps import Deps, get_deps
from src.agents.loop import run_agent
from src.agents.prompts import AGENT_SYSTEM
from src.agents.registry import con_rilascio
from src.agents.tools import build_tools_for
from src.auth.deps import UserContext, get_current_user
from src.config import settings
from src.db.repos import ChatRepository
from src.db.session import get_db
from src.llm.types import LLMResponse
from src.observability.cost_tracker import CostTracker

router = APIRouter(prefix="/api/ai", tags=["agent"])


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class AgentResponse(BaseModel):
    run_id: str
    reply: str
    steps: int
    tool_calls: list[str]
    stopped_by: str        # "model" | "max_steps" | "budget": si distingue senza leggere il testo
    cost_eur: float


@router.post("/agent", response_model=AgentResponse)
async def agent(
    payload: AgentRequest,
    user: Annotated[UserContext, Depends(get_current_user)],
    deps: Annotated[Deps, Depends(get_deps)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> AgentResponse:
    costi = CostTracker(ChatRepository(session), settings.daily_budget_eur)
    await costi.verifica()
    await costi.repo.release()
    run = await run_agent(
        messaggi=[{"role": "system", "content": AGENT_SYSTEM},
                  {"role": "user", "content": payload.message}],
        tools=[con_rilascio(t, deps.retrieval.release)
               for t in build_tools_for(user, deps)],      # ← i tool nascono qui, per lui
        client=deps.openai,
        model=deps.model,
    )
    await costi.registra(LLMResponse(
        content=run.reply, tokens_used=run.tokens, cost_eur=run.cost_eur, model=deps.model))
    return AgentResponse(
        run_id=run.run_id, reply=run.reply, steps=run.steps,
        tool_calls=run.tool_calls, stopped_by=run.stopped_by, cost_eur=float(run.cost_eur),
    )
