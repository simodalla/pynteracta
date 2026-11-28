# Piano 11 – Server MCP locale su stdio

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Un nuovo pacchetto `pynteracta.mcp_server` costruisce un server `fastmcp` (4.2.x) e registra gli
strumenti: le 12 letture sempre, le 3 scritture dei task solo con `enable_task_writes`. Gli
strumenti sono funzioni sincrone, che fastmcp esegue in un thread di lavoro; ognuna prende un
lock condiviso, ottiene l'`InteractaClient` del profilo (costruito alla prima chiamata, mai
all'avvio), chiama la libreria e riduce il risultato a un `dict` (structured content), con date
locali, persone ridotte e link `WebUrls`. Gli errori diventano `ToolError` con un testo a forma
fissa (categoria, messaggio, cosa fare, stato, `request_id`), prodotto da un'unica funzione di
traduzione; un middleware di fastmcp porta nello stesso formato gli errori di validazione degli
argomenti. Prima di importare fastmcp il server forza le sue impostazioni (niente banner, niente
controllo degli aggiornamenti, niente telemetria, niente logging proprio, niente `.env`) e
configura i log sullo standard error con `setup_default_logging()`, che già scrive lì. Il comando
`pynteracta mcp serve` è un sottile strato Typer sopra `pynteracta.mcp_server.serve()`. Nella
libreria entrano i filtri `to_manage_standard_tasks`/`to_manage_processes` e `Post.hashtags`; la
logica della patch dei task, oggi nella CLI, passa in un modulo interno condiviso da CLI e server.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/mcp_server/__init__.py` | nuovo | API pubblica: `serve(profile_name=None, *, enable_task_writes=False, log_level=None, config_file=None)` e `build_server(...)` (usata da test e `serve`); controllo dell'extra: senza fastmcp `ImportError` che nomina `pynteracta[mcp]`; nessun import di fastmcp a livello di modulo |
| `src/pynteracta/mcp_server/_fastmcp_env.py` | nuovo | `force_fastmcp_settings()`: imposta in `os.environ`, prima del primo import di fastmcp, `FASTMCP_SHOW_SERVER_BANNER=false`, `FASTMCP_CHECK_FOR_UPDATES=off`, `FASTMCP_TELEMETRY_MODE=off`, `FASTMCP_LOG_ENABLED=false`, `FASTMCP_ENV_FILE=os.devnull`; i valori sono forzati, non `setdefault` |
| `src/pynteracta/mcp_server/server.py` | nuovo | `build_server()`: risolve profilo e configurazione senza rete (errore → `ConfigurationError`), calcola gli avvisi del service account, crea `FastMCP("interacta", instructions=...)`, registra strumenti e middleware; `ServerContext` con profilo, nome, `config_file`, flag delle scritture, avvisi, lock e client pigro (`get_client()`) |
| `src/pynteracta/mcp_server/tools_read.py` | nuovo | `register_read_tools(mcp, ctx)`: i 12 strumenti con annotazione `readOnlyHint=True`, descrizioni in inglese, avvertenza sul contenuto di terzi dove serve |
| `src/pynteracta/mcp_server/tools_write.py` | nuovo | `register_write_tools(mcp, ctx)`: `create_task`, `edit_task`, `delete_task`; annotazioni (`destructiveHint=True` solo su `delete_task`, `readOnlyHint=False` su tutti); validazioni proprie (assegnatario utente xor gruppo, almeno un campo in `edit_task`, fuso obbligatorio); separazione tra la fase di lettura e quella di scrittura per la categoria degli errori |
| `src/pynteracta/mcp_server/results.py` | nuovo | Riduzioni pure: `person()`, `local_iso()` (epoch ms o `zonedDatetime` → ISO 8601 con l'offset locale), `post_summary()`, `post_detail()`, `community()`, `post_definition()`, `history_event()`, `comment()`, `attachment()` (solo metadati, scarta ogni `temporary*Link`), `catalog_entry()`, `task()`, `page()` (elementi + `next_cursor`) |
| `src/pynteracta/mcp_server/errors.py` | nuovo | Categorie e testi "cosa fare"; `tool_error(exc, *, phase)` → `ToolError` con testo a forma fissa; `ArgumentError` per le validazioni proprie; classificazione dell'esito sconosciuto (fase di scrittura + richiesta fallita uguale alla richiesta di scrittura); `ErrorTranslationMiddleware` per gli errori di validazione degli argomenti |
| `src/pynteracta/mcp_server/inputs.py` | nuovo | Parsing degli argomenti: `parse_zoned(value, name)` (ISO 8601 con offset obbligatorio → `datetime`), `check_page_size()` (1–50, predefinita 20), conversione dei filtri sui campi custom in `PostFieldFilter` |
| `src/pynteracta/cli/mcp.py` | nuovo | Gruppo Typer `mcp` con `serve [--profile] [--enable-task-writes]`; extra assente o `ConfigurationError` → messaggio su stderr ed exit `2`; passa a `serve()` profilo, `config_file`, livello di log e override globali |
| `src/pynteracta/cli/__init__.py` | modificato | `app.add_typer(_mcp_cli.app, name="mcp")` |
| `src/pynteracta/_task_patch.py` | nuovo | `task_edit_base(task)` e `drop_delta_if_plain(body)`, spostati da `cli/tasks.py` senza cambi di comportamento |
| `src/pynteracta/cli/tasks.py` | modificato | Importa i due helper da `_task_patch` (alias `_edit_base` mantenuto per il test esistente) |
| `src/pynteracta/api/posts.py` | modificato | Kwargs `to_manage_standard_tasks` e `to_manage_processes` in `list_in_community` e `iterate_in_community`; inviati come `toManageStandardTasks`/`toManageProcesses` solo se indicati (il corpo predefinito non cambia) |
| `src/pynteracta/cli/posts.py` | modificato | `posts list --to-manage-standard-tasks/--to-manage-processes` |
| `src/pynteracta/models/facade/posts.py` | modificato | Nuova façade `PostHashtag` (id, nome, da dict) e `Post.hashtags -> list[PostHashtag]` |
| `pyproject.toml` | modificato | Extra `mcp = ["fastmcp>=4.2.4,<4.3", "keyring>=25"]`; gruppo dev: `fastmcp>=4.2.4,<4.3`, `pytest-asyncio`; eventuale override mypy se fastmcp non è tipato |
| `uv.lock` | modificato | Rigenerato da `uv lock` |
| `tests/unit/mcp_helpers.py` | nuovo | Config temporanea con profilo service account (chiave finta `tests/fixtures/sa_key.json`) e profilo `google_oauth2`, rotte respx comuni (token, identità), fixture del `Client` in memoria |
| `tests/unit/test_mcp_server_startup.py` | nuovo | Avvio, flag, annotazioni, snapshot degli strumenti, avvisi, API Python, import senza extra |
| `tests/unit/test_mcp_server_read.py` | nuovo | Le 12 letture, paginazione, validazioni, perimetro |
| `tests/unit/test_mcp_server_write.py` | nuovo | Le 3 scritture, conflitto, esito sconosciuto |
| `tests/unit/test_mcp_server_errors.py` | nuovo | Mappatura degli errori, rinnovo della sessione, assenza di segreti, log senza contenuti, concorrenza |
| `tests/unit/test_mcp_server_stdio.py` | nuovo | Sottoprocesso reale su stdio con Interacta finta su loopback |
| `tests/unit/test_cli_mcp.py` | nuovo | `mcp serve`: exit `2` senza extra e con profilo non valido, passaggio dei parametri a `serve()` |
| `tests/unit/test_api_posts.py`, `test_cli_posts.py`, `test_facade_posts.py` | modificati | Nuovi filtri, `Post.hashtags`, caratterizzazione |
| `tests/unit/__snapshots__/test_mcp_server_startup.ambr` | nuovo | Snapshot dell'elenco degli strumenti con e senza flag |
| `docs/guides/mcp-server.md` | nuovo | Guida (installazione, Claude Desktop e Claude Code, flag, avvertenze, dati personali, service account, audit log, token statico sconsigliato, impostazioni di fastmcp forzate) |
| `docs/api/mcp_server.md` | nuovo | Riferimento di `serve()` (mkdocstrings) |
| `docs/cli.md`, `docs/logging.md`, `docs/api/posts.md`, `docs/index.md`, `README.md`, `mkdocs.yml` | modificati | Nuovo comando, log in modalità server, nuovi filtri, scope e navigazione, senza numeri di versione |
| `CLAUDE.md`, `specs/prd.md`, `specs/adr/0002-…md` | modificati | Al task di chiusura: mappa dei moduli, Stack, introduzione; requisiti nuovi e precisazioni della spec; nota datata all'ADR |

## Modello dati e migrazioni

Nessuna modifica: niente file, niente cache, niente campi di profilo nuovi. La façade `Post`
guadagna una proprietà in sola lettura.

## Flussi

Avvio (`pynteracta mcp serve` o `serve()`):

```
CLI callback → setup_default_logging(level)            # handler su stderr (già oggi)
mcp serve → serve(profile_name, enable_task_writes, log_level, config_file, overrides)
  serve:
    setup_default_logging(level)                        # anche da Python; idempotente
    livello WARNING per i logger "fastmcp", "mcp", "httpx2"  # nessun argomento di strumento nei log
    force_fastmcp_settings()                            # prima di import fastmcp
    import fastmcp  → ImportError → errore che nomina pynteracta[mcp]
    build_server():
      resolve_profile_name / resolve_profile (senza rete) → ConfigurationError → exit 2
      avvisi: service_account → [SA]; + enable_task_writes → [SA, SA_WRITES]; log warning su stderr
      FastMCP(...); register_read_tools; se enable_task_writes: register_write_tools
      add_middleware(ErrorTranslationMiddleware)
    mcp.run(transport="stdio", show_banner=False)
