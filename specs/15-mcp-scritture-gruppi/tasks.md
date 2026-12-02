# Task 15 – Scritture del server MCP accese a gruppi: commenti, post custom e workflow

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regole comuni a ogni task con codice:

- I test si scrivono prima del codice. Si eseguono e si annota che sono rossi per il motivo giusto:
  modulo, funzione, opzione, strumento o campo che non esiste ancora.
- Poi si scrive il codice. Il commit arriva solo con i cinque controlli bloccanti verdi.
- Ogni test porta `# criterio: 15-Cmm` sulla riga sopra.
- Messaggi di commit in Conventional Commits, con la descrizione in italiano e l'id del task
  (`15-Tnn`) nella descrizione. Tipi: `test`, `build`, `refactor`, `feat(mcp)`, `feat(cli)`,
  `docs`.
- Gli snapshot syrupy nuovi o cambiati si generano con `--snapshot-update` e si leggono nel diff
  prima del commit.
- Nessuna rete esterna:
  - Interacta con `respx` (`assert_all_mocked=True`);
  - server su stdio con il `Client` in memoria di fastmcp (`mcp_helpers.connect`);
  - server di rete con gli helper della spec 14 (`mcp_http_helpers`, `FakeGoogle`).
- Test asincroni con `pytest-asyncio` in modalità `strict` e `@pytest.mark.asyncio` esplicito.
- Valori finti riconoscibili per i test dei log: titolo `Titolo-riservato-uno`, testo
  `Testo-riservato-uno`, commento `Commento-riservato-uno`, valore di campo
  `Valore-riservato-uno`; community in allowlist `12`, fuori allowlist `34`.
- Un test esistente che la spec cambia (identità con `task_writes_enabled`, 12 letture, rifiuto
  di `--enable-task-writes` in rete, descrizioni dei task) si aggiorna nello stesso task che
  cambia il comportamento, citando il criterio nuovo; nessun test si cancella.

## Elenco

### [x] T01 – Verifiche sul campo (manuale)

