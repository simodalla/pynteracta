# Task 18 – Difese del server MCP: task nel tetto, traccia delle scritture, pulizia dello stato

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: un test nuovo si scrive prima del codice e fallisce per il motivo giusto. Ogni
test porta `# criterio: 18-Cmm` sulla riga sopra. Si committa con i cinque controlli bloccanti
verdi e la copertura ≥ 85 %, totale e per file toccato. Messaggi Conventional Commits in
italiano, con l'id del task. I commit di codice hanno tipo `fix(mcp):`, mai `feat:`, perché il
rilascio resta su 0.19.x (piano, "Scelte tecniche"); i task di soli test hanno `test:`, quelli
di soli documenti `docs:`.

## Elenco

### [x] T01 – Caratterizzazione del ponte e dello stato

- Criteri: nessuno (prepara 18-C21 e 18-C22)
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_bridge.py`: con la registrazione cancellata dalla cartella dello
  stato, il ponte la dimentica, si registra di nuovo e completa il login con il browser
  simulato; `tests/unit/test_mcp_http_state.py` (nuovo): una registrazione si rilegge dopo
  aver ricostruito il server sulla stessa cartella e con la stessa chiave
- Passi:
  1. scrivere i due test sul codice di oggi: devono essere verdi senza modifiche a `src/`;
  2. se il test del ponte è rosso, fermarsi e dirlo al maintainer: il rischio del piano è
     reale e T08 comprende la correzione di `bridge_client.py`;
  3. commit `test: …` (18-T01).

### [x] T02 – Contratti su fastmcp e py-key-value

- Criteri: nessuno (protegge 18-C15, 18-C16, 18-C18, 18-C19, 18-C21)
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_fastmcp_contract.py`: `client_registration_ttl_seconds` è
  accettato dal provider, dà una scadenza alla registrazione e la rinnova allo scambio del
  codice; `FileTreeStore.cull()` cancella il file di una voce scaduta e lascia quello di una
  valida; il formato su disco (file `-info.json` con `collection` e `directory`, voce con
  `value` ed `expires_at`, valore cifrato in `__encrypted_data__`); il `lifespan` di `FastMCP`
  parte e si ferma con l'app di `http_app()`
- Passi:
  1. scrivere i quattro test di contratto, verdi su fastmcp 4.2.7;
  2. commit `test: …` (18-T02).

### [x] T03 – Task nel tetto di scritture

- Criteri: 18-C01, 18-C02, 18-C03, 18-C04
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_writes.py` (politica: ogni gruppo conta, l'allowlist resta
  facoltativa per i soli task); `tests/unit/test_mcp_write_groups.py` e
  `tests/unit/test_mcp_server_write.py` (terza scrittura dei task rifiutata senza richiesta,
  contatore unico con i commenti, `writes_remaining` numerico, rifiuti e prova che non
  consumano)
- Passi:
  1. scrivere i test dei quattro criteri, rossi;
  2. adeguare i test di 15-C15 e 15-C11 che fissano l'esclusione dei task, citando ADR 0008;
  3. `writes.py`: `needs_allowlist` al posto di `budgeted` sul gruppo, `WritePolicy.budgeted`
     vera con qualunque gruppo;
  4. `server.py` e `tools_write.py`: `require_budget()` all'inizio dei tre strumenti dei task,
     `send_write()` e `write_identity()` senza l'eccezione;
  5. commit `fix(mcp): …` (18-T03).

### [x] T04 – Descrizioni dei task, aiuto della CLI e tetto in rete

- Criteri: 18-C05, 18-C06
- Dipende da: T03
- Test: snapshot dell'elenco degli strumenti (la frase `LIMIT` nelle tre descrizioni dei
  task); `tests/unit/test_mcp_http_writes.py` (persona A esaurisce il tetto con un task, la
  scrittura della persona B parte)
- Passi:
  1. scrivere il test di rete e l'asserzione sulla frase, rossi;
  2. spostare `LIMIT` in `tools_write.py`, importarla in `tools_posts.py`, aggiungerla alle
     descrizioni di `create_task`, `edit_task`, `delete_task`;
  3. help di `--max-writes` in `cli/mcp.py` e docstring di `max_writes` in `serve()`;
  4. rigenerare gli snapshot e rileggerne il diff;
  5. commit `fix(mcp): …` (18-T04).

### [x] T05 – Fase di scrittura con strumento, gruppo e id; modulo della traccia

- Criteri: 18-C13 (elenco chiuso dei campi)
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_write_trace.py` (nuovo): `write_outcome()` per ogni
  combinazione di fase ed errore; `log_write()` scrive solo i campi ammessi e scarta ogni
  altro nome; `WritePhase.note()` accumula gli id