```

Chiamata di uno strumento di lettura:

```
fastmcp valida gli argomenti (errore → middleware → ToolError "validation")
tool (thread di lavoro):
  with ctx.lock:                                        # una chiamata alla volta (11-C34)
    try:
      args propri: check_page_size, parse_zoned, ...    # ArgumentError → "validation"
      client = ctx.get_client()                         # InteractaClient(profile_name=..., config_file=...)
      dato = client.<risorsa>.<metodo>(...)             # una richiesta di elenco al più
      return results.<riduzione>(dato, client.web_urls)
    except InteractaError as exc: raise tool_error(exc, phase="read")
```

`get_client()` costruisce il client alla prima chiamata e lo tiene; se la costruzione fallisce
(portachiavi, extra `google`, chiave del service account illeggibile) l'errore torna al modello e
la chiamata successiva riprova la costruzione. Il rinnovo della sessione Google avviene dentro il
client (spec 10) e i suoi errori (`AuthenticationError`, `TransportError`, `ConfigurationError`)
passano dalla stessa traduzione.

`edit_task`:

```
with ctx.lock:
  validazioni proprie (almeno un campo, fuso, assegnatario non doppio)
  task = client.tasks.get(task_id)                      # fase "read": 404/timeout → not_found/network
  body = task_edit_base(task) | build_write_body(title=..., description_plain_text=...,
           expiration=zoned_datetime_input(dt), priority=..., assignee_user_id=...,
           assignee_group_id=..., add_watcher_user_ids=..., remove_watcher_user_ids=...)
  body = drop_delta_if_plain(body); req = EditTaskRequestDTO.model_validate(body)
  result = client.tasks.edit_raw(task_id, occ_token_del_modello, req)   # fase "write"
  return results.task_write(result, web_urls)
