#lo schema imposto al modello, e validato
import instructor
import openai
from instructor.core import IncompleteOutputException, InstructorRetryException
from pydantic import ValidationError

from src.exceptions import LLMProviderError
from src.observability.cost_tracker import CostTracker
from src.types.categorize import CategorizeRequest, CategorizeResponse


def _motivo(errore: InstructorRetryException) -> str:
    causa = errore.failed_attempts[-1].exception if errore.failed_attempts else errore.__cause__
    if isinstance(causa, openai.APIError):
        return str(causa)
    if isinstance(causa, ValidationError):
        campi = [".".join(map(str, p["loc"])) or p["type"] for p in causa.errors()]
        return f"risposta fuori schema: {', '.join(campi)}"
    return f"risposta fuori schema: {type(causa).__name__}"


class CategorizeService:
    def __init__(
        self,
        client: instructor.AsyncInstructor,
        model: str,
        system_prompt: str,
        costi: CostTracker | None = None,
    ) -> None:
        self.client = client
        self.model = model
        self.system_prompt = system_prompt
        self.costi = costi  # il tetto della chat: l'endpoint lo passa sempre

    async def categorize(self, req: CategorizeRequest) -> CategorizeResponse:
        if self.costi is not None:
            await self.costi.verifica()  # prima di spendere: ogni chiamata al modello spende
            await self.costi.repo.release()
        try:
            return await self.client.chat.completions.create(
                model=self.model,
                response_model=CategorizeResponse,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {
                        "role": "user",
                        "content": f"Descrizione: {req.description}\n"
                        f"Importo: {req.amount} {req.currency}",
                    },
                ],
                max_retries=2,  # ogni nuovo tentativo è una chiamata pagata
                max_tokens=300,
                temperature=0.0,  # la variabilità più bassa: non vuol dire deterministico
            )
        except IncompleteOutputException as e:
            raise LLMProviderError("openai", "risposta tagliata: ha raggiunto max_tokens") from e
        except InstructorRetryException as e:
            # lo schema non rispettato nemmeno dopo i tentativi, già pagati: è un guasto del
            # fornitore, non un bug nostro, e il client riceve il 502 della chat
            raise LLMProviderError("openai", _motivo(e)) from e
        except openai.APIError as e:  # fornitore giù, modello sconosciuto, chiave rifiutata
            raise LLMProviderError("openai", str(e)) from e
