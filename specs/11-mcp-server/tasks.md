# Task 11 – Server MCP locale su stdio

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regole comuni a ogni task con codice:

- I test si scrivono prima del codice. Si eseguono e si annota che sono rossi per il motivo giusto:
  modulo, funzione, strumento, flag o campo che non esiste ancora.
- Poi si scrive il codice. Il commit arriva solo con i cinque controlli bloccanti verdi.
- Ogni test porta `# criterio: 11-Cmm` sulla riga sopra.
- Messaggi di commit in Conventional Commits, con la descrizione in italiano e l'id del task nella
  descrizione. Tipi: `test`, `feat(posts)`, `refactor`, `build`, `feat(mcp)`, `feat(cli)`, `docs`.
- Gli snapshot syrupy nuovi si generano con `--snapshot-update` e si leggono nel diff prima del
  commit.
- Nessuna rete esterna e nessun browser reale:
  - `respx` con `assert_all_mocked=True`;
  - `MemoryKeychain` di `tests/unit/google_fakes.py` per la sessione Google;
  - server HTTP finto su `127.0.0.1` solo per il sottoprocesso di T15.
- Test asincroni con `pytest-asyncio` in modalità `strict` e `@pytest.mark.asyncio` esplicito.
- Valori finti nei fixture, scelti per essere riconoscibili nei test dei log:
  - titoli `Titolo-riservato-…`;
  - testi `Testo-riservato-…`;
  - persone `Mario Rossi` / `mario.rossi@example.org`.

## Elenco

### [x] T01 – Test di caratterizzazione di filtri dei post e destinazione dei log

- Criteri: nessuno direttamente. Fissa il comportamento che 11-C35 e 11-C37 devono conservare.
- Dipende da: nessuno
- Test:
  - `tests/unit/test_api_posts.py`: `list_in_community` senza kwargs nuovi. Il corpo contiene le
    chiavi di `_DEFAULT_COMMUNITY_POST_FILTERS` e non contiene `toManageStandardTasks` né
    `toManageProcesses`.
  - `tests/unit/test_cli_posts.py`: `posts list --community …` produce lo stesso corpo.
  - `tests/unit/test_logging.py`: dopo `setup_default_logging("DEBUG", audit=True)`, una riga
    del logger `pynteracta` e una dell'audit su console finiscono su stderr. Stdout resta vuoto
    (`capsys`).
- Passi:
  1. Scrivere i tre test contro il codice di oggi. Devono essere verdi subito. Se uno è rosso, il
     piano descrive male il comportamento attuale: fermarsi e dirlo al maintainer.
  2. Controlli bloccanti. Commit: `test: caratterizzazione dei filtri dei post e dei log su stderr
     (11-T01)`.

### [x] T02 – Filtri dei post con task standard e transizioni da gestire

- Criteri: 11-C35
- Dipende da: T01
- Test:
  - `test_api_posts.py`: `list_in_community(..., to_manage_standard_tasks=True,
    to_manage_processes=True)` invia i due campi a `true` in `communityPostFilters`. Stessa cosa
    per `iterate_in_community`.
  - `test_cli_posts.py`: `posts list --to-manage-standard-tasks --to-manage-processes` invia lo
    stesso corpo.
  - I test di T01 restano verdi.
- Passi:
  1. Scrivere i test e vederli rossi (kwarg e flag inesistenti).
  2. `api/posts.py`: aggiungere i due kwargs e le docstring. I campi si inviano solo se indicati,
     come `onlyPinned`.
  3. `cli/posts.py`: aggiungere i due flag con help in inglese.
  4. Controlli bloccanti. Commit: `feat(posts): filtri dei post con task standard e transizioni
     da gestire (11-T02)`.

### [x] T03 – Hashtag del post nella façade