```

Categoria degli errori in fase di scrittura (`tool_error(exc, phase="write", write_request=...)`):

```
ConcurrencyError                                   → conflict
TransportError | ServerError sulla richiesta di scrittura (metodo e percorso coincidono)
                                                   → unknown_outcome
TransportError su altre richieste (token, rinnovo Google) → network   # nulla è stato inviato
altri InteractaError                               → come in lettura
```

## Interfaccia

Strumenti, nomi e annotazioni come nella spec. Dettagli di realizzazione:

- Argomenti: `snake_case`, con descrizione per parametro (`Annotated[..., Field(description=...)]`).
  I limiti di pagina e il formato delle date stanno nella descrizione, non come vincoli dello
  schema, così la violazione arriva al nostro controllo e torna con la categoria `validation`.
- `search_posts`: `community_id`, `text`, `title`, `created_by_user_ids`, `created_from`,
  `created_to`, `modified_from`, `modified_to`, `workflow_status_ids`, `hashtag_ids`,
  `followed_by_me`, `mentioned`, `to_manage`, `to_manage_standard_tasks`, `to_manage_processes`,
  `field_filters` (lista di `{field_id, type_id, parameters}`, validata con `validate_with` sulla
  definizione letta prima della ricerca), `order_by` (uno di `POST_ORDER_FIELDS`), `order_desc`,
  `page_size`, `cursor`.
- `create_task`: `post_id`, `title`, `expiration`, `assignee_user_id` | `assignee_group_id`,
  `description`, `priority`, `watcher_user_ids`. `edit_task`: `task_id`, `occ_token`, gli stessi
  campi facoltativi, `add_watcher_user_ids`, `remove_watcher_user_ids`. `delete_task`: `task_id`.
- Risultati: `dict` serializzabili (fastmcp li espone come structured content e testo JSON); chiavi
  `snake_case`; elenchi in `{"items": [...], "next_cursor": str | None}`; persone come
  `{"id", "name", "email"}`; link in `web_url`.
- Testo dell'errore (in inglese, come la CLI):
  `"[<category>] <message> — What to do: <hint>. (HTTP <status>, request id <id>)"`, con le parti
  tra parentesi solo se presenti.
- Avvisi (in inglese): `"This server acts with a service account (technical identity): reads and
  writes use its permissions, not a person's."` e `"Task writes are enabled with a service
  account."`.
