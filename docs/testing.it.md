# Test { #testing }

## Test unitari { #unit-tests }

I test unitari usano `respx` per simulare le chiamate HTTP e non richiedono accesso alla rete. Un
`pytest` senza argomenti raccoglie i test unitari **e** quelli di contratto (i test di
integrazione si saltano da soli se non li attivi esplicitamente).

```bash
uv run pytest                                    # tutti i test unitari
uv run pytest tests/unit/test_transport.py       # un solo file
uv run pytest --cov --cov-fail-under=85          # con la soglia di copertura
```

## Test di contratto { #contract-tests }

I test di contratto verificano che i modelli Pydantic **generati** coprano ancora ogni proprietà
dello schema pinned `tests/fixtures/swagger.json`, e fanno un parsing di prova delle facade
scritte a mano a partire dalle fixture JSON dei payload.

```bash
uv run pytest -m contract
```

Per rigenerare i modelli generati in automatico da un nuovo schema:

```bash
uv run python scripts/generate_models.py
uv run pytest -m contract
```

## Test di integrazione { #integration-tests }

I test di integrazione chiamano un **tenant Interacta reale** e vanno attivati esplicitamente.
Vengono saltati in automatico se mancano le variabili d'ambiente richieste.

### Prerequisiti { #prerequisites }

Ti servono:

- L'**URL di base** del tuo tenant Interacta (per esempio `https://my-tenant.interacta.io`).
- Un file JSON con la **chiave di un service account**, scaricabile dalla console di
  amministrazione di Interacta.
- Facoltativamente, gli id interi di una community, di un utente e di un post da usare come
  fixture dei test.

### Passo 1: colloca la chiave del service account { #step-1-place-the-service-account-key }

```bash
mkdir -p tests/integration/.secrets
cp /path/to/your-key.json tests/integration/.secrets/sa.json
chmod 600 tests/integration/.secrets/sa.json
```

La cartella `.secrets/` è ignorata da git e non finirà mai in un commit.

### Passo 2: crea il file `.env` { #step-2-create-the-env-file }

```bash
cp tests/integration/.env.example tests/integration/.env
chmod 600 tests/integration/.env
```

Il file contiene l'URL del tenant e gli id dei test, ed è ignorato da git come `.secrets/`;
tienilo leggibile solo da te. Modifica `tests/integration/.env` con i tuoi valori reali:

```dotenv
PYNTERACTA_BASE_URL=https://my-tenant.interacta.io
PYNTERACTA_BASE_PATH=/portal
PYNTERACTA_API_VERSION=2
PYNTERACTA_SERVICE_ACCOUNT_KEY=tests/integration/.secrets/sa.json
PYNTERACTA_TEST_COMMUNITY_ID=123
PYNTERACTA_TEST_USER_ID=456
PYNTERACTA_TEST_POST_ID=789
PYNTERACTA_TEST_WRITE_POST_ID=790
PYNTERACTA_TEST_WRITE_COMMUNITY_ID=124
PYNTERACTA_TEST_WORKFLOW_POST_ID=791
PYNTERACTA_TEST_EVENT_COMMUNITY_ID=125
```

`PYNTERACTA_TEST_WRITE_POST_ID` attiva il test di integrazione in **scrittura** (creazione →
modifica → eliminazione di un task). Puntalo su un post di una **community di test**, mai su
contenuti di produzione: il test crea un task sul post e lo elimina alla fine. Lascialo vuoto per
saltare il test in scrittura.

