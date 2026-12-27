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

**Estensione G2, la validazione che dice la verità:**
```bash
uv run pytest tests/test_extension_g2.py
```

- **Scelto:** un errore è sempre `field`, `received`, `expected`, sia nel 422 sia nelle righe scartate del file. Lo produce un solo traduttore, `src/services/problems.py`, che non sa niente di HTTP.
- **Scartato:** la lista di testi, perché un programma dovrebbe smontarli per sapere quale campo correggere; e il valore ricevuto per intero, perché può essere lungo quanto il file: ne tornano al massimo 40 caratteri.
- **Come lo so:** il test manda lo stesso movimento sbagliato come richiesta e come riga di un file, e pretende gli stessi tre problemi, identici.

**Decisione: le righe buone entrano, le altre si dichiarano**

- **Perché:** il file arriva una volta al giorno, e 7 righe sbagliate non devono fermare le altre 193. Il conto torna sempre: importate più scartate fa il totale delle righe di dati (quelle vuote non contano).
- **Cosa fa l'ufficio adesso:** guarda `problems`. Se è vuoto ha finito; altrimenti cerca nel file ogni riga indicata da `row` (la 1 è l'intestazione), la corregge come dice `reason` e carica un nuovo file con l'intestazione e **solo le righe corrette**. Ricaricare il file intero conterebbe due volte quelle già importate.
- **Scartato:** rifiutare tutto il file. Eviterebbe il rischio del doppio caricamento, ma un solo importo mancante bloccherebbe la giornata intera.

**Prova della ricostruzione:** tempo: 60s, nessun blocco