- `instructions` del server: una frase che ricorda che i contenuti letti sono di terzi e che le
  scritture vanno confermate dalla persona.

## Configurazione

Nessuna nuova variabile `PYNTERACTA_*`. Il server forza nel proprio processo le variabili
`FASTMCP_*` elencate sopra, prima di importare fastmcp, e lo documenta nella guida: una
variabile `FASTMCP_*` nell'ambiente del client MCP, o un `.env` nella cartella di lavoro, non ha
effetto su banner, aggiornamenti, telemetria, logging e file `.env`. Le opzioni globali della CLI
(`--profile`, `--config-file`, `--base-url`, `--timeout`, `--log-level`, `--audit-log*`)
valgono come per gli altri comandi.

## Sicurezza e dati personali

- **Stdout riservato (RNF-013)**: banner disattivato e forzato; logging di fastmcp disattivato;
  handler di pynteracta su stderr; logger di terze parti senza handler propri finiscono nel
  `lastResort` di Python, che scrive su stderr. Lo dimostra il test su sottoprocesso (11-C03).
- **Nessuna rete all'avvio**: niente controllo degli aggiornamenti né telemetria; il client è
  costruito alla prima chiamata (11-C04).
- **Token e segreti mai nei log né nei risultati**: la traduzione degli errori usa solo categoria,
  `str` filtrato del messaggio della libreria (già redatto da RNF-001), stato e `request_id`; mai
  `response_body`, `request_url`, traceback. `mask_error_details=True` sul server: un'eccezione
  inattesa torna come errore generico, senza dettagli (11-C33).
- **Dati personali fuori dai log applicativi**: le riduzioni non loggano; i logger `fastmcp`,
  `mcp`, `httpx2` sono portati almeno a `WARNING` per non registrare argomenti e risultati degli
  strumenti; il test 11-C38 gira a `DEBUG` e cerca nei log i valori dei fixture (titoli, testi,
  nomi, email).
- **Nessun nuovo tentativo (RNF-009)**: ogni strumento fa le sue richieste una volta; la
  libreria non riprova; il server non rilegge dopo un `409`.
- **Perimetro (ADR 0002)**: gli strumenti chiamano solo i metodi elencati nella spec; nessun
  import di `admin_manage`, `users.list`, `groups`, `hashtags`; 11-C25 lo controlla sulle rotte.
- **Portachiavi**: invariato dalla spec 10; il server non legge né scrive segreti di suo.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `cli/tasks.py` `_edit_base`, `_drop_delta_if_plain` | Base della patch e scarto del delta | Già coperti da `test_cli_tasks.py` (`test_edit_base_from_fixture`, `test_edit_reads_task_then_puts_patched_body`, `test_edit_description_flag_drops_delta`, `test_edit_base_skips_missing_fields`, …): devono restare verdi dopo lo spostamento, senza modifiche alle asserzioni |
| `api/posts.py` `list_in_community`, corpo predefinito | Senza i nuovi kwargs il corpo non contiene `toManageStandardTasks` né `toManageProcesses` e conserva le chiavi di `_DEFAULT_COMMUNITY_POST_FILTERS` | Nuovo test in `test_api_posts.py`, scritto e verde prima della modifica |
| `cli/posts.py` `posts list` | Il corpo inviato senza i nuovi flag è invariato | Nuovo test in `test_cli_posts.py`, scritto e verde prima della modifica |
| `logging.setup_default_logging` | Gli handler di `pynteracta` e dell'audit su console scrivono su `sys.stderr`, mai su stdout | Nuovo test in `test_logging.py` (cattura `capsys`), verde prima di usarla nel server |

