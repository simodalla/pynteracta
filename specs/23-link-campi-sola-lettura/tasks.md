# Task 23 – Indirizzi nudi come link e campi di sola lettura

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: un test nuovo si scrive prima del codice e fallisce per il motivo giusto. I test di
caratterizzazione (T01) nascono verdi sul codice di oggi e restano verdi fino alla fine. Ogni test
porta `# criterio: 23-Cmm` sulla riga sopra. Si committa con i cinque controlli bloccanti verdi e la
copertura ≥ 85 %, totale e per file toccato. Messaggi Conventional Commits in italiano, con l'id del
task: `fix(mcp):` e `fix(cli):` per le correzioni (la spec esce come patch, 0.22.2), `test:` per i
soli test, `docs:` per i soli documenti. Nei test solo indirizzi e dati finti (`esempio.it`,
`example.com`).

## Elenco

### [x] T01 – Caratterizzazione di conversione e screen

- Criteri: 23-C04
- Dipende da: nessuno
- Test:
  - `tests/unit/test_mcp_delta.py`: delta di oggi per un indirizzo in codice in linea, blocco di
    codice, codice rientrato, immagine, email, `[testo](url)`, `[https://a…](https://b…)`, `<url>`;
  - `tests/unit/test_mcp_fields.py` e `tests/unit/test_mcp_server_posts.py`: un campo di screen con
    `readonly: true` si legge senza la chiave `readonly` e accetta un valore
- Passi:
  1. scrivere i test: verdi senza modifiche a `src/`;
  2. commit `test: caratterizzazione di link Markdown e screen del workflow (23-T01)`.

### [x] T02 – Indirizzi nudi come link

- Criteri: 23-C01, 23-C02, 23-C03; 23-C04 resta verde
- Dipende da: T01
- Test: `tests/unit/test_mcp_delta.py`, tabella di casi del piano (posizione, grassetto, corsivo,
  titolo, elenco, citazione, `HTTPS://`, `__init__.py`, `www.`, punteggiatura, parentesi, coppia di
  `*`)
