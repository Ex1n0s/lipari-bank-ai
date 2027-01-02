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

**Decisione G3**
- il service decide che il lavoro è finit, con un solo `commit` alla fine dell'operazione. Chi lo legge vede dove il lavoro finisce.

**Estensione G4, la risposta che resta anche se chiudi la pagina:**
```bash
docker compose up -d
uv run pytest tests/test_extension_g4.py
```
- **Scelto:** se la pagina si chiude a metà, il modello finisce la risposta e la salva con il suo costo. Su 100 pagine chiuse restano 100 risposte, prima nessuna. Non fermo il modello perché il costo sarebbe solo una stima.

**Decisione G4**
- il costo lo calcola il provider, che conosce token e prezzi, e lo salva il service accanto al messaggio, perché sa di quale conversazione è. Così con una query sola si vede quanto spende in chat ogni operatore, giorno per giorno.
- il fornitore della chat si cambia con `DEFAULT_MODEL` nel `.env`. `/categorize` invece resta sull'SDK di OpenAI, e con un modello Claude non funziona.

**Estensione G5, la ricerca che trova anche i codici:**
```bash
docker compose up -d
uv run pytest tests/test_extension_g5.py
```
Per rifare la misura sui documenti, con il server acceso:
```bash
uv run alembic upgrade head
uv run python scripts/ingest_docs.py
uv run python -m scripts.misura_recupero
```
- **Scelto:** se nella domanda c'è un codice o una sigla, lo cerco anche parola per parola, e unisco i due elenchi in base alla posizione, non al punteggio. Su 13 domande con un codice il passaggio giusto è primo 13 volte, prima 4.

**Estensione G6, il tempo massimo per ogni fase:**
```bash
docker compose up -d
uv run pytest tests/test_extension_g6.py
```
- **Scelto:** ogni fase ha il suo tempo massimo, 3 secondi per riscrivere, 3 per il vettore, 3 per la ricerca e 10 per la risposta. Con il modello in locale sono più lunghi. Se la riscrittura non arriva cerco con le parole dell'utente, e la risposta lo dice.

**Prova della ricostruzione:** tempo: 60s, nessun blocco

**Estensione G7, il budget che si stima prima:**
```bash
docker compose up -d
uv run pytest tests/test_extension_g7.py
```
Per rifare la misura sulle dieci domande, con il modello vero (in locale ci mette più di dieci minuti):
```bash
uv run python -m scripts.misura_agente
```
- **Scelta:** prima di ogni chiamata stimo quanto può costare al massimo, e se supera il budget il run si ferma lì. Parto dai token veri della chiamata precedente e stimo solo i messaggi nuovi, contando un token per ogni byte. Su 21 chiamate la stima non è mai stata sotto il vero. Senza stima, con un tetto di 0,04 € il run del test ne spendeva 0,047.

**Decisione G7**
- il tetto è 8 passi. Ho misurato 9 domande, 6 hanno usato 2 passi e 3 ne hanno usati 3. In due di quelle da 2 passi però il modello ha saltato la ricerca dei conti e ha risposto male, fatte bene ne chiedono almeno 3. La decima, quella con la segnalazione, è andata in timeout sul mio computer, ma di passi ne chiede 6. Con 3 quella domanda non finirebbe mai, con 8 il modello può sbagliarne due e finire lo stesso.