- Criteri: 11-C36
- Dipende da: nessuno
- Test: `tests/unit/test_facade_posts.py`.
  - `Post.hashtags` su un payload con due hashtag restituisce id e nome.
  - Senza `hashtags` nel payload restituisce `[]`.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `models/facade/posts.py`: aggiungere la façade `PostHashtag` (id e nome da dict, con `.raw`)
     e la proprietà `Post.hashtags`.
  3. Controlli bloccanti. Commit: `feat(posts): hashtag del post nella façade (11-T03)`.

### [x] T04 – Patch dei task in un modulo condiviso

- Criteri: nessuno direttamente. Prepara 11-C28.
- Dipende da: nessuno
- Test: i test di `edit` in `tests/unit/test_cli_tasks.py`, già esistenti, restano verdi senza
  cambiare le asserzioni.
- Passi:
  1. Spostare `_edit_base` e `_drop_delta_if_plain` da `cli/tasks.py` a `src/pynteracta/_task_patch.py`.
     Diventano `task_edit_base` e `drop_delta_if_plain`, con le stesse docstring tradotte nel
     modulo nuovo.
  2. In `cli/tasks.py` importarle da lì, mantenendo l'alias `_edit_base` usato da
     `test_cli_tasks.py`.
  3. Controlli bloccanti e copertura di `_task_patch.py` (≥ 85 %). Commit: `refactor: patch dei
     task in un modulo condiviso da CLI e server (11-T04)`.

### [x] T05 – Dipendenza fastmcp e test sulle ipotesi del piano

- Criteri: nessuno direttamente. Verifica le ipotesi su cui poggiano 11-C03, 11-C04, 11-C07,
  11-C17, 11-C27 e 11-C34.
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_fastmcp_contract.py`, che fissa i comportamenti di fastmcp di cui il
  server ha bisogno e scatta se un aggiornamento li cambia:
  - un middleware riceve gli errori di validazione degli argomenti e può trasformarli in un
    `ToolError` con un testo nostro;
  - `list_tools()` del `Client` in memoria espone le annotazioni `readOnlyHint` e
    `destructiveHint`;
  - uno strumento sincrono gira fuori dal thread del ciclo degli eventi;
  - con `FASTMCP_SHOW_SERVER_BANNER=false` e `FASTMCP_CHECK_FOR_UPDATES=off` impostate prima
    dell'import, `fastmcp.settings` le riporta;
  - con `mask_error_details=True` un'eccezione qualunque torna senza il suo messaggio.
- Passi:
  1. `pyproject.toml`: extra `mcp = ["fastmcp>=4.2.4,<4.3", "keyring>=25"]`. Nel gruppo dev
     aggiungere `fastmcp>=4.2.4,<4.3` e `pytest-asyncio`. Poi `uv lock` e `uv sync`.
  2. Scrivere i test. Il primo giro dice quali ipotesi reggono; i test si fermano sul
     comportamento reale.
  3. Se un'ipotesi non regge, applicare l'alternativa prevista dai "Rischi" del piano. Annotarla
     qui sotto, nell'esito del task, e dirla al maintainer prima di T06.
  4. Se fastmcp non è tipato, aggiungere un override mypy. Poi controlli bloccanti. Commit:
     `build: dipendenza fastmcp nell'extra mcp e test sulle sue garanzie (11-T05)`.
- Esito: fastmcp 4.2.4. Tutte le ipotesi reggono, nessuna alternativa dei "Rischi" applicata.
  - Il middleware (`on_call_tool`) riceve gli errori di validazione degli argomenti come
    `fastmcp.exceptions.ValidationError` e può sostituirli con un `ToolError`. Il messaggio
    originale contiene il valore passato (`input_value=…`): la traduzione non deve riportarlo.
  - Lo strumento sconosciuto arriva al middleware come `NotFoundError`, che non è un
    `ValidationError`: va lasciato passare e torna al client come errore `Unknown tool`.
  - Le annotazioni tornano da `list_tools()` con nomi `snake_case` (`read_only_hint`,
    `destructive_hint`); i nomi camelCase funzionano ma emettono un avviso di deprecazione.
  - Gli strumenti sincroni girano in un thread di lavoro; `mask_error_details=True` nasconde il
    messaggio delle eccezioni inattese.
  - fastmcp è tipato (`py.typed`): nessun override mypy.
  - Con `FASTMCP_LOG_ENABLED=false` i log di fastmcp non spariscono: senza handler propri
    finiscono nel `lastResort` di Python, su stderr, compresa la traccia delle eccezioni
    inattese. Lo stdout resta pulito; T06 toglie la traccia da quei record, perché il messaggio
    di un'eccezione può contenere dati letti da Interacta.
  - `pyproject.toml`: `asyncio_mode = "strict"` e `asyncio_default_fixture_loop_scope =
    "function"` per `pytest-asyncio`.

