# Laboratorio di frazioni

Una piccola app web per fare pratica con le frazioni. FastAPI serve gli esercizi e
verifica le risposte con aritmetica esatta. Il tutor di Universal AI Kit risponde
in italiano e riceve il testo dell'esercizio selezionato insieme a ogni domanda.
Il kit gestisce la conversazione e trasmette le risposte in streaming.

## Avvio

Servono Python 3.12+, Node 20+ e un'installazione del kit funzionante con un
modello chat configurato. Dalla radice del repository:

```sh
python3 -m venv .venv
.venv/bin/pip install -e packages/fastapi 'uvicorn>=0.30,<1'
npm ci --prefix packages/sdk-typescript
npm --prefix packages/sdk-typescript run build
npm ci --prefix packages/chat-widget
npm --prefix packages/chat-widget run build
```

Configura gli indirizzi e la chiave **del gateway**. Se il kit usa una porta
diversa, sostituisci `8080` con il valore di `UAI_PORT` nel suo `.env`.

```sh
export UAI_GATEWAY_URL=http://localhost:8080
export UAI_PUBLIC_GATEWAY_URL=http://localhost:8080
export UAI_API_KEY='<chiave del gateway, solo lato server>'
export WIDGET_ORIGIN=http://localhost:8000
export WIDGET_DEMO_USERNAME='<scegli un nome utente>'
export WIDGET_DEMO_PASSWORD='<scegli una password>'
```

Nel `.env` del **kit**, aggiungi `http://localhost:8000` a
`UAI_WIDGET_ORIGINS` e ricrea il gateway per applicare la configurazione:

```sh
docker compose up -d --build --wait
```

Gli indirizzi devono coincidere esattamente: `localhost` e `127.0.0.1` sono
origini differenti. L'app usa la porta 8000; il runtime Docker del kit resta
interno alla rete Compose.

## Crea l'agente dell'app

Leggi gli ID dei modelli disponibili:

```sh
curl --fail --silent --show-error "$UAI_GATEWAY_URL/v1/models" \
  -H "Authorization: Bearer $UAI_API_KEY"
export UAI_MODEL='<id esatto di un modello con chat e streaming>'
.venv/bin/python -m examples.fastapi.setup_agent
```

Il comando stampa l'UUID del nuovo agente. Avvia l'app con quell'UUID:

```sh
export UAI_ASSISTANT_ID='<UUID appena stampato>'
.venv/bin/uvicorn examples.fastapi.app:create_app --factory \
  --host 127.0.0.1 --port 8000
```

Apri **http://localhost:8000** e inserisci le credenziali scelte. Seleziona
**Somma**, scrivi «Mi dai un indizio?» nella chat e verifica `10/12` nel
laboratorio. FastAPI accetta anche le frazioni equivalenti come `5/6`.
Cambia esercizio e chiedi un altro indizio nella stessa chat.

La creazione è esplicita: ogni esecuzione di `setup_agent` crea un nuovo agente.
Riutilizza lo stesso `UAI_ASSISTANT_ID` ai successivi avvii. Per la creazione serve
`assistants:write`; l'app richiede `conversations:write` e `widget-tokens:write`.
La chiave amministrativa iniziale del kit permette entrambe le operazioni.

## Prova dalla rete locale

Per una demo sulla LAN, avvia Uvicorn con `--host <IP-LAN>` e imposta
`WIDGET_ORIGIN=http://<IP-LAN>:8000`. Aggiungi la stessa origine a
`UAI_WIDGET_ORIGINS`. Nel `.env` del kit usa `UAI_BIND_ADDRESS=<IP-LAN>` e
ricrea il gateway. Imposta `UAI_PUBLIC_GATEWAY_URL=http://<IP-LAN>:8080`
usando la porta effettiva del gateway. Se FastAPI gira sullo stesso host, usa
il medesimo indirizzo in `UAI_GATEWAY_URL` oppure un indirizzo interno raggiungibile.

Apri `http://<IP-LAN>:8000` dal dispositivo sulla stessa rete. HTTP Basic invia
le credenziali senza cifratura su HTTP. Usa credenziali dedicate alla demo.

## Come funziona

- `exercises.py` definisce gli esercizi e legge le risposte come `fractions.Fraction`.
- `app.py` protegge la pagina e le API con HTTP Basic. Il router
  `uai_fastapi.create_widget_router` apre la conversazione e rilascia al browser un
  token temporaneo. Le soluzioni degli esercizi restano lato server.
- `static/` usa il widget condiviso `<uai-chat>`. Il suo backend JavaScript
  aggiunge il testo dell’esercizio alla domanda e la invia al gateway con l’SDK TypeScript.

Ogni caricamento crea una conversazione nuova; il token dura 15 minuti. Per
continuare dopo la scadenza, ricarica la pagina. La memoria rimane nel kit, ma
questo esempio non riprende conversazioni precedenti. Non usa RAG né tool esterni.
Gli errori di connessione permettono di riprovare senza esporre dettagli del gateway.

È un esempio locale: per pubblicarlo usa HTTPS, autenticazione e quote della tua
applicazione. Non inserire la chiave del gateway nel frontend o nei file versionati.
Le chiamate al modello usano il provider configurato nel kit e gli eventuali suoi costi.

## Verifica

Con l'ambiente di sviluppo descritto in `CONTRIBUTING.md`:

```sh
PYTHONPATH=packages/fastapi/src apps/runtime/.venv/bin/python \
  -m pytest packages/fastapi/tests -q
```

I test usano risposte gateway controllate e non chiamano un modello esterno.