## Strategia di test

Tutti i test sono unitari, senza rete esterna: Interacta simulata con `respx` (in processo) o con
un server HTTP finto su `127.0.0.1` (solo per il sottoprocesso); server esercitato con il
`Client` in memoria di fastmcp (`raise_on_error=False`), test asincroni con `pytest-asyncio` in
modalità `strict` e marcatore esplicito.

| Criterio | Test previsto | Tipo |
|---|---|---|
| 11-C01 | `sys.modules["fastmcp"] = None`: `mcp serve` esce `2`, stderr contiene `pynteracta[mcp]` | unitario |
| 11-C02 | Profilo inesistente e profilo senza `base_url`: exit `2`, motivo su stderr, stdout vuoto | unitario |
| 11-C03 | Sottoprocesso `sys.executable -c "from pynteracta.cli import app; app()" --log-level DEBUG --audit-log mcp serve` (il pacchetto non ha `__main__`) con profilo service account verso un server HTTP finto su loopback: invio di `initialize`, `notifications/initialized`, `tools/list`, `tools/call get_current_identity`; ogni riga di stdout è JSON con `"jsonrpc": "2.0"`; stderr contiene righe di log | unitario (sottoprocesso) |
| 11-C04 | `build_server()` + `Client` + `list_tools()`: router respx senza chiamate, `webbrowser.open` sostituito da una funzione che fallisce il test | unitario |
| 11-C05 | `list_tools()` senza flag: 12 nomi; snapshot `syrupy` di nome, descrizione, `inputSchema`, annotazioni | unitario |
| 11-C06 | Con flag: 15 strumenti, snapshot; senza flag `call_tool("create_task", ...)` → errore di strumento sconosciuto, nessuna rotta chiamata | unitario |
| 11-C07 | Annotazioni lette dall'elenco: `readOnlyHint` sulle 12 letture, `destructiveHint` solo su `delete_task` | unitario |
| 11-C08 | Le sei descrizioni contengono la frase costante dell'avvertenza | unitario |
| 11-C09 | Profilo `google_oauth2` con `memory_keychain` vuoto: errore `authentication` con `pynteracta auth login --google`; seconda chiamata risponde | unitario |
| 11-C10 | Rotta del token Google con `invalid_grant`, `invalid_client`, timeout; portachiavi `fail`: categorie e testi attesi; il server risponde dopo ciascuno | unitario |
| 11-C11 | Profilo service account, con e senza flag: `caplog`/stderr contiene gli avvisi; `get_current_identity` ha `identity_type == "service_account"` e gli avvisi | unitario |
| 11-C12 | Profilo `google_oauth2` con sessione in `memory_keychain` e rotte di rinnovo, scambio e identità: campi attesi, `warnings == []` | unitario |
| 11-C13 | `list_communities` chiama `…/communities/view-post`; la rotta di `settings/communities` non è chiamata; id, nome, `web_url` | unitario |
| 11-C14 | `get_community`: campi e `web_url` | unitario |
| 11-C15 | `get_post_definition` su fixture con campo a catalogo e workflow | unitario |
| 11-C16 | `search_posts` con tutti i filtri: una sola richiesta, corpo atteso (compresi `toManageStandardTasks`, `pageSize: 20`), `next_cursor` | unitario |
| 11-C17 | `page_size=51` e `0`, `created_from` senza offset, `field_filters` incompatibile con la definizione: `validation`, rotta di ricerca non chiamata | unitario |
| 11-C18 | `list_global_stream`: una richiesta, elementi ridotti, `next_cursor` | unitario |
| 11-C19 | `get_post` su fixture con hashtag: campi, hashtag, `tasks_count`, date con offset di `Europe/Rome` (fixture che imposta `TZ` e `time.tzset()`), autore con email | unitario |
| 11-C20 | `list_post_history` su fixture con evento di task: id e titolo dei task | unitario |
| 11-C21 | `list_post_comments`: campi e `next_cursor` | unitario |
| 11-C22 | `list_post_attachments` su fixture con link temporanei: nessuna chiave `*link*` nel risultato, `task_id` presente | unitario |
| 11-C23 | `list_catalog_entries` con filtro etichetta: corpo e `next_cursor` | unitario |
| 11-C24 | `get_task`: campi, `occ_token`, `web_url` del post | unitario |
| 11-C25 | Rotte respx `admin/.*`, `users` (elenco) e `groups` registrate con side effect che fa fallire il test; ogni strumento chiamato con argomenti validi, con flag | unitario |
| 11-C26 | Pagina con `nextPageToken` valorizzato: una sola chiamata alla rotta di elenco per ciascuno strumento paginato | unitario (parametrizzato) |
| 11-C27 | `create_task` senza titolo, senza assegnatario, con entrambi gli assegnatari, con scadenza senza offset: `validation`, nessuna rotta; caso valido: corpo esatto (scadenza `{datetime, timezone}`), una richiesta, risultato | unitario |
| 11-C28 | `edit_task` con solo `title`: GET del task e una PUT con `occToken` del modello, base riletta e titolo nuovo; watcher add/remove; nessun campo → `validation` senza rotte | unitario |
| 11-C29 | PUT `409`: errore `conflict` con `get_task` nel testo; la PUT chiamata una volta, la GET una volta | unitario |
| 11-C30 | Per ciascuna scrittura: `httpx.TimeoutException`, `ConnectError` e `500` sulla richiesta di scrittura → `unknown_outcome`, una sola chiamata; più un caso in cui fallisce il rinnovo del token prima della scrittura → `network` | unitario (parametrizzato) |
| 11-C31 | `delete_task`: una DELETE, id nel risultato | unitario |
| 11-C32 | `403`, `404`, `400`, `500`, timeout in lettura: categorie, stato, `request_id` dall'header della risposta, una chiamata | unitario (parametrizzato) |
| 11-C33 | Errore `400` con body che contiene un JWT e `"token": "segreto"`: il testo non contiene JWT, `segreto`, il body, l'URL completo, `Traceback`; eccezione inattesa in una riduzione → errore generico mascherato | unitario |
| 11-C34 | Due `call_tool` con `asyncio.gather`; side effect respx che registra ingresso e uscita con una pausa: intervalli non sovrapposti, risultati corretti | unitario |
| 11-C35 | `list_in_community(..., to_manage_standard_tasks=True, to_manage_processes=True)` e `posts list --to-manage-standard-tasks --to-manage-processes`: corpo atteso | unitario |
| 11-C36 | `Post.hashtags` con e senza hashtag nel payload | unitario |
| 11-C37 | `serve()` con `mcp.run` sostituito: handler di `pynteracta` su stderr prima del primo log; `serve()` senza fastmcp → `ImportError` con `pynteracta[mcp]`; sottoprocesso `python -c "import pynteracta"` con `fastmcp` bloccato: esito `0`, `structlog.is_configured()` falso | unitario |
| 11-C38 | Sessione a `DEBUG` con chiamate riuscite, fallite e con rinnovo; `caplog` e stderr catturati non contengono titoli, testi, nomi ed email dei fixture | unitario |

