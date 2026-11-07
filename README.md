## Avvio

```bash
cd lipari-bank-ai
uv sync
```

Copia `.env.example` in `.env` e inserisci i valori necessari

Avvia il server:

```bash
uv run uvicorn src.main:app --reload
```

**Se manca una variabile**, l'app non parte e dice quale manca e cosa ci va.

**Se è partita**, controlla:

```bash
curl http://127.0.0.1:8000/health
```

Restituisce `200` con body json se è tutto apposto e non ci sono errori.

## Controlli

```bash
uv run ruff check .
uv run mypy src
uv run pytest
```

## Note

**Dipendenze di sviluppo:** ruff, mypy e pytest sono nel gruppo `[dependency-groups] dev`. `uv sync` li installa in automatico, `uv sync --no-dev` li esclude in produzione.

**JWT_SECRET** può essere generato con:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(48))
```

**Estensione G1:**
```bash
uv run pytest tests/test_extension_g1.py
```

**Prova della ricostruzione:** tempo: 60s, nessun blocco