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
uv run mypy src scripts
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

**Estensione G2, la validazione che dice la verità:**
```bash
uv run pytest tests/test_extension_g2.py
```
- **Scelto:** un errore è sempre `field`, `received`, `expected`, sia nel 422 sia nelle righe scartate del file. Lo produce un solo traduttore, `src/services/problems.py`.

**Decisione:**

- il file arriva una volta al giorno, e 7 righe sbagliate non devono fermare le altre 193. Solo le righe sbagliate vengono scartate. Nella risposta ci sarà un campo problems che indica le righe sbagliate che necessitano di attenzione.

**Estensione G3, il movimento che aggiorna anche il saldo:**
```bash
docker compose up -d
docker compose exec postgres createdb -U lipari lipari_ai_test  # solo la prima volta
uv run pytest tests/test_extension_g3.py
```
- **Scelto:** `POST /api/ai/accounts/{account_id}/movements` scrive il movimento e sposta il saldo con un solo `commit`, nel service. La somma la fa il database.
- **Scartato:** un `commit` in ogni repository, perché se la seconda scrittura fallisce la prima resta; e leggere il saldo, sommare e riscriverlo, perché di due movimenti insieme se ne perde uno.
- **Come lo so:** il test manda dieci movimenti insieme e ne fa cadere tre a metà: ne restano sette e il saldo cambia di sette. Con i due disegni scartati fallisce.

**Decisione G3, chi chiude la transazione:**
- **Chi decide che il lavoro è finito:** il service, con un solo `commit` alla fine dell'operazione. Chi lo legge vede dove il lavoro finisce.
- **Chi se ne accorge se la conferma fallisce:** il client, perché il `commit` avviene prima della risposta: riceve un errore e nel database non resta niente. Lo prova `uv run pytest tests/test_g3.py -k commit`.
- **Scartato:** il `commit` in `get_db`, dopo lo `yield`. Per default gira a risposta già partita, e il client leggerebbe 200 per un dato che non c'è. Con `scope="function"` si risolve, ma dal service non si vede più dove finisce il lavoro.

**Prova della ricostruzione:** tempo: 60s, nessun blocco