Verifica manuale: i due punti della spec (Claude Desktop e Claude Code sul tenant, sessione
revocata), registrati in `verifica.md`.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Impostazioni `FASTMCP_*` forzate dal server prima dell'import (banner, aggiornamenti, telemetria, logging, `.env`) | Solo se non impostate; solo `show_banner=False` | Scelta del maintainer: comportamento deterministico; il controllo degli aggiornamenti contatta la rete all'avvio e il banner rischia lo stdout |
| Extra `mcp = ["fastmcp>=4.2.4,<4.3", "keyring>=25"]`, stesso intervallo nel gruppo dev | `fastmcp-slim[server]`; versione esatta | Scelta del maintainer: le minor di fastmcp possono rompere, la patch no |
| `pytest-asyncio` in modalità `strict`, marcatore esplicito sui soli test del server | `anyio`; modalità `auto` | Scelta del maintainer (plugin documentato da fastmcp); `strict` non tocca i test esistenti |
| Pacchetto `pynteracta.mcp_server`, funzione `serve()` | `pynteracta.mcp` | Scelta del maintainer: evita l'omonimia con il pacchetto `mcp` |
| Strumenti sincroni in thread di lavoro (default di fastmcp) con un `threading.Lock` | Strumenti `async` con `anyio.to_thread`; `run_in_thread=False` | Il client è sincrono (RNF-004); il lock garantisce una chiamata alla volta senza bloccare il ciclo degli eventi |
| Client costruito alla prima chiamata e tenuto | Costruito all'avvio | Avvio senza rete né accesso al portachiavi; un errore di costruzione torna al modello e il server resta su |
| Errori come `ToolError` con testo a forma fissa; middleware per gli errori di validazione di fastmcp; `mask_error_details=True` | `ToolResult(is_error=True, structured_content=...)`; lasciare il formato di fastmcp per gli argomenti | Un solo formato per il modello; nessun dettaglio di eccezioni inattese |
| Limiti di pagina e formato delle date nella descrizione, non nello schema | `Field(ge=1, le=50)` | Con i vincoli nello schema la violazione la intercetta fastmcp con un suo testo; così torna `validation` nel nostro formato |
| Esito sconosciuto solo se fallisce la richiesta di scrittura (metodo e percorso) | Ogni `TransportError` in uno strumento di scrittura | Un errore nel rinnovo del token avviene prima dell'invio: è `network`, nulla è stato scritto |
| Logger `fastmcp`, `mcp`, `httpx2` almeno a `WARNING` | Seguono `--log-level` | Possono registrare argomenti e risultati degli strumenti, cioè contenuti e dati personali |
| Patch dei task in `pynteracta/_task_patch.py`, condiviso da CLI e server | Server che importa da `cli/tasks.py`; duplicazione | Una sola logica (RF-025b); modulo interno, nessuna superficie pubblica nuova |
| `PostHashtag` nuova in `facade/posts.py` | Riuso di `Hashtag` di `facade/hashtags.py` | `Hashtag` avvolge `AdminHashtagDTO`; l'hashtag del post è un `HashtagDTOModel` (dict) con id e nome |
| Nuovi filtri inviati solo se indicati | Aggiunti a `_DEFAULT_COMMUNITY_POST_FILTERS` | Il corpo predefinito resta identico (caratterizzazione); stesso trattamento di `onlyPinned` e `containsText` |
| Test di stdout su sottoprocesso con client JSON-RPC minimo scritto nel test e server HTTP finto su loopback | `Client` stdio di fastmcp | Serve leggere lo stdout grezzo riga per riga; respx non attraversa i processi |

