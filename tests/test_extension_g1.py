from pathlib import Path

from pydantic_settings import EnvSettingsSource

from src.config import Settings

ENV_EXAMPLE = Path(__file__).resolve().parents[1] / ".env.example"

def variabili_di_settings() -> dict[str, set[str]]:
    sorgente = EnvSettingsSource(Settings)
    return {
        nome: {env for _, env, _ in sorgente._extract_field_info(campo, nome)}
        for nome, campo in Settings.model_fields.items()
    }


def variabili_di_esempio() -> set[str]:
    nomi = set()
    for riga in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        riga = riga.strip()
        if riga and not riga.startswith("#") and "=" in riga:
            nomi.add(riga.removeprefix("export ").split("=", 1)[0].strip())
    return nomi


def test_env_example_allineato_a_settings() -> None:
    case_sensitive = Settings.model_config.get("case_sensitive", False)
    esempio = {n if case_sensitive else n.lower() for n in variabili_di_esempio()}
    campi = variabili_di_settings()

    mancanti = sorted(
        f"{campo} (atteso: {' o '.join(sorted(n.upper() for n in nomi))})"
        for campo, nomi in campi.items()
        if not nomi & esempio
    )
    accettate = set().union(*campi.values())
    in_piu = sorted(n.upper() for n in esempio - accettate)

    assert not mancanti and not in_piu, (
        "\n.env.example e Settings non coincidono."
        f"\n  Campi di Settings senza riga in .env.example: {mancanti or 'nessuno'}"
        f"\n  Righe di .env.example che Settings non legge: {in_piu or 'nessuna'}"
    )