- Passi:
  1. scrivere i test, rossi;
  2. `errors.py`: `WritePhase` con `tool`, `group`, `ids`, `dry_run` e `note()`, con
     predefiniti che lasciano verdi i test esistenti;
  3. `trace.py`: `write_outcome()` e `log_write()`;
  4. commit `fix(mcp): …` (18-T05). Nessun comportamento visibile cambia ancora.

### [x] T06 – Traccia delle scritture su stdio

- Criteri: 18-C07, 18-C08, 18-C09, 18-C10, 18-C11, 18-C14
- Dipende da: T03 (rifiuto del tetto anche per i task), T05
- Test: `tests/unit/test_mcp_write_trace.py`: una riga `ok` per ciascuno degli otto strumenti,
  con l'id creato dove c'è; `conflict`, `unknown_outcome`, `error`; i due rifiuti; `dry_run`;
  nessuna riga per letture, argomenti e validazione dei campi;
  `tests/unit/test_mcp_server_stdio.py`: `mcp.write` sullo standard error, standard output
  solo protocollo
- Passi:
  1. scrivere i test, rossi;
  2. `server.py`: `session()` scrive la riga all'uscita; `send_write()` segna la prova e
     prende gli id creati dalla risposta;
  3. `tools_write.py` e `tools_posts.py`: ogni strumento crea la `WritePhase` con strumento
     e gruppo e annota gli id man mano che li conosce;
  4. commit `fix(mcp): …` (18-T06).

### [x] T07 – Traccia in rete e assenza di contenuti

- Criteri: 18-C12, 18-C13
- Dipende da: T06
- Test: `tests/unit/test_mcp_http_logs.py`: `person` della riga `mcp.write` uguale a quello
  della riga di accesso della stessa richiesta; sequenza completa con valori sentinella in
  titolo, descrizione, commento, campi, nome ed email, assenti da tutti i log con `sub` e
  token; `tests/unit/test_mcp_write_trace.py`: su stdio nessun campo `person` e gli stessi
  valori sentinella assenti
- Passi:
  1. scrivere i test, rossi;
  2. `sources.py`: `trace_person()` nelle due sorgenti; `PersonSessions` riceve la funzione
     dell'id opaco;
  3. `http_server.py`: passa `ServerKeys.opaque_id`; `server.py`: la riga porta `person`
     quando la sorgente lo dà;
  4. commit `fix(mcp): …` (18-T07).

### [x] T08 – Scadenza delle registrazioni dei client

