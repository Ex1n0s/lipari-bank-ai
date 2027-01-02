import json

from openai.types.chat import ChatCompletionMessageParam, ChatCompletionToolParam
from openai.types.completion_usage import CompletionUsage


class Preventivo:
    def __init__(self, schemi: list[ChatCompletionToolParam]) -> None:
        self._schemi = schemi
        self._token_noti = 0
        self._messaggi_noti = 0

    def token(self, messaggi: list[ChatCompletionMessageParam]) -> int:
        nuovi: list[object] = list(messaggi[self._messaggi_noti :])
        if self._messaggi_noti == 0:
            nuovi.extend(self._schemi)
        return self._token_noti + sum(_byte(n) for n in nuovi)

    def aggiorna(self, messaggi: list[ChatCompletionMessageParam], usage: CompletionUsage) -> None:
        self._token_noti = usage.prompt_tokens + usage.completion_tokens
        self._messaggi_noti = len(messaggi)


def _byte(valore: object) -> int:
    return len(json.dumps(valore, ensure_ascii=False).encode())