`PYNTERACTA_TEST_WRITE_COMMUNITY_ID` attiva il test di integrazione sulla **scrittura dei post**:
crea un post in quella community, lo modifica, aggiunge un osservatore e un commento, lo copia ed
elimina entrambi i post alla fine (anche quando un passo fallisce). Richiede anche
`PYNTERACTA_TEST_USER_ID` (l'osservatore). Usa solo una **community di test**. Se quella
community ha campi personalizzati obbligatori, mettili in `PYNTERACTA_TEST_WRITE_CUSTOM_DATA`
come oggetto JSON; i riferimenti a cataloghi e utenti si scrivono come liste di id
(`{"2003": [89]}`), non come gli oggetti che il server restituisce in lettura. Metti il valore
tra apici in `.env` (`PYNTERACTA_TEST_WRITE_CUSTOM_DATA='{"2003": [89]}'`): né `source` né
`uv run --env-file` leggono JSON senza apici.
Le stesse due variabili attivano il test di integrazione sul **caricamento degli allegati**:
carica un piccolo file generato, crea un post con quel file, carica un secondo file come nuova
versione dell'allegato, lo rimuove ed elimina il post alla fine (anche quando un passo fallisce).
`PYNTERACTA_TEST_WORKFLOW_POST_ID` (facoltativa) punta a un post con un workflow:
il test legge solo la sua schermata di workflow e non esegue mai una transizione.

`PYNTERACTA_TEST_EVENT_COMMUNITY_ID` attiva il test di integrazione sulla **scrittura dei post
evento**: crea un post evento per domani in quella community, invitando
`PYNTERACTA_TEST_USER_ID`, lo legge e lo modifica, risponde all'invito, lo copia ed elimina
entrambi i post alla fine (anche quando un passo fallisce). Usa una **community di test** che
ammetta i post evento, mai una di produzione. Il test stampa righe `[T-manuale]` con ciò che il
server ha restituito (l'evento dopo la modifica, gli invitati, la risposta).

Il test di integrazione sulla **scrittura dei gruppi** (creazione → modifica → aggiunta e
rimozione di un membro → eliminazione, anche quando un passo fallisce) gira con le variabili qui
sopra e `PYNTERACTA_TEST_USER_ID`, l'utente che aggiunge al gruppo. Il test di integrazione sulla
**scrittura degli utenti** crea un **utente reale** sul tenant (una licenza, forse delle email di
notifica), lo modifica, ne cambia le credenziali e lo elimina: gira solo con
`PYNTERACTA_TEST_WRITE_USERS=1`; `PYNTERACTA_TEST_WRITE_USER_EMAIL_DOMAIN` (predefinito
`example.com`) è il dominio dell'email dell'utente creato. Entrambi i test stampano righe
`[05-C26]` con ciò che il server ha fatto dei campi omessi e dell'eliminazione.

Il test di integrazione sulla **scrittura dei cataloghi** crea un catalogo e una voce di nome
`pynteracta-it-<timestamp>`, li modifica entrambi e li disattiva alla fine (anche quando un passo
fallisce): l'API non prevede l'eliminazione fisica, quindi i cataloghi di test disattivati restano
sul tenant. Gira con le variabili di base qui sopra. Il test di integrazione sulla **scrittura
del workspace** aggiunge `PYNTERACTA_TEST_USER_ID` al workspace `PYNTERACTA_TEST_WORKSPACE_ID` e
poi lo rimuove, ripristinando nome e descrizione se il server li ha svuotati; quel workspace è
condiviso con utenti reali, quindi il test gira solo con `PYNTERACTA_TEST_WRITE_WORKSPACE=1`.
Entrambi i test stampano righe `[06-C21]` e `[06-C22]` con ciò che il server ha fatto dei campi
omessi, dell'eliminazione e degli elenchi.

### Passo 3: esporta le variabili nella shell { #step-3-export-the-variables-into-your-shell }

pytest non carica da solo i file `.env`. Esporta il file nella shell corrente:

```bash
set -a; source tests/integration/.env; set +a
```

Oppure passalo a `uv` per una sola esecuzione, senza toccare l'ambiente della shell:

```bash
uv run --env-file tests/integration/.env pytest -m integration -v
```

Entrambi leggono correttamente i valori tra apici (vedi `PYNTERACTA_TEST_WRITE_CUSTOM_DATA` qui
sopra); il vecchio idioma `export $(grep -v '^#' .env | xargs)` li spezza sugli spazi e non va
usato.

### Passo 4: esegui i test { #step-4-run-the-tests }

```bash
uv run pytest -m integration -v
```

Per eseguire solo il test di autenticazione:

```bash
uv run pytest tests/integration/test_auth_integration.py -v
```

### Comportamento quando mancano i prerequisiti { #skip-behaviour }

Se una variabile d'ambiente richiesta non è impostata, o `sa.json` non esiste, il singolo test
viene **saltato** (non fallisce). Così puoi eseguire l'intera suite di test senza alcuna
configurazione per l'integrazione, e non si rompe niente.