- Criteri: 18-C15, 18-C16, 18-C17, 18-C22
- Dipende da: T01, T02
- Test: `tests/unit/test_mcp_http_startup.py` e `tests/unit/test_cli_mcp.py` (precedenza
  dell'impostazione, valori non validi, codice `2`); `tests/unit/test_mcp_http_state.py`
  (registrazione non più valida oltre la durata, rinnovo che rimanda la scadenza, con
  l'orologio di py-key-value spostato); `tests/unit/test_mcp_bridge.py` (ponte con la
  registrazione scaduta: nuova registrazione, login, chiamata riuscita)
- Passi:
  1. scrivere i test, rossi;
  2. `http_settings.py`: `client_registration_ttl` in `HttpSettings`, predefiniti e
     validazione;
  3. `cli/mcp.py` e `mcp_server/__init__.py`: opzione `--client-registration-ttl` e argomento
     di `serve()`;
  4. `http_server.py`: la durata passa al provider; se T01 ha mostrato che il ponte non
     riconosce la scadenza, correzione in `bridge_client.py`;
  5. commit `fix(mcp): …` (18-T08).

### [x] T09 – Pulizia delle voci scadute

- Criteri: 18-C18, 18-C19, 18-C20
- Dipende da: T02
- Test: `tests/unit/test_mcp_http_state.py`: all'avvio resta solo la voce valida; con il
  `lifespan` attivo e l'intervallo ridotto il file della voce scaduta sparisce senza riavvio;
  `cull()` che solleva `OSError` lascia il ciclo in piedi, una richiesta contemporanea riesce
  e l'avviso porta il solo tipo dell'errore; `tests/unit/test_mcp_server_startup.py`: il
  logger `key_value` è tra quelli zittiti e redatti
- Passi:
  1. scrivere i test, rossi;
  2. `state_cleanup.py`: `StateCleaner` con la pulizia singola e il ciclo, intervallo
     iniettabile;
  3. `http_server.py`: `_state_store()` restituisce anche l'archivio su file; `lifespan` che
     pulisce all'avvio, avvia il ciclo e lo annulla all'arresto;
  4. `server.py`: `key_value` in `THIRD_PARTY_LOGGERS`;
  5. commit `fix(mcp): …` (18-T09).

### [x] T10 – Scadenza alle registrazioni già salvate

- Criteri: 18-C21
- Dipende da: T08, T09
- Test: `tests/unit/test_mcp_http_state.py`: una registrazione scritta senza scadenza la
  riceve all'avvio e il client ottiene token senza registrarsi di nuovo; una voce scritta con
  un'altra chiave resta byte per byte; un secondo avvio non cambia la scadenza; un file che
  non si capisce è lasciato com'è, con un avviso senza contenuti
- Passi:
  1. scrivere i test, rossi;
  2. `state_cleanup.py`: lettura dei file della collezione delle registrazioni, decifratura
     con la chiave del server, riscrittura attraverso l'archivio cifrato con la durata;
  3. `http_server.py`: la migrazione parte nel `lifespan` prima della pulizia;
  4. commit `fix(mcp): …` (18-T10).

### [ ] T11 – Documentazione del sito

- Criteri: 18-C23
- Dipende da: T04, T07, T10
- Test: nessun test automatico; si verifica con `uv run mkdocs build --strict` e rileggendo le
  quattro pagine
- Passi:
  1. `docs/guides/mcp-server.md`: il tetto vale per tutti i gruppi, task compresi; la riga
     `mcp.write`, i suoi campi e il livello `INFO`; avviso per chi usa i soli task;
  2. `docs/guides/mcp-network-server.md`: `client_registration_ttl` nella tabella delle
     impostazioni, pulizia dello stato, `person` nella traccia;
  3. `docs/cli.md` e `docs/logging.md`: opzione nuova, help di `--max-writes`, evento
     `mcp.write`;
  4. commit `docs: …` (18-T11).

### [ ] T12 – Chiusura: PRD e CLAUDE.md

- Criteri: nessuno (requisiti nuovi della spec)
- Dipende da: T11
- Test: nessun test automatico; si verifica con `uv run pre-commit run --all-files` e
  rileggendo il diff
- Passi:
  1. `specs/prd.md`: RNF-014c e RNF-014d con id definitivi; `client_registration_ttl` in
     RF-028a; RF-031 e RF-031b senza "da realizzare"; `writes_remaining` in RF-027b; §1 e §6
     dove nominano tetto e log; riga nella storia del documento;
  2. `CLAUDE.md`: tabella dei moduli (`trace.py`, `state_cleanup.py`, tetto per tutti i
     gruppi) e sintesi in "What This Project Is";
  3. commit `docs: …` (18-T12).

La riga di `ROADMAP.md` resta ⏳ fino al rilascio; la sezione M42 di `PROGRESS.md` la scrive
`/sddpa:verifica`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 18-C01 | T03 |
| 18-C02 | T03 |
| 18-C03 | T03 |
| 18-C04 | T03 |
| 18-C05 | T04 |
| 18-C06 | T04 |
| 18-C07 | T06 |
| 18-C08 | T06 |
| 18-C09 | T06 |
| 18-C10 | T06 |
| 18-C11 | T06 |
| 18-C12 | T07 |
| 18-C13 | T05, T07 |
| 18-C14 | T06 |
| 18-C15 | T08 |
| 18-C16 | T08 |
| 18-C17 | T08 |
| 18-C18 | T09 |
| 18-C19 | T09 |
| 18-C20 | T09 |
| 18-C21 | T10 |
| 18-C22 | T08 |
| 18-C23 | T11 |