- Passi:
  1. scrivere i test (rossi: l'indirizzo resta testo);
  2. in `delta.py` aggiungere la regola di protezione con il token proprio e segnare nel builder le
     operazioni letterali;
  3. aggiungere la creazione dei link sulle operazioni, con coda e carattere precedente;
  4. aggiornare la docstring del modulo;
  5. commit `fix(mcp): indirizzi nudi come link nei testi Markdown (23-T02)`.

### [x] T03 – Rilettura degli indirizzi rimasti testo

- Criteri: 23-C05
- Dipende da: T02
- Test: `tests/unit/test_mcp_delta.py`: indirizzi con `_`, `*`, `&`, `[`, `\`; indirizzo attaccato a
  testo in grassetto; andata e ritorno di un link con il testo uguale all'indirizzo
- Passi:
  1. scrivere i test (rossi: dopo T02 la lettura dà `formatting_lost: true`);
  2. in `_reads_back()` ignorare i link nati da indirizzi nudi quando l'originale non è un link;
  3. commit `fix(mcp): nessuna formattazione persa rileggendo un indirizzo nudo (23-T03)`.

### [x] T04 – Link negli strumenti di scrittura MCP

- Criteri: 23-C06
- Dipende da: T02
- Test: `tests/unit/test_mcp_server_posts.py`: corpo inviato da `create_post` (descrizione e campo
  `DELTA_AREA`), `edit_post` e `add_comment`; `edit_post` senza descrizione rimanda il delta letto
- Passi:
  1. scrivere i test. Sono verdi già dopo T02: la prova che falliscono si fa sul `delta.py` di T01;
  2. nella frase comune sul Markdown delle descrizioni degli strumenti dire che gli indirizzi nudi
     diventano link, e aggiornare gli snapshot;
  3. commit `fix(mcp): descrizioni degli strumenti sugli indirizzi nudi (23-T04)`.

### [x] T05 – `edit_post` senza i campi di sola lettura

- Criteri: 23-C07
- Dipende da: T01
- Test: `tests/unit/test_post_patch.py` (`readonly_fields()`, `drop_readonly()`, base che resta senza
  `customData`); `tests/unit/test_mcp_server_posts.py` con `post_definition_attivita.json` (`1412`
  vuoto e pieno, altri campi uguali, stesso corpo in prova, campo assente dalla definizione)
- Passi:
  1. scrivere i test (rossi: `1412` è nel corpo);
  2. aggiungere le due funzioni in `_post_patch.py`;
  3. usarle in `edit_post`;
  4. commit `fix(mcp): edit_post non rimanda i campi di sola lettura (23-T05)`.

### [x] T06 – Valori rifiutati, obbligatori e letture MCP

- Criteri: 23-C08, 23-C09, 23-C10
- Dipende da: T05
- Test: `tests/unit/test_mcp_fields.py`, `tests/unit/test_mcp_server_posts.py` (valore e `null` in
  `edit_post` e `create_post`, nessuna scrittura, `writes_remaining` invariato, obbligatorio
  `readonly` vuoto), `tests/unit/test_mcp_server_read.py` (`readonly` in `get_post_definition`)
- Passi:
  1. scrivere i test (rossi);
  2. aggiungere `FieldSpec.readonly`, riempito solo da `specs_from_definition()`, con il rifiuto in
     `validate_values()` e l'esenzione in `require_fields()`;
  3. esporre `readonly` in `get_post_for_edit` e `get_post_definition`, non in `get_workflow_screen`;
  4. aggiornare descrizioni degli strumenti e snapshot;
  5. commit `fix(mcp): campi di sola lettura indicati e rifiutati prima dell'invio (23-T06)`.

### [x] T07 – `posts edit` e `posts edit-custom-data`

- Criteri: 23-C11, 23-C12 (per i due comandi)
- Dipende da: T05
- Test: `tests/unit/test_cli_posts_write.py`: `1412` riletto assente dal corpo, dato con
  `--custom-data` e con `--json` presente; tutti i campi `readonly`; post senza campi custom
  (definizione non letta); definizione che risponde `403` e `500` (codice di uscita, nessuna
  scrittura né upload)
- Passi:
  1. scrivere i test (rossi) e simulare la definizione nei test esistenti dei due comandi;
  2. in `cli/posts_write.py` leggere la definizione dopo il post e togliere i campi `readonly`;
  3. aggiornare l'aiuto dei due comandi e gli snapshot;
  4. commit `fix(cli): posts edit non rimanda i campi di sola lettura (23-T07)`.

### [x] T08 – `posts copy` e avviso

- Criteri: 23-C13; 23-C11 e 23-C12 per la copia
- Dipende da: T07
- Test: `tests/unit/test_cli_posts_write.py`: corpo senza `1412`; avviso su stderr con id ed
  etichetta e senza valore; nessun avviso con campo vuoto, dato dalla persona o con `--quiet`; stdout
  uguale; errore nella lettura del post o della definizione → nessuna copia
- Passi:
  1. scrivere i test (rossi) e simulare post e definizione nei test esistenti della copia;
  2. ricavare la community da `post-detail`, togliere i campi `readonly`, scrivere l'avviso dopo una
     copia riuscita;
  3. aggiornare l'aiuto del comando e gli snapshot;
  4. commit `fix(cli): posts copy senza i campi di sola lettura, con avviso (23-T08)`.

### [x] T09 – Documentazione del sito

- Criteri: nessuno nuovo
- Dipende da: T04, T06, T08
- Test: `uv run python scripts/docs_site.py build`
- Passi:
  1. `docs/guides/mcp-server.md` e `.it.md`: indirizzi nudi, `<https://…>` per i casi con `*`,
     campi `readonly`;
  2. `docs/cli.md` e `.it.md`: i tre comandi e l'avviso della copia;
  3. commit `docs: indirizzi nudi e campi di sola lettura nel sito (23-T09)`.

### [x] T10 – Prove sul tenant (manuale)

- Criteri: nessuno; è la "Verifica manuale" della spec
- Dipende da: T08
- Chi: maintainer, con Claude che esegue ogni scrittura solo dopo la sua conferma
- Cosa fare:
  1. con il codice del branch, modificare via MCP il post di prova 24531 con un indirizzo `https://`
     e uno `www.`, e controllarli nel web;
  2. provare `posts edit` e `posts edit-custom-data` sul 24531;
  3. se il maintainer riapre un post con "Ticket" compilato, modificarlo e controllare che il valore
     resti; altrimenti registrare che non è verificato;
  4. eliminare il post 24531.
- Esito (2026-12-16):
  1. riuscito: via MCP, con il codice del branch, la descrizione del 24531 ha un indirizzo
     `https://` con `__init__.py` e uno `www.` tra parentesi; nel web sono due link, con testo e
     destinazione esatti. Il corpo non contiene "Ticket" e gli altri campi sono rimasti uguali;
  2. riuscito: `posts edit` (titolo) e `posts edit-custom-data` ("Deadline") escono con codice 0;
     prima della spec uscivano con codice 6, `READONLY_FIELD`. Alla rilettura cambia solo ciò che
     è stato chiesto;
  3. non verificato: il maintainer ha disattivato "Ticket" (`1412`), rimasto attivo per errore, e
     ora nessuna delle 49 community visibili al maintainer ha campi `readonly`. Interacta
     non restituisce più il `1412` né nella definizione né nei dati dei post riletti (24531 e
     10501). Resta ignoto se un campo `readonly` compilato conserva il valore quando la modifica
     lo omette: da provare se una community ne dichiara uno;
  4. fatto: il 24531 è eliminato (alla rilettura `404`).

### [x] T11 – Chiusura: PRD

- Criteri: nessuno nuovo (porta nel PRD le precisazioni della spec)
- Dipende da: T09
- Test: rilettura; `uv run pre-commit run --all-files`
- Passi:
  1. PRD: precisazioni di RF-021b, RF-027b, RF-031b, RF-031c e RF-031d, voce nella "Storia del
     documento";
  2. controllare che `CLAUDE.md`, README e `docs/index*.md` non richiedano modifiche;
  3. commit `docs: chiusura della spec 23, PRD (23-T11)`.

ROADMAP e PROGRESS si aggiornano con `/sddpa:verifica`, con la nota sui tre test che falliscono con
`mistune` 3.1.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 23-C01 | T02 |
| 23-C02 | T02 |
| 23-C03 | T02 |
| 23-C04 | T01 (resta verde in T02) |
| 23-C05 | T03 |
| 23-C06 | T04 |
| 23-C07 | T05 |
| 23-C08 | T06 |
| 23-C09 | T06 |
| 23-C10 | T06 |
| 23-C11 | T07, T08 |
| 23-C12 | T07, T08 |
| 23-C13 | T08 |