- Criteri: 15-C40
- Chi: maintainer, con il supporto di Claude per lo script usa e getta
- Dipende da: nessuno. T04, T05, T11, T15 e T16 aspettano il suo esito.
- Cosa fare: con la libreria sul branch e il tenant di prova (segreti in
  `tests/integration/.secrets/`, mai nel repository), un utente ordinario e una community di
  prova con campi custom, catalogo e un workflow con uno screen. Esiti in
  `specs/bozze/verifiche-spec-15.md`, senza dati personali (id e nomi finti dove servono).
  1. L'utente ordinario commenta (anche in risposta), crea un post (anche in bozza), lo
     modifica ed esegue una transizione nella community di prova; dove non può (community senza
     permessi, transizione non permessa), quale stato HTTP e quale messaggio riceve.
  2. Che cosa notifica Interacta per un commento, un post creato, un post modificato e una
     transizione (chi riceve la notifica).
  3. Delta di ogni elemento del sottoinsieme Markdown (paragrafi, a capo, grassetto, corsivo,
     link, elenchi puntati e numerati su due livelli, titoli 1 e 2, citazione, codice in linea):
     come lo rende l'interfaccia web nei post e nei commenti; i commenti accettano il formato `1`.
  4. Formato di scrittura accettato per i campi `DATE`, `DATETIME`, `LINK`,
     `GENERIC_ENTITY_LIST` e `DELTA_AREA`; un campo omesso in `edit-post` e in
     `edit-post-workflow-screen-data` risulta vuoto.
  5. Forma dei metadati dei campi di screen (`screen.fieldMetadatas` di
     `post-workflow-screen-data-for-edit`): chiavi di id, etichetta, tipo, obbligatorietà e
     catalogo; una fixture anonimizzata in `tests/fixtures/payloads/` per T15.
  6. `post-detail-by-client-uid` trova un post appena creato, anche in bozza; che cosa risponde
     per un `client_uid` sconosciuto.
  Un esito che contraddice la spec la fa precisare (con l'approvazione del maintainer) prima dei
  task che ne dipendono.
- Esito: eseguito il 2026-12-02 sulla community di prova 126 con l'utente ordinario 4477; esiti
  in [verifiche-spec-15.md](../bozze/verifiche-spec-15.md). Confermano commenti, creazione
  anche in bozza, ricerca per `client_uid`, delta conservato, `409`, rifiuti `403`/`400`. Le
  12 conclusioni del documento fanno precisare la spec prima di T04 (cataloghi e persone come
  `GENERIC_ENTITY_LIST`, obbligatori in bozza, `DELTA_AREA` riletto come lista, `403` sullo
  screen corrente, note di screen come commenti, citazione non resa, `DATETIME` in epoch e
  `LINK` come oggetto, forma riletta, `FEEDBACK`).

### [x] T02 – Test di caratterizzazione degli errori dei task

- Criteri: nessuno direttamente. Fissa ciò che 15-C34 e 15-C35 devono conservare per i task.
- Dipende da: nessuno
- Test: `test_mcp_server_write.py`: il testo intero dell'errore di `edit_task` su `409` e su
  timeout della scrittura, di `create_task` su `500`, e di `unknown_outcome_error()`, uguali a
  quelli di oggi.
- Passi:
  1. Scrivere i test contro il codice di oggi: devono essere verdi subito. Se uno è rosso,
     fermarsi e dirlo al maintainer.
  2. Controlli bloccanti. Commit: `test: caratterizzazione degli errori delle scritture dei task
     (15-T02)`.

### [x] T03 – Patch dei post in un modulo interno condiviso

- Criteri: 15-C42
- Dipende da: nessuno
- Test: `test_post_patch.py`: `to_write_value(s)`, `edit_base`, `copy_base`, `screen_base`,
  `merge_custom_data` importati da `pynteracta._post_patch`, sulle fixture
  `post_for_edit_response.json` e `workflow_screen_response.json`; `test_cli_posts_write.py`
  invariato e verde.
- Passi:
  1. Test nuovi (rossi: modulo assente).
  2. Spostare funzioni e costanti dei formati in `src/pynteracta/_post_patch.py`; la CLI le
     importa con gli stessi nomi.
  3. Controlli bloccanti; `git diff --stat tests/unit/test_cli_posts_write.py` vuoto. Commit:
     `refactor: patch dei post in un modulo interno condiviso (15-T03)`.

### [x] T04 – Markdown in delta con mistune

- Criteri: 15-C36
- Dipende da: T01 (passo 3, attributi resi; se un elemento non è reso, la spec si precisa prima)
- Test: `test_mcp_delta.py`, tabella parametrizzata Markdown → ops attese per ogni elemento del
  sottoinsieme, i casi letterali (titolo di terzo livello, blocco di codice, tabella, immagine,
  barrato, HTML, enfasi non chiusa) e il testo vuoto; il risultato è una stringa JSON
  `{"ops": [...]}` che termina con `\n`.
- Passi:
  1. `uv add --optional mcp "mistune>=3.1,<4"` e nel gruppo di sviluppo; `uv.lock` aggiornato.
  2. Test (rossi: modulo assente).
  3. `src/pynteracta/mcp_server/delta.py`: `markdown_to_delta` con l'AST di `mistune` e un
     renderer nostro; `mistune` importato dentro la funzione.
  4. Controlli bloccanti. Commit: `build(mcp): mistune e conversione del Markdown in delta
     (15-T04)`.

### [x] T05 – Delta in Markdown con la formattazione persa

- Criteri: 15-C37
- Dipende da: T04
- Test: `test_mcp_delta.py`: andata e ritorno per ogni caso del sottoinsieme; delta con
  sottolineato, colore, `header: 3`, menzione e immagine → testo e `formatting_lost: true`;
  delta della fixture `post_for_edit_response.json` → `formatting_lost: false`; stringa delta non
  JSON → testo vuoto e `formatting_lost: true`; lo stesso delta come `{"ops": [...]}` e come
  sola lista `[...]` (forma dei campi `DELTA_AREA` riletti, T01) → stesso Markdown.
- Passi:
  1. Test (rossi: funzione assente).
  2. `delta_to_markdown(delta) -> tuple[str, bool]` in `delta.py`.
  3. Controlli bloccanti. Commit: `feat(mcp): conversione del delta in Markdown (15-T05)`.

### [x] T06 – Politica delle scritture e contatore del tetto

- Criteri: 15-C16 (contatore), parte di 15-C04 e 15-C05 (rifiuti della politica)
- Dipende da: nessuno
- Test: `test_mcp_writes.py`:
  - `WritePolicy`: gruppi da elenchi con virgole e ripetuti, duplicati accettati una volta,
    nome sconosciuto, id non intero, `max_writes` < 1, gruppi oltre `tasks` senza allowlist →
    `ConfigurationError` che nomina l'opzione; ordine fisso dei gruppi;
  - `WriteBudget` con orologio simulato: chiave `"local"` senza azzeramento; due `sub` separati;
    `touch` prima di `idle_timeout` che non azzera; azzeramento dopo; `consume` oltre il tetto
    non permesso.
- Passi:
  1. Test (rossi: modulo assente).
  2. `src/pynteracta/mcp_server/writes.py` senza import di fastmcp.
  3. Controlli bloccanti. Commit: `feat(mcp): politica delle scritture e tetto per sessione
     (15-T06)`.

### [x] T07 – Errori delle scritture a gruppi

- Criteri: parte di 15-C34 e 15-C35 (suggerimenti per strumento)
- Dipende da: T02
- Test: `test_mcp_server_errors.py`: categorie `write_not_allowed` e `write_limit_reached` con i
  loro suggerimenti; `tool_error` e `unknown_outcome_error` con `conflict_hint` e
  `outcome_hint` di una `WritePhase`; senza suggerimenti della fase, il testo di T02 invariato.
- Passi:
  1. Test (rossi: categorie e campi assenti).
  2. `errors.py`: categorie, eccezioni `WriteNotAllowedError` e `WriteLimitReachedError`
     (suffisso `Error` voluto da ruff N818), suggerimenti nella `WritePhase`.
  3. Controlli bloccanti (T02 verde). Commit: `feat(mcp): errori delle scritture a gruppi
     (15-T07)`.

### [x] T08 – Contesto, registrazione per gruppo e argomenti di `serve()` su stdio

- Criteri: 15-C01 (stdio), 15-C03, 15-C07, 15-C43
- Dipende da: T06, T07
- Test: `test_mcp_write_groups.py`:
  - senza gruppi 12 letture di oggi e nessuna scrittura (`get_post_capabilities` arriva in T10);
    chiamata diretta a `create_task` senza `tasks` → strumento sconosciuto;
  - `build_server(enable_task_writes=True)`, `build_server(enable_writes=["tasks"])` e i due
    insieme: elenchi uguali;
  - variabili `PYNTERACTA_MCP_ENABLE_WRITES`, `PYNTERACTA_MCP_WRITE_COMMUNITIES`, chiavi in
    `[mcp_server]` e nel profilo: nessuna scrittura su stdio;
  - `build_server` con argomenti non validi → `ConfigurationError` come T06.
- Passi:
  1. Test (rossi: argomenti assenti).
  2. `ServerContext` con `policy`, `budget`, `check_community()`, `require_budget()`,
     `send_write()`; `ClientSource.budget_key()`; `_register` per gruppo (task da
     `tools_write.py`, gli altri gruppi registrano un elenco vuoto fino ai task che li riempiono).
  3. `serve()`, `build_server()`, `create_server()` con `enable_writes`, `write_communities`,
     `max_writes`, `dry_run_writes`; `enable_task_writes` aggiunge `tasks`.
  4. Controlli bloccanti. Commit: `feat(mcp): scritture accese a gruppi su stdio (15-T08)`.

### [x] T09 – Opzioni della CLI `mcp serve`

- Criteri: 15-C04, 15-C05 (stdio)
- Dipende da: T08
- Test: `test_cli_mcp.py` con `CliRunner`: `--enable-writes` ripetuta e con virgole,
  `--write-communities`, `--max-writes`, `--dry-run-writes` arrivano a `serve()`; gruppo
  sconosciuto, id non intero, `--max-writes 0` e `abc`, `comments` senza allowlist → codice `2`,
  opzione nel messaggio sullo standard error, nessuna rotta chiamata; le opzioni nuove con
  `--transport stdio` non sono rifiutate come opzioni di rete; help in inglese.
- Passi:
  1. Test (rossi: opzioni assenti).
  2. Opzioni in `cli/mcp.py`, fuori dal pannello "Network server".
  3. Controlli bloccanti. Commit: `feat(cli): opzioni delle scritture a gruppi in mcp serve
     (15-T09)`.

### [x] T10 – Identità, istruzioni, avvisi e `get_post_capabilities`

- Criteri: 15-C11, 15-C12 (stdio), 15-C41, 15-C29, 15-C01 (13 letture)
- Dipende da: T08
- Test:
  - `test_mcp_write_groups.py`: `get_current_identity` con `write_groups`, `write_communities`,
    `dry_run`, `max_writes`, `writes_remaining` (`null` con i soli task), senza
    `task_writes_enabled`; istruzioni senza gruppi e con gruppi, prova accesa e spenta; avviso
    del service account con i gruppi, sullo standard error e nell'identità;
  - `test_mcp_server_read.py`: `get_post_capabilities` dalla fixture
    `get_post_capabilities_response.json`; 13 strumenti senza gruppi;
  - test esistenti su `task_writes_enabled` e sui 12 strumenti aggiornati a 15-C11 e 15-C01;
    snapshot di `test_mcp_server_startup.ambr` rigenerato e letto.
- Passi:
  1. Test (rossi).
  2. `identity()` del contesto, `server_instructions(policy, mode)`, avvisi con i gruppi in
     `server.py`; `sources.py` senza `task_writes_enabled`.
  3. `get_post_capabilities` in `tools_read.py` e riduzione in `results.py`.
  4. Controlli bloccanti. Commit: `feat(mcp): identità, istruzioni e capacità del post
     (15-T10)`.

### [x] T11 – Validazione dei campi e cache dei cataloghi

- Criteri: 15-C18 (validazione), 15-C38 (conversione dei campi delta), 15-C45 (conversioni di
  `DATETIME`, `LINK`, `DATE` e forma d'ingresso), 15-C46 (obbligatori facoltativi), 15-C48
  (`notifies`, `creates_comment`)
- Dipende da: T01 (passi 4 e 5, fatto), T04
- Test: `test_mcp_fields.py`:
  - `FieldSpec` dalla fixture `post_definition.json`, da una definizione anonimizzata con i
    tipi visti in T01 (`DATE`, `DATETIME`, `LINK`, `FLAG`, `BIGINT`, `ENUM_LIST` con
    `enumValues`, `TEXT_AREA`, `FEEDBACK`, `GENERIC_ENTITY_LIST` di catalogo, post e persone)
    e dai metadati di screen di T01; `entity_kind`, `catalog_id`, `notifies`,
    `creates_comment`;
  - per ogni tipo un valore valido convertito nella forma di scrittura (`DELTA_AREA` in delta,
    `DATETIME` ISO con offset diversi → epoch in ms dello stesso istante, `LINK` URL →
    `{"url": …}` e oggetto con `label` com'è, `DATE` invariato, `null` conservato) e uno
    sbagliato (anche un URL senza schema) → `ArgumentError` con id ed etichetta, senza il
    valore (stringa `Valore-riservato-uno` assente dal messaggio);
  - campo sconosciuto, `FEEDBACK`, voce assente dagli `enumValues`, obbligatorio mancante (sui
    soli valori passati e sul risultato unito) e nessun controllo degli obbligatori con
    `check_required=False`;
  - `to_input_value`: epoch → ISO con offset locale, oggetto link senza etichetta → URL e con
    etichetta → oggetto, delta (lista o `{"ops"}`) → Markdown, riferimenti → id; il valore
    mostrato, ripassato a `validate_values`, dà la forma di scrittura letta;
  - `CatalogCache` (solo `GENERIC_ENTITY_LIST` di catalogo) con orologio simulato: una lettura di tutte le pagine, riuso entro 300 s,
    nuova lettura dopo, una rilettura alla voce mancante, chiavi di sessione separate.
- Passi:
  1. Test (rossi: modulo assente).
  2. `src/pynteracta/mcp_server/fields.py`.
  3. Controlli bloccanti. Commit: `feat(mcp): validazione dei campi custom e di screen
     (15-T11)`.

### [x] T12 – Task: allowlist, prova, fonti delle persone

- Criteri: 15-C14, 15-C17 (task), 15-C20 (task), 15-C21 (task)
- Dipende da: T08, T07
- Test: `test_mcp_server_write.py`:
  - allowlist `[12]`: `create_task`, `edit_task`, `delete_task` su un post (o un task di un
    post) della community `34` → `write_not_allowed`, nessuna rotta di scrittura chiamata; senza
    allowlist i test di oggi restano verdi;
  - prova: corpo, metodo e percorso dei tre strumenti, rilettura del task per `edit_task`, `null`
    per il corpo di `delete_task`, nessuna rotta di scrittura chiamata;
  - descrizioni di `create_task` ed `edit_task` con assegnatari e osservatori letti con
    `get_task`; snapshot aggiornato;
  - T02 verde.
- Passi:
  1. Test (rossi).
  2. `tools_write.py`: allowlist con `check_community`, invio da `send_write`, `_PEOPLE`
     condiviso e allineato all'ADR 0005, suggerimenti nella `WritePhase`.
  3. Controlli bloccanti. Commit: `feat(mcp): allowlist e prova per le scritture dei task
     (15-T12)`.

### [x] T13 – Gruppo `comments`: `add_comment`

- Criteri: 15-C22, 15-C13 (commenti), 15-C15, 15-C17 (commenti), 15-C34/35 (commenti)
- Dipende da: T04, T08, T10
- Test: `test_mcp_server_posts.py`:
  - corpo con delta, `commentFormat: 1`, `parentCommentId`, `clientUid` UUID; una sola
    richiesta; risultato; testo vuoto o di spazi → `validation`;
  - community `34` → `write_not_allowed`;
  - `--max-writes 2`: una riuscita, una con `409`, la terza → `write_limit_reached` senza
    richiesta; un rifiuto di validazione prima non consuma; `create_task` parte ancora; prova con
    tetto raggiunto → `write_limit_reached`;
  - prova: corpo restituito, `writes_remaining` invariato;
  - timeout, rete, `500`, `2xx` non JSON sulla scrittura → `unknown_outcome` con
    `list_post_comments` e il `client_uid`; lo stesso errore sulla rilettura del post →
    categoria normale.
- Passi:
  1. Test (rossi: strumento assente).
  2. `tools_posts.py` con la registrazione per gruppo e `add_comment`; riduzione in
     `results.py`.
  3. Controlli bloccanti. Commit: `feat(mcp): gruppo comments, add_comment (15-T13)`.

### [x] T14 – Gruppo `posts`: `create_post` e `find_post_by_client_uid`

- Criteri: 15-C23, 15-C24, 15-C18 (creazione), 15-C46 (creazione in bozza),
  15-C13/15-C17/15-C35 (creazione)
- Dipende da: T11, T13
- Test: `test_mcp_server_posts.py`:
  - corpo con titolo, descrizione in delta, `descriptionFormat: 1`, `customData` validato,
    `draft`, `clientUid`; senza `visibility`, `announcement`, `workflowInitStateId`; risultato
    con lo stesso `client_uid`; titolo vuoto → `validation`;
  - casi di validazione di 15-C18 senza scrittura; con `draft: true` e l'obbligatorio mancante
    la creazione parte (15-C46);
  - community `34` → `write_not_allowed`; prova; esito sconosciuto con
    `find_post_by_client_uid` e il `client_uid`;
  - `find_post_by_client_uid`: post ridotto; `404` → risultato vuoto.
- Passi:
  1. Test (rossi).
  2. Strumenti in `tools_posts.py`, riduzioni in `results.py`.
  3. Controlli bloccanti. Commit: `feat(mcp): gruppo posts, creazione e ricerca per client_uid
     (15-T14)`.

### [x] T15 – Gruppo `posts`: `get_post_for_edit` ed `edit_post`

- Criteri: 15-C25, 15-C26, 15-C27, 15-C28, 15-C18 (modifica), 15-C46 (modifica di una bozza),
  15-C48 (`get_post_for_edit`), 15-C34/35 (modifica)
- Dipende da: T03, T05, T11, T14
- Test: `test_mcp_server_posts.py`:
  - `get_post_for_edit` dalla fixture: descrizione in Markdown, `formatting_lost`, campi in forma
    d'ingresso con tipo, obbligatorietà e `notifies`, `draft`, visibilità, community,
    `occ_token`;
  - `edit_post` con il solo titolo: delta letto, `descriptionFormat: 1`, campi in id,
    visibilità, URL con il token del modello diverso da quello della rilettura; `draft: true`
    nel corpo per un post letto in bozza, nessun `draft` per uno pubblicato; in bozza un `null`
    sull'obbligatorio passa (15-C46);
  - descrizione nuova: nessun pezzo del delta letto; senza campi → `validation` senza
    richieste; `custom_fields` unito chiave per chiave, `null` arriva come `null` nel corpo,
    `null` su obbligatorio di un post pubblicato → `validation`;
  - community `34` → `write_not_allowed`; prova; `409` → `conflict` con `get_post_for_edit`;
    esito sconosciuto con `get_post_for_edit`.
- Passi:
  1. Test (rossi).
  2. Strumenti in `tools_posts.py` con `_post_patch.edit_base`; riduzioni in `results.py`.
  3. Controlli bloccanti. Commit: `feat(mcp): gruppo posts, modifica come patch (15-T15)`.

### [ ] T16 – Gruppo `workflow`: screen, transizioni e modifica dello screen

- Criteri: 15-C30, 15-C31, 15-C32, 15-C33, 15-C19, 15-C47, 15-C48 (`get_workflow_screen`),
  15-C34/35 (workflow)
- Dipende da: T01 (passo 5, fatto), T03, T11, T13
- Test: `test_mcp_server_posts.py`:
  - fixture anonimizzata `screen_with_fields_response.json` preparata dalla risposta salvata in
    T01 (`plans/verifiche-15-out/`), con etichette, valori e id sostituiti;
  - `get_workflow_screen` senza e con `operation_id` (query `workflowOperationId`), campi con
    `notifies` e `creates_comment`, e `screen_occ_token`; con `can_edit_workflow_screen_data`
    falso nessuna lettura dello screen e risultato senza campi (15-C47);
  - transizione non permessa → `validation` con l'id e nessuna `POST`; permessa senza screen →
    nuovo stato e transizioni; con screen → valori letti in id, sostituiti chiave per chiave,
    `screenOccToken` del modello;
  - `edit_workflow_screen`: corpo unito, URL con il token del modello, token successivo; stato
    senza screen modificabile (`can_edit_workflow_screen_data` falso) o senza campi →
    `validation` senza scrittura;
  - validazione dei campi di screen come 15-C18; community `34` → `write_not_allowed`; prova;
    `409` → `conflict` con `get_workflow_screen`; esito sconosciuto con `get_post` per la
    transizione e `get_workflow_screen` per lo screen.
- Passi:
  1. Test (rossi).
  2. Strumenti in `tools_posts.py`, riduzioni in `results.py`.
  3. Controlli bloccanti. Commit: `feat(mcp): gruppo workflow, transizioni e screen (15-T16)`.

### [ ] T17 – Elenchi per combinazione, strumenti vietati, descrizioni e log

- Criteri: 15-C02, 15-C06, 15-C13, 15-C17, 15-C20, 15-C21, 15-C34, 15-C35, 15-C38, 15-C39
  (stdio), 15-C45 (quattro strumenti), 15-C48 (descrizioni)
- Dipende da: T12, T13, T14, T15, T16
- Test: `test_mcp_write_groups.py`:
  - snapshot dell'elenco su stdio per le sei combinazioni di 15-C02, in
    `test_mcp_write_groups.ambr`;
  - per le 16 combinazioni nessun nome con `delete_post`, `mark`, `admin`; chiamando ogni
    strumento con risposte simulate nessuna richiesta a `delete-post`, `mark-post-as-erasable` o
    sotto `admin/`;
  - tabella su tutti gli strumenti di scrittura: allowlist, prova, `409` (dove c'è un token),
    esito sconosciuto, campo `DELTA_AREA` in Markdown, `DATETIME` in ISO e `LINK` come URL nei
    quattro strumenti con campi;
  - descrizioni di `create_post`, `edit_post`, `execute_workflow_operation` ed
    `edit_workflow_screen`: persone dei campi con `notifies` avvisate, note con
    `creates_comment` che diventano commenti;
  - tutte le descrizioni di scrittura: conferma, `unknown_outcome`, fonti di `_PEOPLE` dove si
    passano id di persone; nessuno strumento di ricerca di persone;
  - log a livello `DEBUG` con le stringhe riservate, con e senza prova: assenti.
- Passi:
  1. Test, che dove T12–T16 hanno già realizzato il comportamento sono verdi subito; un rosso è
     un difetto da correggere qui.
  2. Controlli bloccanti. Commit: `test(mcp): scritture a gruppi, combinazioni e difese comuni
     (15-T17)`.

### [ ] T18 – Impostazioni di rete delle scritture

- Criteri: 15-C08, 15-C05 (rete)
- Dipende da: T06
- Test: `test_mcp_http_startup.py`: le quattro impostazioni da opzione, variabile e
  `[mcp_server]` con la precedenza; elenchi con virgole e liste TOML, booleano `true`/`false` e
  booleano TOML; valori non validi → codice `2` con il nome; gruppi oltre `tasks` senza
  allowlist → codice `2` con `--write-communities`.
- Passi:
  1. Test (rossi: chiavi sconosciute).
  2. `http_settings.py`: chiavi, parsing, `HttpSettings.policy`.
  3. Controlli bloccanti. Commit: `feat(mcp): impostazioni di rete delle scritture a gruppi
     (15-T18)`.

### [ ] T19 – Scritture in rete: avvio, tetto per persona, parità con stdio

- Criteri: 15-C09, 15-C10, 15-C16 (rete), 15-C01 (rete), 15-C12 (rete), 15-C39 (rete)
- Dipende da: T17, T18
- Test:
  - `test_mcp_http_startup.py`: `--enable-task-writes` e `--enable-writes` con allowlist non
    rifiutati, il server parte (sostituisce il test di 14-C06); `audit_log_bodies` con gruppi
    accesi → codice `2`;
  - `test_mcp_http_writes.py`: due persone (`sub-finto-A`, `sub-finto-B`) con conteggi separati;
    chiamata prima di `session_idle_timeout` che non azzera, azzeramento dopo (orologio
    simulato); chiusura della `PersonSession` oltre `max_sessions` che non azzera;
  - `test_mcp_http_tools.py`: elenchi rete e stdio uguali per le sei combinazioni (sostituisce
    14-C02); per ogni strumento di scrittura, stessi risultati ed errori nei due trasporti;
    istruzioni uguali salvo la frase sull'identità;
  - log del server di rete senza le stringhe riservate e senza `sub`.
- Passi:
  1. Test (rossi).
  2. `http_server.py`: contesto con politica e contatore per persona, istruzioni, strumenti dei
     gruppi accesi; `WriteActivityMiddleware` in `rate_limit.py`, prima del limite di frequenza.
  3. `__init__.py`: cade il rifiuto in rete; gli argomenti entrano nelle opzioni.
  4. Controlli bloccanti. Commit: `feat(mcp): scritture a gruppi nel server di rete (15-T19)`.

### [ ] T20 – Documentazione

- Criteri: 15-C44
- Dipende da: T01, T19
- Verifica: `uv run mkdocs build --strict` e rilettura del maintainer.
- Passi:
  1. `docs/guides/mcp-server.md`: gruppi, allowlist, tetto, prova, Markdown e formattazione
     persa, percorso consigliato (prova, una community, le altre), avvertenze su contenuti non
     fidati, notifiche (esiti di T01) e identità tecnica.
  2. `docs/guides/mcp-network-server.md`: accensione in rete e tabella delle impostazioni.
  3. `docs/cli.md` (opzioni di `mcp serve`), `docs/api/mcp_server.md` (argomenti di `serve()`).
  4. `docs/index.md` e `README.md`: il server MCP scrive a gruppi, su stdio e in rete, senza
     numeri di versione.
  5. Controlli bloccanti e `mkdocs build --strict`. Commit: `docs: guida alle scritture a gruppi
     del server MCP (15-T20)`.

### [ ] T21 – Chiusura: PRD, `CLAUDE.md` e guida

- Criteri: nessuno. Si verifica con la rilettura del maintainer e con la verifica.
- Dipende da: T20
- Passi:
  1. PRD, requisiti nuovi: RF-031a…RF-031e sotto RF-031, realizzato.
  2. PRD, precisazioni: RF-027b, RF-027c, RF-027d, RF-027e, RF-028, RF-028a, RF-028f; §1, §2,
     §6, §7 come in "Requisiti nuovi" della spec; "Storia del documento".
  3. `CLAUDE.md`: introduzione (scritture a gruppi realizzate), mappa dei moduli
     (`_post_patch.py`, `writes.py`, `delta.py`, `fields.py`, `tools_posts.py`), "Stack"
     (`mistune` nell'extra `mcp`).
  4. Controlli bloccanti e di verifica aggiuntivi. Commit: `docs: chiusura della spec 15, PRD e
     CLAUDE.md (15-T21)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 15-C01 | T08, T10, T19 |
| 15-C02 | T17 |
| 15-C03 | T08 |
| 15-C04 | T06, T09 |
| 15-C05 | T06, T09, T18 |
| 15-C06 | T17 |
| 15-C07 | T08 |
| 15-C08 | T18 |
| 15-C09 | T19 |
| 15-C10 | T19 |
| 15-C11 | T10 |
| 15-C12 | T10, T19 |
| 15-C13 | T13, T14, T15, T16, T17 |
| 15-C14 | T12 |
| 15-C15 | T13 |
| 15-C16 | T06, T19 |
| 15-C17 | T12, T13, T14, T15, T16, T17 |
| 15-C18 | T11, T14, T15 |
| 15-C19 | T16 |
| 15-C20 | T12, T17 |
| 15-C21 | T12, T17 |
| 15-C22 | T13 |
| 15-C23 | T14 |
| 15-C24 | T14 |
| 15-C25 | T15 |
| 15-C26 | T15 |
| 15-C27 | T15 |
| 15-C28 | T15 |
| 15-C29 | T10 |
| 15-C30 | T16 |
| 15-C31 | T16 |
| 15-C32 | T16 |
| 15-C33 | T16 |
| 15-C34 | T07, T15, T16, T17 |
| 15-C35 | T07, T13, T14, T15, T16, T17 |
| 15-C36 | T04 |
| 15-C37 | T05 |
| 15-C38 | T11, T17 |
| 15-C39 | T17, T19 |
| 15-C40 | T01 |
| 15-C41 | T10 |
| 15-C42 | T03 |
| 15-C43 | T08 |
| 15-C44 | T20 |
| 15-C45 | T11, T17 |
| 15-C46 | T11, T14, T15 |
| 15-C47 | T16 |
| 15-C48 | T11, T15, T16, T17 |