### [x] T06 – Scheletro di `pynteracta.mcp_server`: avvio, log, avvisi

- Criteri: 11-C04, 11-C11 (parte dello standard error), 11-C37
- Dipende da: T05
- Test: `tests/unit/test_mcp_server_startup.py`; helper in `tests/unit/mcp_helpers.py`.
  - Avvio senza rete né browser.
  - Avvisi del service account (con e senza scritture) nei log su stderr.
  - `serve()` con `run` sostituito porta gli handler su stderr. Senza fastmcp solleva
    `ImportError` che nomina `pynteracta[mcp]`.
  - Il sottoprocesso `import pynteracta` con fastmcp bloccato termina con `0` e non configura
    structlog.
  - `build_server` con un profilo inesistente solleva `ConfigurationError` senza rete.
- Passi:
  1. Scrivere `mcp_helpers.py`:
     - config temporanea con un profilo service account (`tests/fixtures/sa_key.json`) e un
       profilo `google_oauth2`;
     - rotte respx del token e dell'identità;
     - fixture del `Client` in memoria.
  2. Scrivere i test e vederli rossi.
  3. Scrivere `_fastmcp_env.py`, con le impostazioni forzate.
  4. Scrivere `__init__.py` (`serve`, `build_server`, import pigro) e `server.py`:
     - `ServerContext` con lock, client pigro e avvisi;
     - `FastMCP(..., instructions=..., mask_error_details=True)`;
     - logger di terze parti almeno a `WARNING`.
  5. Controlli bloccanti. Commit: `feat(mcp): scheletro del server MCP con avvio senza rete e log
     su stderr (11-T06)`.

### [x] T07 – Traduzione degli errori e lettura degli argomenti

- Criteri: nessuno direttamente. È la base di 11-C17, 11-C27, 11-C30, 11-C32 e 11-C33, dimostrati
  attraverso gli strumenti in T08–T12.