## Rischi

- Il middleware di fastmcp potrebbe non intercettare gli errori di validazione degli argomenti →
  primo task di implementazione: un test esplorativo sul `Client` in memoria; in alternativa gli
  argomenti obbligatori diventano facoltativi nello schema e li controlla la nostra validazione,
  con la descrizione che li dichiara obbligatori.
- `FASTMCP_LOG_ENABLED=false` o `FASTMCP_ENV_FILE` potrebbero non avere l'effetto documentato, o
  il banner potrebbe uscire su stdout → 11-C03 e 11-C04 lo rilevano; correzione con
  `fastmcp.settings` dopo l'import o con `run(show_banner=False)` già previsto.
- Le annotazioni potrebbero non tornare dal `list_tools()` del client → si leggono dal risultato
  grezzo del protocollo o dal server (`mcp.list_tools()` lato server) nel test 11-C07.
- La revisione 2026-07-28 del protocollo potrebbe non accettare `initialize` nel test su
  sottoprocesso → il test dichiara una revisione precedente supportata (l'SDK v2 serve anche
  quelle) o usa la sequenza della revisione nuova, scelta nel task.
- `fastmcp` porta molte dipendenze (`httpx2`, `starlette`, `uvicorn`, `authlib`, …) → solo
  nell'extra; la guida lo dice; `uv lock` e la CI su 3.12 e 3.13 verificano la risoluzione.
- Minor di fastmcp con cambi incompatibili → intervallo `<4.3`; l'aggiornamento è una decisione
  esplicita con i test del server come rete.
- Fuso locale nei test → fixture che imposta `TZ=Europe/Rome` e `time.tzset()` (CI su Linux).
- Copertura dei file nuovi ≥ 85 % → i rami di errore sono parametrizzati; `serve()` è coperto
  sostituendo `run`.