- Dipende da: T06
- Test: `tests/unit/test_mcp_server_errors.py`, con test unitari delle funzioni:
  - `tool_error()` per ogni categoria, in lettura e in scrittura. In scrittura conta se è fallita
    la richiesta di scrittura o un'altra.
  - Il formato del testo, con le parti facoltative.
  - `parse_zoned` con e senza offset.
  - `check_page_size` su 0, 1, 20 (predefinita), 50 e 51.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. Scrivere `errors.py`: categorie, testi "cosa fare", `ArgumentError`, `tool_error`,
     `ErrorTranslationMiddleware` (o l'alternativa scelta in T05).
  3. Scrivere `inputs.py`: `parse_zoned`, `check_page_size`, conversione di `field_filters`.
  4. Registrare il middleware in `build_server`. Controlli bloccanti. Commit: `feat(mcp):
     traduzione degli errori e lettura degli argomenti (11-T07)`.

### [x] T08 – Identità e community

- Criteri: 11-C09, 11-C10, 11-C11 (parte dello strumento), 11-C12, 11-C13, 11-C14, 11-C15
- Dipende da: T07
- Test: `tests/unit/test_mcp_server_read.py` (identità, community, definizione) e
  `test_mcp_server_errors.py` (sessione assente, `invalid_grant`, `invalid_client`, timeout verso
  Google, portachiavi non disponibile). Dopo ciascun errore il server risponde alla chiamata
  successiva.
- Passi:
  1. Scrivere i test e vederli rossi (strumenti inesistenti).
  2. `results.py`: `local_iso`, `person`, `community`, `post_definition`. Fixture che imposta
     `TZ=Europe/Rome` con `time.tzset()`.
  3. `tools_read.py`: `register_read_tools` con `get_current_identity`, `list_communities`
     (endpoint `view-post`), `get_community`, `get_post_definition`.
  4. Controlli bloccanti. Commit: `feat(mcp): strumenti dell'identità e delle community (11-T08)`.

### [x] T09 – Ricerca, stream e dettaglio dei post

- Criteri: 11-C16, 11-C17, 11-C18, 11-C19
- Dipende da: T02, T03, T08
- Test: `test_mcp_server_read.py`, che copre:
  - `search_posts` con tutti i filtri: il corpo della richiesta e `next_cursor`;
  - una pagina oltre 50 o pari a 0, una data senza offset e un `field_filters` non valido: tutti
    danno `validation` senza ricerca;
  - `list_global_stream`;
  - `get_post`, con hashtag, conteggio dei task, date con offset ed email dell'autore.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `results.py`: `post_summary`, `post_detail`, `page`.
  3. `tools_read.py`: `search_posts` (che legge la definizione per `validate_with` solo quando ci
     sono `field_filters`), `list_global_stream` e `get_post`, con l'avvertenza sul contenuto di
     terzi.
  4. Controlli bloccanti. Commit: `feat(mcp): ricerca, stream e dettaglio dei post (11-T09)`.

### [x] T10 – Storia, commenti, allegati, voci di catalogo e task

- Criteri: 11-C20, 11-C21, 11-C22, 11-C23, 11-C24, 11-C26
- Dipende da: T09
- Test: `test_mcp_server_read.py`, che copre i cinque strumenti. Il test di 11-C26 è
  parametrizzato sugli strumenti paginati e controlla una sola chiamata anche con
  `nextPageToken`. Per gli allegati nessuna chiave `*link*` deve comparire nel risultato.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `results.py`: `history_event` (id e titolo dei task dal campo `tasks`), `comment`,
     `attachment`, `catalog_entry` e `task` (con `occ_token` e link al post).
  3. `tools_read.py`: `list_post_history`, `list_post_comments`, `list_post_attachments`,
     `list_catalog_entries` e `get_task`.
  4. Controlli bloccanti. Commit: `feat(mcp): storia, commenti, allegati, voci di catalogo e
     dettaglio dei task (11-T10)`.

### [x] T11 – Elenco delle letture, annotazioni ed errori in lettura

- Criteri: 11-C05, 11-C07 (letture), 11-C08, 11-C32, 11-C33
- Dipende da: T10
- Test:
  - `test_mcp_server_startup.py`: snapshot syrupy dei 12 strumenti, annotazioni di sola lettura
    e frase dell'avvertenza nelle sei descrizioni.
  - `test_mcp_server_errors.py`, che copre:
    - `403`, `404`, `400`, `500` e timeout in lettura, con stato e `request_id`;
    - un body con JWT e `token`, assenti dal testo;
    - un'eccezione inattesa in una riduzione, che torna mascherata.
- Passi:
  1. Scrivere i test. Lo snapshot si genera con `--snapshot-update` e si rilegge; i test sugli
     errori devono essere rossi dove la traduzione manca.
  2. Correggere descrizioni e traduzione finché i test passano. Nessun comportamento oltre la
     spec.
  3. Controlli bloccanti. Commit: `test(mcp): elenco delle letture, annotazioni ed errori in
     lettura (11-T11)`. Il tipo diventa `feat(mcp)` se cambia codice di produzione.

### [x] T12 – Scritture dei task

- Criteri: 11-C06, 11-C07 (scritture), 11-C27, 11-C28, 11-C29, 11-C30, 11-C31
- Dipende da: T04, T11
- Test: `tests/unit/test_mcp_server_write.py` e lo snapshot dei 15 strumenti in
  `test_mcp_server_startup.py`. Coprono:
  - senza flag, la chiamata diretta a `create_task` non trova lo strumento;
  - le validazioni di `create_task` e il corpo esatto della richiesta;
  - la patch di `edit_task`: rilettura, token del modello, watcher da aggiungere e da togliere,
    nessun campo indicato;
  - il `409`;
  - l'esito sconosciuto, parametrizzato su timeout, rete e `500` per le tre scritture, più il caso
    del rinnovo che fallisce prima della scrittura (`network`);
  - `delete_task`.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `results.py`: `task_write`.
  3. `tools_write.py`: `register_write_tools`, con validazioni, fase di lettura e fase di
     scrittura, uso di `task_edit_base` e `drop_delta_if_plain`, annotazioni.
  4. `build_server`: registrare le scritture solo con `enable_task_writes`. Rigenerare lo
     snapshot e rileggerlo.
  5. Controlli bloccanti. Commit: `feat(mcp): scritture dei task dietro --enable-task-writes
     (11-T12)`.

### [x] T13 – Perimetro, concorrenza e log senza contenuti

- Criteri: 11-C25, 11-C34, 11-C38
- Dipende da: T12
- Test: `test_mcp_server_errors.py`, che copre:
  - le rotte `admin/.*` e degli elenchi di utenti e gruppi: falliscono il test se chiamate, con
    tutti i 15 strumenti invocati;
  - due chiamate con `asyncio.gather` e intervalli non sovrapposti;
  - una sessione a `DEBUG` con chiamate riuscite, fallite e con rinnovo: nei log non compaiono i
    valori riconoscibili dei fixture.
- Passi:
  1. Scrivere i test. Se sono verdi subito, annotarlo: dimostrano proprietà già costruite in
     T06–T12.
  2. Correggere ciò che emerge (per esempio un logger di terze parti che registra gli argomenti).
  3. Controlli bloccanti. Commit: `test(mcp): perimetro, concorrenza e log senza contenuti
     (11-T13)`. Il tipo diventa `fix(mcp)` se cambia codice di produzione.

### [x] T14 – Comando `pynteracta mcp serve`

- Criteri: 11-C01, 11-C02
- Dipende da: T06
- Test: `tests/unit/test_cli_mcp.py`, che copre:
  - senza fastmcp (`sys.modules["fastmcp"] = None`): exit `2` e `pynteracta[mcp]` su stderr;
  - profilo inesistente e profilo senza `base_url`: exit `2`, motivo su stderr, stdout vuoto;
  - con `serve` sostituito: riceve profilo, flag, `config_file` e livello di log;
  - `--help` in inglese.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `cli/mcp.py` e `add_typer` in `cli/__init__.py`.
  3. Controlli bloccanti. Commit: `feat(cli): comando mcp serve (11-T14)`.

### [x] T15 – Standard output riservato al protocollo, su processo reale

- Criteri: 11-C03
- Dipende da: T08, T14
- Test: `tests/unit/test_mcp_server_stdio.py`, che lancia un sottoprocesso con `sys.executable -c
  "from pynteracta.cli import app; app()" --log-level DEBUG --audit-log mcp serve` e:
  - usa un profilo service account e un server HTTP finto su loopback (token e identità);
  - invia `initialize`, `notifications/initialized`, `tools/list` e `tools/call
    get_current_identity`;
  - controlla che ogni riga di stdout sia JSON con `"jsonrpc": "2.0"` e che stderr contenga
    righe di log;
  - ha un timeout ed esegue sempre la chiusura del processo.
- Passi:
  1. Scrivere il test. Usare la sequenza di apertura accettata dalla revisione del protocollo
     supportata, come deciso nei "Rischi" del piano, e annotare quale.
  2. Correggere ciò che scrive su stdout, se il test lo trova.
  3. Controlli bloccanti. Commit: `test(mcp): stdout riservato al protocollo su sottoprocesso
     (11-T15)`. Il tipo diventa `fix(mcp)` se cambia codice di produzione.

### [x] T16 – Documentazione pubblica

- Criteri: nessuno. Si verifica con `uv run mkdocs build --strict`, `uv run pre-commit run
  --all-files` e `test_docs_snippets.py`.
- Dipende da: T15
- Passi:
  1. `docs/guides/mcp-server.md` copre:
     - installazione (`pynteracta[mcp]`);
     - login Google prima di tutto;
     - configurazione in Claude Desktop e in Claude Code;
     - elenco degli strumenti e `--enable-task-writes`;
     - avvertenza sui contenuti di terzi e sul limite del server;
     - dati personali che passano al client e al fornitore del modello;
     - uso con service account, sconsigliato insieme alle scritture;
     - audit log come traccia;
     - token statico sconsigliato;
     - impostazioni `FASTMCP_*` forzate;
     - dipendenze dell'extra.
  2. `docs/api/mcp_server.md` (mkdocstrings di `serve`) e `docs/cli.md` (`mcp serve`, nuovi flag
     di `posts list`).
  3. `docs/logging.md` (log in modalità server su stderr), `docs/api/posts.md` (nuovi filtri,
     `Post.hashtags`), `mkdocs.yml` (navigazione).
  4. `docs/index.md` e `README.md`: lo scope cambia, senza numeri di versione.
  5. Controlli bloccanti e di verifica aggiuntivi. Commit: `docs: guida e riferimento del server
     MCP (11-T16)`.

### [x] T17 – Prova reale in Claude Desktop e Claude Code (manuale)

- Criteri: verifica manuale della spec (nessun criterio automatico)
- Chi: maintainer
- Cosa fare:
  1. `uv sync --extra mcp` sul branch e `pynteracta auth login --google` su un profilo
     personale.
  2. Configurare il server in Claude Desktop e in Claude Code seguendo la guida, prima senza flag
     e poi con `--enable-task-writes`. Controllare che gli strumenti elencati siano 12 e poi 15.
  3. Caso d'uso guida su un post di prova: "leggi questo post e crea i task che ne derivano".
     Controllare i task creati sul tenant.
  4. Aggiungere al client la regola `ask` della guida su `delete_task`, poi chiedere di eliminare
     un task di prova. Il client deve chiedere conferma. (Passo riscritto il 2026-11-21: senza
     la regola, in modalità `auto` Claude Code non la chiede.)
  5. Revocare la sessione (`pynteracta auth logout --revoke`) e chiamare uno strumento. Il client
     deve mostrare l'invito a `pynteracta auth login --google` e il server deve restare
     collegato.
- Esito: prova parziale del 2026-11-21, riferita dal maintainer; il task resta aperto.
  - Client: solo Claude Code. Claude Desktop non provato.
  - Passo 2, riuscito: 12 strumenti senza flag, 15 con `--enable-task-writes`.
  - Passo 3, riuscito: il caso d'uso guida ha creato i task, controllati sul tenant.
  - Passo 4, **non riuscito**: Claude Code ha eseguito `delete_task` senza chiedere conferma.
    Il server dichiara lo strumento distruttivo (`destructiveHint`, test di 11-C07). Causa: il
    client era in modalità dei permessi `auto` (`~/.claude/settings.json`), dove un
    classificatore approva le azioni al posto della persona, e la documentazione di Claude Code
    non dà a `destructiveHint` alcun ruolo nei permessi. Spec e guida corrette di conseguenza;
    il passo va ripetuto con la regola `ask`.
  - Passo 4 ripetuto il 2026-11-28, **riuscito**: con la regola `ask` su `create_task`,
    `edit_task` e `delete_task` nel `.claude/settings.json` del progetto (commit `e3b3a6c`),
    Claude Code ha chiesto conferma prima di eliminare il task di prova.
  - Passo 5, primo tentativo del 2026-11-28, **non riuscito per un bug della spec 10**: dopo
    `pynteracta auth logout --revoke` il server rispondeva ancora. Il logout ha revocato e tolto
    la sessione Google, ma non ha cancellato il token Interacta in cache: sul profilo `default`
    (`google_oauth2` con una `service_account_key` residua) `clear_cached_token` calcola la
    chiave dal `client_id` del service account, mentre il client Google salva il token sotto il
    nome del profilo. Il server ha quindi usato il token rimasto su disco. Correzione in una
    sessione separata, su un branch `bugfix_` da `main`; per la prova il file di cache è stato
    cancellato a mano.
  - Passo 5 ripetuto il 2026-11-28, **riuscito**: le chiamate del client (`edit_task`, poi
    `get_task`) hanno ricevuto ciascuna l'errore `authentication` "No saved Google session for
    this profile", con l'invito a `pynteracta auth login --google`; il server è rimasto
    collegato e ha risposto a ogni chiamata. La modifica non è partita: l'errore nasce dalla
    richiesta del token, prima dell'invio della scrittura.
  - Claude Desktop, 2026-11-28, **riuscito**: prova eseguita dal maintainer con il server
    configurato in `claude_desktop_config.json` (eseguibile del worktree), con esito positivo
    riferito senza dettagli per passo.
  - Task chiuso: tutti i passi riusciti in Claude Code, prova riuscita in Claude Desktop.

### [x] T18 – Chiusura: `CLAUDE.md`, PRD e ADR

- Criteri: nessuno. Si verifica con la rilettura del maintainer e con la verifica.
- Dipende da: T16, T17
- Passi:
  1. PRD, requisiti nuovi: RF-027a…e, RNF-013a, RF-006c e RF-006d.
  2. PRD, precisazioni: RF-027 (senza hashtag), RF-012, RF-026g (`mcp` include `keyring`),
     RNF-013 realizzato, §1 (server realizzato), §6 (email al client MCP), "Storia del
     documento".
  3. ADR 0002: nota datata in fondo sulla riduzione del perimetro di lettura (hashtag di
     community sotto `admin/`, `403` per l'utente ordinario), con il rimando a
     `specs/bozze/verifiche-adr-0002.md`.
  4. `CLAUDE.md`:
     - mappa dei moduli (`mcp_server/`, `_task_patch.py`, `cli/mcp.py`);
     - Stack (`fastmcp`, extra `mcp`, `pytest-asyncio`);
     - introduzione: il server è realizzato.
  5. Controlli bloccanti. Commit: `docs: chiusura della spec 11, PRD, ADR e CLAUDE.md (11-T18)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 11-C01 | T14 |
| 11-C02 | T14 |
| 11-C03 | T15 |
| 11-C04 | T06 |
| 11-C05 | T11 |
| 11-C06 | T12 |
| 11-C07 | T11, T12 |
| 11-C08 | T11 |
| 11-C09 | T08 |
| 11-C10 | T08 |
| 11-C11 | T06, T08 |
| 11-C12 | T08 |
| 11-C13 | T08 |
| 11-C14 | T08 |
| 11-C15 | T08 |
| 11-C16 | T09 |
| 11-C17 | T09 |
| 11-C18 | T09 |
| 11-C19 | T09 |
| 11-C20 | T10 |
| 11-C21 | T10 |
| 11-C22 | T10 |
| 11-C23 | T10 |
| 11-C24 | T10 |
| 11-C25 | T13 |
| 11-C26 | T10 |
| 11-C27 | T12 |
| 11-C28 | T12 |
| 11-C29 | T12 |
| 11-C30 | T12 |
| 11-C31 | T12 |
| 11-C32 | T11 |
| 11-C33 | T11 |
| 11-C34 | T13 |
| 11-C35 | T02 |
| 11-C36 | T03 |
| 11-C37 | T06 |
| 11-C38 | T13 |
