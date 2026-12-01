# Piano 14 – Server MCP di rete in sola lettura, con il ponte locale

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Il server di rete è lo stesso `FastMCP` della spec 11, costruito con un'altra **sorgente del
client**. Su stdio la sorgente è il profilo locale, con un client e un lock, come oggi. In rete
è il registro delle **sessioni per persona**: la chiave è il `sub` di Google preso dal token
della richiesta (`get_access_token()` di fastmcp). Ogni sessione ha un client Interacta senza
profilo con `google_token_provider` e un lock proprio. Gli strumenti di lettura non cambiano:
continuano a chiedere il client a `ctx.session()`. Cambiano solo la descrizione e i campi di
`get_current_identity`, che il contesto prende dalla sorgente.

Il login passa da una sottoclasse di `GoogleProvider` di fastmcp, configurata così:
- client "Web";
- scope `openid` ed `email`;
- redirect solo su loopback;
- consenso `"remember"`;
- archivio `FernetEncryptionWrapper(FileTreeStore(<cartella dello stato>))`;
- chiave di firma e chiave di cifratura derivate con HKDF dalla **chiave del server**.

L'app ASGI di fastmcp (`http_app()`) è avvolta da un middleware di accesso nostro, che scrive
una riga senza query. La serve un `uvicorn.Server` costruito da noi, con log di accesso spento,
`log_config=None` e TLS facoltativo. Le impostazioni si risolvono in un modulo senza fastmcp, con
precedenza opzione > `PYNTERACTA_MCP_*` > `[mcp_server]` > predefinito. Lo stesso modulo fa
tutti i controlli d'avvio prima di aprire la porta.

Il ponte è un `create_proxy` di fastmcp verso l'URL del server e ha due parti:
- un `OAuth` del client di fastmcp, con i token in un archivio chiave-valore nostro sopra
  `pynteracta.keychain`: una voce per URL, nessun ripiego su file;
- una sottoclasse di `Client` che, mentre si collega al server, tiene un lock su file per URL
  (`filelock`). Così due ponti avviati insieme fanno un solo login.

I test girano senza rete:
- il server HTTP è esercitato in processo con `fastmcp.utilities.tests.asgi_server`;
- Google è un `httpx2.MockTransport` passato al provider;
- Interacta è simulata con `respx` come nella spec 11;
- solo TLS e il ponte come sottoprocesso usano un uvicorn vero su `127.0.0.1`.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/mcp_server/sources.py` | nuovo | Protocollo `ClientSource` con `acquire()` (context manager che dà il client e tiene il lock giusto) e `identity_fields()`. `ProfileSource`: il comportamento attuale di `ServerContext` (un client al primo uso, un lock, controllo del portachiavi, avvisi), spostato qui. `PersonSessions`: registro per `sub` con `PersonSession` (client, lock, ultimo uso, token Google corrente), chiusura per inattività e oltre il tetto (la meno recente non in uso), `close()` dei client chiusi. Nessun import di fastmcp |
| `src/pynteracta/mcp_server/server.py` | modificato | `ServerContext` riceve una `ClientSource` e un `mode` (`"stdio"`/`"http"`). `session()` delega ad `acquire()` e passa il modo a `tool_error`. `create_server()` resta la via per stdio; nuove `INSTRUCTIONS_HTTP`. `quiet_third_party_loggers()` aggiunge `uvicorn`, `uvicorn.error` e `uvicorn.access` e un filtro di redazione sui record di terze parti |
| `src/pynteracta/mcp_server/tools_read.py` | modificato | Nuova descrizione `_IDENTITY`, uguale nei due modi. `get_current_identity` compone il risultato con `ctx.identity_fields()`. Gli altri 11 strumenti non cambiano |
| `src/pynteracta/mcp_server/results.py` | modificato | `identity()` accetta `profile_name` facoltativo e `origin` (`"local_profile"`/`"server_login"`). Su stdio il dizionario restituito resta quello della spec 11 |
| `src/pynteracta/mcp_server/errors.py` | modificato | Categoria `RATE_LIMITED` con il suo suggerimento. `tool_error(..., mode)`: in rete l'autenticazione suggerisce di rifare il login dal client MCP e non nomina `pynteracta auth login` |
| `src/pynteracta/mcp_server/http_settings.py` | nuovo | `HttpSettings` (dataclass congelata) e `resolve_http_settings(options, environ, table)`: precedenza, valori predefiniti, chiavi ammesse in `[mcp_server]`, normalizzazione dell'URL pubblico (`build_api_base` non serve: solo schema, host, porta, percorso senza barra finale). `load_secret_file()`: esistenza, non vuoto, `0o600` su POSIX, avviso su Windows. `prepare_state_dir()`: `0o700`, creazione. Controlli su TLS e lunghezza della chiave. Ogni errore è una `ConfigurationError` che nomina file o impostazione, mai il contenuto. Nessun import di fastmcp |
| `src/pynteracta/mcp_server/keys.py` | nuovo | `ServerKeys.derive(server_key)`: HKDF-SHA256 con etichette `pynteracta-mcp-storage`, `pynteracta-mcp-jwt` e `pynteracta-mcp-person-id`; chiave Fernet, chiave di firma, `opaque_id(sub)` (HMAC-SHA256, primi 12 caratteri esadecimali). Usa solo `cryptography`, già dipendenza di base |
| `src/pynteracta/mcp_server/http_server.py` | nuovo | `PynteractaGoogleProvider(GoogleProvider)`, con un trasporto `httpx2` facoltativo e interno per la verifica dei token (`http_client`) e per lo scambio e il rinnovo (`_create_upstream_oauth_client`). `build_http_server(settings, profile_name, profile)`: provider, archivio cifrato, `PersonSessions`, contesto `mode="http"`, strumenti di lettura, middleware (errori, limite di frequenza), rotta `GET /health`. `build_asgi_app()`: `http_app()` con `allowed_hosts` dall'URL pubblico, avvolta dal middleware di accesso. `run_http()`: `uvicorn.Server(Config(..., access_log=False, log_config=None, ssl_certfile, ssl_keyfile))`. Nel tool, `current_person()` legge `get_access_token()` e restituisce `sub` e token Google |
| `src/pynteracta/mcp_server/access_log.py` | nuovo | Middleware ASGI puro: dopo la risposta scrive `mcp.http.request` su structlog con metodo, `scope["path"]` (mai la query), stato, durata in ms e `person` (identificativo opaco da `scope["user"]`, se autenticato). Lascia passare `lifespan` |
| `src/pynteracta/mcp_server/rate_limit.py` | nuovo | `PersonRateLimitMiddleware(Middleware)`: finestra scorrevole di 60 s per `sub` su `on_call_tool`. Oltre il limite solleva `ToolError` `[rate_limited]` prima di chiamare lo strumento. Orologio iniettabile per i test |
| `src/pynteracta/mcp_server/bridge.py` | nuovo | `run_bridge(url, login_timeout)` e `logout_bridge(url)`. `KeychainTokenStore`: un `AsyncKeyValue` di `py-key-value-aio` sopra `pynteracta.keychain`, con tutte le collezioni dell'OAuth del client in **una** voce JSON `mcp-bridge:<URL normalizzato>`. `LockedClient(Client)`: `filelock.FileLock` in `user_cache_dir("pynteracta")/mcp-bridge/<sha256(URL)[:16]>.lock` attorno a `__aenter__`, con timeout `login_timeout`. `BridgeErrorMiddleware` sul proxy: server irraggiungibile, login annullato o scaduto diventano errori leggibili. Il portachiavi è aperto prima di parlare il protocollo |
| `src/pynteracta/mcp_server/__init__.py` | modificato | `serve(..., transport="stdio", http=None)`: con `"http"` risolve le impostazioni, fa i controlli, configura il logging senza audit dei body e chiama `run_http`. `build_http_server()` per i test. `bridge()` e `bridge_logout()` pubbliche. Lo stesso messaggio di extra mancante |
| `src/pynteracta/mcp_server/_fastmcp_env.py` | invariato | Le impostazioni forzate valgono anche in rete e per il ponte |
| `src/pynteracta/cli/mcp.py` | modificato | `mcp serve`: `--transport`, le opzioni di rete senza `envvar` (le variabili le legge la libreria) e il rifiuto delle opzioni di rete con stdio. Nuovo `mcp bridge --url [--login-timeout] [--logout]`. Codice `2` per `ImportError` e `ConfigurationError`, come oggi |
| `src/pynteracta/config.py` | modificato | `Config.mcp_server: dict[str, Any] = {}`, conservato grezzo. Lo convalida solo `http_settings` |
| `pyproject.toml` | modificato | `filelock>=3.12` nell'extra `mcp`; nessun extra nuovo (ADR 0004) |
| `tests/unit/mcp_http_helpers.py` | nuovo | `FakeGoogle` (`httpx2.MockTransport`: `/token` per codice e rinnovo, `tokeninfo` e `userinfo` per persona A/B, revoca, contatori). Scrittura dei file segreti `0o600` con valori finti noti. `http_settings()` di prova. `login(asgi, person)`: registrazione dinamica, consenso, redirect a Google finto, callback, scambio del codice, tutto sul trasporto ASGI. `call_as(person, tool)` |
| `tests/unit/test_mcp_http_startup.py` | nuovo | Rifiuti d'avvio, precedenza, segreti, cartella dello stato, nessuna rete all'avvio |
| `tests/unit/test_mcp_http_auth.py` | nuovo | `401`, metadati, registrazione, consenso, archivio cifrato, riavvio, cambio di chiave e di client secret |
| `tests/unit/test_mcp_http_sessions.py` | nuovo | Due persone, concorrenza, rinnovo del token Google, sessioni chiuse, limite di frequenza |
| `tests/unit/test_mcp_http_tools.py` | nuovo | Elenco degli strumenti e parità dei 12 strumenti rete/stdio, `get_current_identity` in rete, errori |
| `tests/unit/test_mcp_http_logs.py` | nuovo | Log di accesso senza query, nessun segreto né dato personale nei log, identificativo opaco, `/health` |
| `tests/unit/test_mcp_http_tls.py` | nuovo | uvicorn vero su `127.0.0.1` con certificato di prova generato da `cryptography` |
| `tests/unit/test_mcp_bridge.py` | nuovo | Login, riuso dei token, lock tra processi, errori, logout, funzioni pubbliche |
| `tests/unit/test_mcp_bridge_stdio.py` | nuovo | Ponte come sottoprocesso, come `test_mcp_server_stdio.py`, con un lanciatore di test che sostituisce il portachiavi con uno in memoria già popolato |
| `tests/unit/bridge_launcher.py` | nuovo | Lanciatore del sottoprocesso: portachiavi in memoria con i token passati dal test, browser sostituito da una sonda che fallisce, poi `bridge()` |
| `tests/unit/test_mcp_fastmcp_contract.py` | modificato | Nuove garanzie di fastmcp, sotto "Test di caratterizzazione" |
| `tests/unit/test_mcp_server_startup.py`, `__snapshots__/test_mcp_server_startup.ambr` | modificati | Snapshot aggiornato solo per la descrizione di `get_current_identity`; snapshot dell'elenco in rete |
| `tests/unit/test_cli_mcp.py` | modificato | Opzioni nuove, `mcp bridge`, extra mancante |
| `docs/guides/mcp-server.md` | modificato | Resta la guida all'uso locale; rimanda alle due nuove |
| `docs/guides/mcp-network-server.md` | nuovo | Guida per chi gestisce il server di rete |
| `docs/guides/mcp-bridge.md` | nuovo | Guida per i colleghi: Claude Code diretto e Claude Desktop con il ponte |
| `docs/cli.md`, `docs/authentication.md`, `docs/api/mcp_server.md`, `docs/configuration.md`, `docs/index.md`, `README.md`, `mkdocs.yml` | modificati | Comandi, login tramite il server, API, tabella `[mcp_server]`, scope, navigazione |
| `CLAUDE.md` | modificato | Mappa dei moduli (`mcp_server/` per rete e ponte), "Stack" (`filelock`; trasporto di rete e ponte nell'extra `mcp`), introduzione |
| `specs/prd.md`, `ROADMAP.md`, `PROGRESS.md` | modificati alla chiusura | Requisiti nuovi e precisazioni della spec, riga M38, sezione M38 |

## Modello dati e migrazioni

Nessuna base dati. Strutture nuove:

- `HttpSettings`, con i campi: `profile`, `host`, `port`, `public_url`, `web_client_id`,
  `client_secret_file`, `server_key_file`, `state_dir`, `tls_cert_file`, `tls_key_file`,
  `session_idle_timeout`, `max_sessions`, `rate_limit`. I file segreti sono letti in
  `SecretBytes`, un piccolo tipo con `__repr__` redatto, solo al momento dell'avvio.
- `PersonSession`: `client: InteractaClient | None`, `google_token: str`, `lock`, `last_used`,
  `in_use`. Indicizzata dal `sub`; l'identificativo opaco è calcolato, mai memorizzato con il
  `sub` nei log.
- Archivio dello stato del server (`<state-dir>/`): formato di `FileTreeStore` di
  `py-key-value-aio`, con valori cifrati Fernet. Lo usa solo il proxy OAuth di fastmcp.
  Un'altra chiave o un archivio corrotto valgono come assenza (`raise_on_decryption_error=False`).
- Voce del ponte nel portachiavi: servizio `pynteracta`, nome
  `mcp-bridge:<schema>://<host>[:porta]<percorso>`, con l'URL minuscolo e senza barra finale.
  Il valore è un JSON `{collection: {key: value}}` con token, informazioni del client e scadenza
  dell'`OAuth` di fastmcp.
- `Config.mcp_server`: dizionario grezzo. I `config.toml` esistenti non cambiano.

## Flussi

Avvio in rete:

```text
cli mcp serve --transport http
  → mcp_server.serve(transport="http", http=<opzioni date>)
    → setup_default_logging(INFO) + force_fastmcp_settings() + import fastmcp (o ImportError → 2)
    → resolve_server_profile(...)                      (come stdio)
    → resolve_http_settings(opzioni, os.environ, config.mcp_server)
         chiavi sconosciute, obbligatorie, URL https, TLS in coppia, file segreti, state dir
    → rifiuti legati al profilo: service account, audit_log_bodies, audit_log_raw,
      enable_task_writes
    → setup_default_logging(livello del profilo, audit senza body)
    → quiet_third_party_loggers()                      (+ uvicorn, + filtro di redazione)
    → ServerKeys.derive(chiave del server)
    → build_http_server(...) → build_asgi_app(...) → run_http(...)  (porta aperta qui)
```

Chiamata di uno strumento in rete:

```text
client MCP ──Bearer JWT del proxy──▶ AccessLogMiddleware ▶ http_app (auth di fastmcp)
  load_access_token: JWT del proxy → token Google della persona (archivio), rinnovato se scaduto
  → verifica presso Google (tokeninfo) → AccessToken(subject=sub, token=<Google>)
  → middleware: ErrorTranslation → PersonRateLimit (per sub)
  → strumento sincrono, in un thread di lavoro
      ctx.session() → PersonSessions.acquire(current_person())
         sessione del sub (creata se manca; chiusura degli inattivi e oltre il tetto)
         lock della sessione; session.google_token = token della richiesta
         client = InteractaClient(base_url, base_path, api_version, timeout,
                                  google_token_provider=lambda: session.google_token)
      → chiamata a Interacta; errori → tool_error(mode="http")
  ◀ riga di accesso: metodo, percorso, stato, durata, person=<id opaco>
```

Il token Interacta scade e il client ne chiede uno nuovo al provider. Il provider restituisce il
token Google dell'ultima richiesta, cioè quello già rinnovato dal proxy (14-C19).

Login (proxy di fastmcp, configurato):

```text
client → POST /register (redirect su loopback, altrimenti 400) o client_id = URL dei metadati
       → GET /authorize → pagina di consenso (la prima volta) → POST consenso
       → redirect a Google (client Web, openid email, access_type=offline)
       → GET /auth/callback?code&state (riga di accesso senza query)
       → scambio del codice presso Google → archivio cifrato → redirect al client
client → POST /token → JWT firmato con la chiave derivata dalla chiave del server
```

Ponte:

```text
mcp bridge --url URL
  → open_keychain() (o 2 prima del protocollo) → KeychainTokenStore(voce per URL)
  → OAuth(token_storage=store, callback_timeout=login_timeout, scopes=[openid, email])
  → create_proxy(LockedClient(URL, auth=oauth)).run(transport="stdio")
     a ogni richiesta inoltrata: LockedClient.__aenter__
        FileLock(URL).acquire(timeout=login_timeout)
        → collegamento: token validi → nessun browser
                        token scaduti → rinnovo presso il server
                        nessun token o rinnovo rifiutato → browser (webbrowser.open) e callback
        → release
mcp bridge --logout --url URL → open_keychain().delete(voce) → nota se assente → 0
```

Errori:
- un errore di configurazione all'avvio esce con `2` prima di aprire la porta, oppure, nel ponte,
  prima di parlare il protocollo;
- un errore di uno strumento in rete diventa `ToolError` con la categoria e il suggerimento per
  il modo;
- un `401` del proxy porta il client a rinnovare;
- nel ponte, connessione rifiutata, login annullato o timeout diventano un errore MCP leggibile
  e nessuna scrittura nel portachiavi;
- un'eccezione inattesa è mascherata da fastmcp (`mask_error_details=True`).

## Interfaccia

CLI, testo in inglese come il resto della CLI:

- `pynteracta mcp serve [--transport stdio|http] [--profile P] [--enable-task-writes]` e, solo
  con `http`: `--host`, `--port`, `--public-url`, `--web-client-id`, `--client-secret-file`,
  `--server-key-file`, `--state-dir`, `--tls-cert-file`, `--tls-key-file`,
  `--session-idle-timeout`, `--max-sessions`, `--rate-limit`. Una qualunque di queste con
  `stdio` dà l'errore d'uso "Network options require --transport http" e codice `2`.
- `pynteracta mcp bridge --url URL [--login-timeout 300]` e
  `pynteracta mcp bridge --logout --url URL`.
- L'help di `mcp` diventa "MCP server and bridge commands.".

Rete:
- `POST /mcp` (Streamable HTTP, con bearer);
- le rotte OAuth di fastmcp: `/.well-known/oauth-authorization-server`,
  `/.well-known/oauth-protected-resource/mcp`, `/register`, `/authorize`, `/consent`, `/token`,
  `/auth/callback`;
- `GET /health`.

Messaggi agli strumenti:
- `[authentication] … — What to do: Sign in again from your MCP client (reconnect or
  re-authenticate the server), then retry.`
- `[rate_limited] Too many calls — What to do: Wait a minute before calling again; this server
  does not retry by itself.`

Nessuna pagina web propria: la pagina di consenso è quella di fastmcp.

## Configurazione

Variabili d'ambiente nuove, lette dalla libreria e non da typer:

| Variabile | Predefinito |
|---|---|
| `PYNTERACTA_MCP_PROFILE` | profilo corrente |
| `PYNTERACTA_MCP_HOST` | `127.0.0.1` |
| `PYNTERACTA_MCP_PORT` | `8765` |
| `PYNTERACTA_MCP_PUBLIC_URL` | obbligatoria |
| `PYNTERACTA_MCP_WEB_CLIENT_ID` | obbligatoria |
| `PYNTERACTA_MCP_CLIENT_SECRET_FILE` | obbligatoria (percorso) |
| `PYNTERACTA_MCP_SERVER_KEY_FILE` | obbligatoria (percorso) |
| `PYNTERACTA_MCP_STATE_DIR` | `<user_data_dir("pynteracta")>/mcp-server` |
| `PYNTERACTA_MCP_TLS_CERT_FILE`, `PYNTERACTA_MCP_TLS_KEY_FILE` | nessuno |
| `PYNTERACTA_MCP_SESSION_IDLE_TIMEOUT` | `3600` |
| `PYNTERACTA_MCP_MAX_SESSIONS` | `200` |
| `PYNTERACTA_MCP_RATE_LIMIT` | `60` |

Le stesse chiavi, senza prefisso, stanno nella tabella `[mcp_server]`. Nessuna variabile accetta
il valore di un segreto.

Le variabili `PYNTERACTA_MCP_*` non entrano nel profilo. `_EnvSettings` non le conosce, e
pydantic-settings con `extra` predefinito le ignora; un test di caratterizzazione lo fissa.

Il progetto non ha un file d'esempio dell'ambiente per la libreria. Gli esempi vanno nella guida
del server di rete: unità systemd con `LoadCredential=`, `config.toml` con `[mcp_server]`,
creazione della chiave con `openssl rand -out server.key 32` e `chmod 600`.

## Sicurezza e dati personali

- **Segreti mai nei log** (regola non negoziabile):
  - client secret, chiave del server e chiave TLS sono letti da file in `SecretBytes`, con
    `__repr__` redatto, e passati solo a fastmcp, uvicorn e HKDF;
  - i messaggi d'errore nominano il percorso;
  - il log di accesso usa `scope["path"]` e mai `query_string`;
  - uvicorn ha `access_log=False` e `log_config=None`;
  - i logger di terze parti (`fastmcp`, `mcp`, `httpx2`, `uvicorn*`) restano almeno a
    `WARNING`, senza tracce, con un filtro che passa il messaggio formattato da `redact_string`
    e da un'espressione per `code=`, `state=`, `ya29.` e `1//`. Così si coprono anche i token
    Google, che non sono JWT;
  - i test 14-C30 e 14-C31 cercano valori finti noti in tutti i flussi catturati (stderr,
    structlog, `caplog`).
- **Segreti del server di rete**:
  - l'archivio è cifrato con una chiave derivata dalla chiave del server, mai dal client
    secret;
  - la cartella dello stato è `0o700`, i file segreti `0o600`, controllati all'avvio;
  - nessuna opzione, variabile o chiave di `config.toml` accetta il valore di un segreto;
  - un service account è rifiutato all'avvio;
  - `audit_log_bodies` e `audit_log_raw` sono rifiutati;
  - il token di una persona non serve un'altra, perché le sessioni sono separate per `sub`, con
    client e cache del token propri (14-C17).
- **Dati personali fuori dai log**:
  - le persone compaiono solo come `person=<HMAC troncato>`;
  - le `claims` di `AccessToken` (email, nome) non sono mai passate a structlog;
  - `current_person()` restituisce solo `sub` e token.
- **Segreti di lunga durata solo nel portachiavi** (postazioni):
  - i token del ponte passano da `pynteracta.keychain`, con l'allowlist dei backend;
  - nessun `KeyringStore` di `py-key-value`, che userebbe `keyring` senza allowlist;
  - il file di lock del ponte contiene solo il PID di filelock, nessun token.
- **Nessuna operazione ripetuta**:
  - il server è di sola lettura in rete;
  - il limite di frequenza risponde con un errore e non ritenta;
  - il ponte non ritenta le chiamate inoltrate.
- **Canale stdio**: il ponte apre il portachiavi e configura il logging su stderr prima di
  `run(transport="stdio")`; il browser lo apre solo l'`OAuth` del client del ponte. Il server
  non importa né chiama `webbrowser` (14-C40).
- **Host header**: `http_app(allowed_hosts=[host dell'URL pubblico, più localhost per le
  prove])` mantiene la protezione di fastmcp contro il DNS rebinding.

## Test di caratterizzazione

Scritti e verdi prima delle modifiche, nel primo task.

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `ServerContext.session()` e `get_client()` | Un client per profilo costruito alla prima chiamata e riusato; chiamate serializzate dal lock; portachiavi aperto solo per `google_oauth2` senza token statico; errore di costruzione che risale e chiamata successiva che riprova | Già coperti da `test_mcp_server_read.py` e `test_mcp_server_errors.py`. Si aggiunge un test esplicito sul riuso del client e sul nuovo tentativo dopo un errore, in `test_mcp_server_read.py` |
| `results.identity()` e `get_current_identity` su stdio | Chiavi e valori del dizionario restituito oggi | Test con l'uguaglianza esatta del dizionario per un profilo SA e per uno Google |
| `errors.tool_error()` | Testi esatti dell'errore `authentication` (con `invalid_client` e senza) | Già coperti in `test_mcp_server_errors.py`; si verifica che siano asserzioni di testo esatto, altrimenti si aggiungono |
| `quiet_third_party_loggers()` | Livello, `propagate=False`, nessuna traccia per `fastmcp`, `mcp`, `httpx2` | Già coperti in `test_mcp_server_startup.py` |
| `config.load_config()` | Una tabella `[mcp_server]` sconosciuta oggi è ignorata e gli altri comandi funzionano; le variabili `PYNTERACTA_MCP_*` non cambiano il profilo | Nuovo test in `test_config.py` |
| `cli mcp serve` senza opzioni nuove | Chiama `serve()` con profilo, scritture, livello, file e override; codice `2` per extra mancante e configurazione | Già coperti in `test_cli_mcp.py` |
| Garanzie di fastmcp usate dal piano | (a) `get_access_token()` funziona dentro uno strumento **sincrono**, nel thread di lavoro. (b) `@custom_route` non richiede autenticazione con `auth` attivo. (c) Un middleware ASGI esterno vede `scope["user"]` dopo l'autenticazione. (d) `create_proxy` con un `Client` non connesso chiama `new()` ed entra nel client a ogni richiesta. (e) `FernetEncryptionWrapper(raise_on_decryption_error=False)` tratta un'altra chiave come assenza. (f) Con `require_authorization_consent="remember"` il secondo `/authorize` dello stesso client nello stesso browser salta il consenso. (g) `allowed_client_redirect_uris` rifiuta host non elencati. (h) `_create_upstream_oauth_client` è usato per scambio e rinnovo | Nuovi test in `test_mcp_fastmcp_contract.py`; scattano se un aggiornamento di fastmcp 4.2.x cambia queste garanzie |

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 14-C01 | La suite della spec 11 passa invariata, salvo lo snapshot di `get_current_identity`. `serve()` con `transport` omesso e con `"stdio"` chiama `run(transport="stdio")` (fixture `fake_run`). Lo snapshot dell'elenco su stdio differisce da quello della spec 11 solo nella descrizione di `get_current_identity`, controllato confrontando i due elenchi campo per campo | unitario |
| 14-C02 | `asgi_client` con il bearer di una persona loggata: `list_tools()` è uguale allo snapshot ed è uguale all'elenco ottenuto con `Client(build_server(..., enable_task_writes=False))` in memoria | unitario |
| 14-C03 | Con `fastmcp` reso non importabile (`sys.modules["fastmcp"] = None`), `CliRunner` su `mcp serve --transport http`, `mcp bridge --url …` e `mcp bridge --logout --url …`: codice `2` e `pynteracta[mcp]` su stderr | unitario |
| 14-C04 | Parametrizzato sulle 12 opzioni di rete con `--transport stdio`: codice `2`, `serve` mai chiamata | unitario |
| 14-C05 | Profilo SA con `--transport http`: codice `2`, messaggio sull'identità personale, `run_http` mai chiamata (sonda) | unitario |
| 14-C06 | `--transport http --enable-task-writes`: codice `2`, messaggio "read-only" | unitario |
| 14-C07 | Parametrizzato su `audit_log_bodies` e `audit_log_raw` nel profilo: codice `2`, messaggio con il nome dell'impostazione | unitario |
| 14-C08 | `resolve_http_settings` con `http://intranet.example`: errore. Con `http://localhost:8765` e `https://mcp.example.org`: valido, `run_http` raggiunta (sonda) | unitario |
| 14-C09 | Parametrizzato sulle 4 impostazioni obbligatorie assenti da opzione, variabile e tabella: codice `2` e nome dell'impostazione nel messaggio | unitario |
| 14-C10 | Su POSIX (`skipif` Windows), parametrizzato su client secret, chiave del server e chiave TLS × mancante, vuoto o `0o644`: codice `2`, percorso nel messaggio, valore finto noto assente da stderr. Chiave di 31 byte: codice `2` | unitario |
| 14-C11 | Cartella `0o755`: codice `2`. Cartella assente: creata con `0o700` (`stat`) | unitario |
| 14-C12 | Solo certificato o solo chiave: codice `2`. Con entrambi, generati da `cryptography`: `run_http` in un thread su `127.0.0.1` porta 0, `httpx` con `verify=<cert>` su `GET /health` → `200`; poi lo stop | integrazione locale (uvicorn vero, nessuna rete esterna) |
| 14-C13 | Parametrizzato su `public_url`, `port`, `rate_limit` e `profile`: tabella + variabile + opzione → opzione; tabella + variabile → variabile; solo tabella → tabella; niente → predefinito | unitario |
| 14-C14 | `[mcp_server]` con `client_secret = "<valore finto>"`, `server_key = …` o `foo = 1`: codice `2`, nome della chiave nel messaggio, valore assente. Ispezione dei parametri di `mcp serve` e dei nomi accettati da `resolve_http_settings`: nessuno è un valore di segreto | unitario |
| 14-C15 | `build_http_server` + `asgi_server` avviato, con `respx` che fallisce su ogni rotta di Interacta, `FakeGoogle` con i contatori e `webbrowser.open` sostituito da una sonda: zero chiamate fino alla prima richiesta | unitario |
| 14-C16 | `POST /mcp` senza `Authorization` e con `Bearer abc`: `401`, `WWW-Authenticate` presente, nessuna rotta di Interacta chiamata. I metadati `oauth-protected-resource` dichiarano `scopes_supported` ⊇ {`openid`, `email`} | unitario |
| 14-C17 | Persone A e B con `sub`, token Google e risposte di Interacta diverse. Chiamate alternate e poi contemporanee (`asyncio.gather`) a `get_current_identity`. Ciascuna riceve il proprio utente; ogni richiesta verso Interacta per A porta il JWT dello scambio fatto con il token Google di A, verificato sui `respx.calls` | unitario |
| 14-C18 | Rotta di Interacta per A che si blocca su un `threading.Event`. Nel frattempo B completa una chiamata e `GET /health` risponde `200`. Una seconda chiamata di A non arriva a Interacta finché l'evento non è rilasciato (contatore delle chiamate) | unitario |
| 14-C19 | Token Interacta di A scaduto (`fresh_jwt(-1)`) e nuovo token Google per lo stesso `sub` (rinnovo del proxy simulato da `FakeGoogle`): lo scambio successivo porta il token nuovo nel body e la chiamata riesce senza `/authorize` | unitario |
| 14-C20 | Parametrizzato su scambio `401` e scambio `403`, compreso il token Google rifiutato da Interacta allo scambio: errore `[authentication]` con "Sign in again from your MCP client" e senza `pynteracta auth login`. Una chiamata successiva riceve una risposta. Un token rifiutato da Google alla verifica (`tokeninfo` non `200`) non arriva allo strumento: fastmcp risponde `401` all'HTTP, come in 14-C16, e il client rinnova o rifà il login; il test lo verifica qui | unitario |
| 14-C21 | `PersonSessions` con orologio iniettato: oltre il timeout la sessione è chiusa (client `close()` chiamato) e la chiamata successiva rifà lo scambio (contatore). Con `max_sessions=2` e tre persone è chiusa la meno recente; una sessione `in_use` non è chiusa | unitario |
| 14-C22 | `rate_limit=2`, orologio fermo: terza chiamata di A → `[rate_limited]`, nessuna chiamata a Interacta; una chiamata di B riesce | unitario |
| 14-C23 | In rete: dizionario esatto con utente, `identity_type="google_oauth2"`, `origin="server_login"`, tenant, `task_writes_enabled=False`, `warnings=[]` e nessuna chiave `profile_name`. Su stdio: il dizionario del test di caratterizzazione, invariato | unitario |
| 14-C24 | Parametrizzato su `ALL_TOOL_CALLS[1:12]` con `mock_all_tools()`: risultato in rete uguale a quello su stdio (profilo Google). Per tre strumenti, Interacta `404`, `403` e timeout: stesso testo d'errore nei due modi | unitario |
| 14-C25 | `POST /register` con redirect `http://localhost:5555/cb` e `http://127.0.0.1:5555/cb`: accettati. Con `http://evil.example/cb` e `https://evil.example/cb`: rifiutati. `/authorize` con `client_id` = URL dei metadati di Claude Code, con il fetch CIMD (`ssrf_safe_fetch_response`) sostituito da una risposta finta: accettato | unitario |
| 14-C26 | Primo `/authorize`: `200` con la pagina di consenso. Dopo `POST /consent`, con i cookie del browser simulato: un secondo `/authorize` dà `302` verso Google | unitario |
| 14-C27 | Dopo `login(A)`: lettura di tutti i byte sotto `state_dir`; nessuna occorrenza dei valori finti noti di refresh token, access token Google, client secret e token emessi al client | unitario |
| 14-C28 | Login, chiusura dell'app ASGI, nuova app con la stessa chiave e la stessa cartella: `POST /token` con `grant_type=refresh_token` riesce e una chiamata riesce senza `/authorize`. Con un'altra chiave: l'avvio riesce, il rinnovo dà `400 invalid_grant` e nessuna eccezione non gestita (`caplog` senza `ERROR` di pynteracta) | unitario |
| 14-C29 | Archivio scritto con il client secret S1, nuova app con S2 e la stessa chiave: il rinnovo riesce. `ServerKeys.derive(k)`: le tre chiavi sono diverse tra loro | unitario |
| 14-C30 | `GET /auth/callback?code=CODICE-FINTO&state=STATO-FINTO` e `GET /health?x=1`: la riga `mcp.http.request` ha metodo, `path="/auth/callback"`, stato e durata. In stderr (`capfd`), `caplog` e structlog catturato non compaiono né `CODICE-FINTO` né `STATO-FINTO`. Per uvicorn: test su `run_http` con un uvicorn vero, che controlla `config.access_log is False` e nessuna riga `uvicorn.access` | unitario + integrazione locale |
| 14-C31 | Flusso completo con valori finti noti: registrazione, login, chiamate riuscite e fallite, errore del proxy (codice sconosciuto a `/auth/callback`, `/token` con un refresh token sbagliato). Nessuno dei valori (bearer, token Google, refresh, client secret, chiave del server, email, nome, `sub`) compare nei log catturati | unitario |
| 14-C32 | Chiamate di A e B: le righe portano `person` diversi. `opaque_id` dello stesso `sub` è uguale con la stessa chiave, anche dopo la ricostruzione del server, e diverso con un'altra chiave | unitario |
| 14-C33 | `GET /health` senza header: `200`, body esatto `{"status":"ok"}` letto con `json.loads`, zero chiamate a `FakeGoogle` e a `respx` | unitario |
| 14-C34 | Sottoprocesso `bridge_launcher.py` verso un uvicorn vero del server di test su `127.0.0.1`, con token già nel portachiavi finto: `initialize`, `tools/list` e `tools/call get_current_identity`. Ogni riga di stdout è JSON-RPC valido, i log stanno su stderr, l'elenco coincide con quello del server | integrazione locale |
| 14-C35 | In processo: `run_bridge` con `MemoryKeychain` e la sonda del browser che esegue il login headless sul server ASGI. Primo avvio: una chiamata del browser con l'URL di `/authorize` del server, voce `mcp-bridge:<url>` scritta. Secondo avvio: zero chiamate del browser, la chiamata riesce. Rinnovo rifiutato: il browser è chiamato di nuovo | unitario |
| 14-C36 | Due `run_bridge`/`LockedClient` concorrenti, in due **processi** (`multiprocessing` con `spawn`) per provare `filelock` davvero, che condividono un portachiavi finto su file del test e un server uvicorn locale: una sola chiamata del browser (contatore su file) e due chiamate riuscite | integrazione locale |
| 14-C37 | `open_keychain` che solleva `ConfigurationError` (backend in chiaro, assente): `bridge()` e `mcp bridge` escono con `2`, messaggio su stderr, stdout vuoto, nessun file nuovo nelle cartelle utente di pynteracta (`tmp_path` come `HOME`) | unitario |
| 14-C38 | URL su una porta chiusa: errore che contiene "not reachable". Callback con `error=access_denied`: "cancelled". `callback_timeout` di 1 s senza callback: "did not complete". In tutti i casi la voce del portachiavi è assente | unitario |
| 14-C39 | `logout_bridge(url)` con la voce presente: eliminata, nessuna richiesta (`respx` e `FakeGoogle` a zero), `0`. Senza voce: `0` e nota "nothing to remove" su stderr | unitario |
| 14-C40 | In tutti i test del server (stdio e rete) una fixture `autouse` sostituisce `webbrowser.open` con una sonda che fa fallire il test. Un test dedicato percorre login, errore di autenticazione e rinnovo in rete e verifica zero chiamate | unitario |
| 14-C41 | `serve()` senza argomenti nuovi: `run(transport="stdio")`. `mcp_server.bridge(url)` e `mcp_server.bridge_logout(url)` producono gli effetti di 14-C35 e 14-C39 | unitario |
| 14-C42 | Con `FakeGoogle` e i suoi contatori: due chiamate con lo stesso token, una sola verifica; `time.time` del modulo della cache di fastmcp spostato di 301 s, nuova verifica; un token che scade prima dei 5 minuti si verifica di nuovo alla scadenza | unitario |
| 14-C43 | `FakeGoogle` parametrizzato su timeout (`httpx2.ReadTimeout`), connessione chiusa (`httpx2.ConnectError`) e `tokeninfo` `503`: `POST /mcp` riceve `503` con `Retry-After`, nessuno strumento chiamato, token assente da corpo e log; `tokeninfo` `400` → `401`. Ponte in processo verso lo stesso server: errore leggibile, sonda del browser mai chiamata | unitario |
| 14-C45 | Due proxy del ponte costruiti una volta e tenuti (due `OAuth`, come due processi) sullo stesso `MemoryKeychain`; `FakeGoogle` con token di 2 secondi; dopo la scadenza il primo chiama (rinnovo), poi il secondo: una sola apertura del browser, due rinnovi al più verso Google finto, tutte e due le chiamate riuscite | unitario |
| 14-C46 | `HTTPS_PROXY` nell'ambiente, server costruito senza trasporto dei test: il trasporto che il client della verifica sceglie per `https://oauth2.googleapis.com/tokeninfo` non è quello diretto | unitario |
| 14-C47 | `FakeGoogle` con il rinnovo che va in timeout, chiude la connessione o risponde `503`: `POST /token` → `503`, `Retry-After`, `temporarily_unavailable`, nessun token in corpo e log; tolto il guasto, lo stesso refresh token → `200`. Ponte in processo con token scaduti e rinnovo che fallisce: errore leggibile, sonda del browser ferma a una apertura, poi chiamata riuscita | unitario |
| 14-C48 | Come 14-C18, con il limitatore predefinito dei thread di anyio portato a 2 nel ciclo del test: una chiamata di A ferma su Interacta, tre in coda, poi una chiamata di B con un tempo massimo; il registro delle code è vuoto alla fine | unitario |
| 14-C49 | `load_secrets()` con il certificato TLS mancante e con un file segreto `0o000` (POSIX, non root) → `ConfigurationError` con nome e percorso, contenuto assente | unitario |
| 14-C50 | Dopo `quiet_third_party_loggers()`: un avviso `%d` con un intero, un `%s` con un testo, un `%d` con un testo; sullo standard error il numero, `***`, il modello senza argomenti, nessun "Logging error" | unitario |
| 14-C51 | Un `FileLock` sul file del lock del ponte tenuto dal test, ponte in processo con `login_timeout` breve: `MCPError` con il messaggio dell'altro ponte | unitario |
| 14-C52 | `PersonSessions` con un client che solleva in `close()`: la chiamata di B che chiude la sessione inattiva di A riesce, `in_use` di B torna a 0, la sessione di B si chiude poi per inattività | unitario |
| 14-C53 | `resolve_http_settings()` parametrizzato su booleani, decimali non interi, stringhe decimali, `nan` e `inf` → `ConfigurationError` con il nome; `8765.0` accettato | unitario |
| 14-C54 | `test_mcp_server_write.py`: per i tre strumenti di scrittura, la richiesta di scrittura risponde `200` con un testo non JSON o con una lista: `[unknown_outcome]`, "Do not repeat", una sola richiesta | unitario |
| 14-C55 | `test_cli_auth.py`: portachiavi in memoria che solleva in lettura o in eliminazione della sessione, con e senza `--revoke`: niente "Google session removed", nota che la sessione non è stata rimossa, codice d'errore | unitario |
| 14-C44 | `make_uvicorn_server()` con un'app ASGI di prova che risponde in streaming senza fine, su `127.0.0.1` porta 0 in un thread; una richiesta aperta; `server.should_exit = True` (lo stesso effetto del segnale); il thread termina entro 5 s più la tolleranza | unitario, uvicorn vero |

Verifica manuale: le quattro prove della spec, con gli esiti in
`specs/bozze/verifiche-spec-14.md`. Le prime tre sono bloccanti per `/sddpa:verifica`.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Sorgente del client intercambiabile dietro `ctx.session()` (`ProfileSource` e `PersonSessions`) | Due server distinti; strumenti che leggono `get_access_token()` da sé | `tools_read.py` resta com'è salvo l'identità; un solo insieme di strumenti garantisce la parità di 14-C02 e 14-C24 |
| `PynteractaGoogleProvider`, sottoclasse con un trasporto `httpx2` iniettabile | Patch di `httpx2.AsyncClient` nei test | Scelta del maintainer. `http_client` e `_create_upstream_oauth_client` sono punti di estensione dichiarati da fastmcp; nessuna patch di moduli altrui |
| Archivio con `FernetEncryptionWrapper(FileTreeStore)` costruito da noi | Archivio predefinito di fastmcp | Quello predefinito deriva la chiave dal client secret e sta in `~/.fastmcp`; la spec vuole la chiave del server e la cartella dello stato |
| HKDF-SHA256 con tre etichette dalla chiave del server; la chiave di firma passata come `bytes` | PBKDF2 di fastmcp sulla stringa; chiavi separate | `bytes` è usato così com'è da fastmcp. HKDF è adatto a un materiale già casuale di almeno 32 byte |
| uvicorn avviato da noi (`uvicorn.Server`) con l'app avvolta | `FastMCP.run(transport="http", uvicorn_config=…)` | Controllo diretto di `access_log`, `log_config`, TLS e dell'ordine dei middleware: il log di accesso deve stare fuori dall'autenticazione per vedere i `401` |
| Middleware di accesso ASGI puro | `BaseHTTPMiddleware` di Starlette | Non bufferizza le risposte in streaming dell'MCP e lascia passare `lifespan` |
| Limite di frequenza nostro, finestra scorrevole di 60 s per `sub` | `RateLimitingMiddleware` di fastmcp | Quello di fastmcp è un secchio di gettoni al secondo con un errore suo; la spec vuole "al minuto" e la categoria `rate_limited` nel formato del server |
| `Config.mcp_server` grezzo, convalidato solo all'avvio in rete | Modello con `extra="forbid"` dentro `Config` | Scelta del maintainer: una chiave sbagliata non rompe gli altri comandi |
| Variabili `PYNTERACTA_MCP_*` lette dalla libreria | `envvar=` di typer | La precedenza vale anche per `serve()` chiamata da codice (14-C13, 14-C41) |
| Ponte: `LockedClient` con `filelock` attorno al collegamento | Login prima del protocollo; lock negli hook di `OAuth` | Scelta del maintainer: il protocollo parte subito, come nel prototipo, e non si dipende da metodi interni dell'SDK |
| `filelock` nell'extra `mcp` | `fcntl`/`msvcrt` scritti da noi | Scelta del maintainer: multipiattaforma, timeout già gestito |
| Token del ponte in una voce JSON per URL, tramite `pynteracta.keychain` | `KeyringStore` di `py-key-value` | Allowlist dei backend (RNF-012); una voce sola si elimina con `--logout` senza elencare le chiavi |
| Uvicorn vero solo per TLS, accesso di uvicorn e ponte come sottoprocesso | Tutti i test su porta vera | `asgi_server` di fastmcp esercita tutta la pila HTTP senza socket ed è più veloce e deterministico |

## Rischi

- **Strumento sincrono e `get_access_token()`**: se fastmcp non propagasse il contesto al thread
  di lavoro, la persona non si troverebbe. Mitigazione: il contratto (a), scritto per primo. In
  alternativa `current_person()` si legge in un middleware asincrono e si passa con una
  `ContextVar` impostata prima di `call_next`.
- **Una verifica presso Google a ogni richiesta**: con la cache spenta, `GoogleTokenVerifier`
  chiama `tokeninfo` e `userinfo` a ogni richiesta MCP. Mitigazione: accettato per la prima
  versione (latenza di rete interna verso Google). Se la verifica sul campo lo mostra lento, si
  passa `cache_ttl_seconds` al verificatore nella sottoclasse, con una nuova decisione nel
  piano. Esito (2026-12-01, prove di T20 e task T23): le richieste impiegavano 250–400 ms e due
  verifiche su circa 230 sono andate nel timeout di 10 s; fastmcp le tratta come token non
  valido (`401`) e il client riapre il browser. Decisioni:
  - `cache_ttl_seconds=300` a `GoogleProvider`; la cache di fastmcp rispetta anche la scadenza
    del token;
  - il client `httpx2` della verifica, passato con `http_client`, ha un trasporto che annota
    in un oggetto della richiesta (una `ContextVar` impostata dal middleware esterno, con un
    oggetto mutabile, così l'annotazione sopravvive ai task figli) un errore di rete o una
    risposta `5xx` di Google, e rilancia;
  - il middleware esterno, lo stesso livello di quello di accesso, trasforma in `503` con
    `Retry-After: 30` e un corpo JSON fisso un `401` della richiesta annotata. Il `401` di
    fastmcp non cambia negli altri casi.
  Esito della revisione del codice (2026-12-01, task T26): il trasporto esplicito toglieva i
  proxy dell'ambiente e non vedeva un timeout nella lettura del corpo. Il client della verifica
  diventa una sottoclasse di `httpx2.AsyncClient` che annota in `send()`, senza trasporto
  esplicito in produzione. Al rinnovo, `exchange_refresh_token` del provider annota un errore
  di rete o un `5xx` di Google e solleva un `TokenError`; il middleware esterno trasforma quel
  `400` in `503` con `Retry-After` e l'errore `temporarily_unavailable`.
- **Più ponti vivi e rotazione del refresh token** (revisione del codice, task T25): l'`OAuth`
  di fastmcp carica i token una volta per processo. Decisione: una sottoclasse `BridgeOAuth`
  che, quando il token in memoria manca o è scaduto, prende il lock del ponte (lo stesso
  oggetto `FileLock` per URL nel processo, rientrante) e riparte dai token del portachiavi; un
  `5xx` al rinnovo solleva un errore del ponte invece di cancellare i token.
- **Chiamate in coda che occupano thread** (revisione del codice, task T27): gli strumenti sono
  sincroni e fastmcp li esegue nel pool di thread di anyio (40); con il solo lock della
  sessione ogni chiamata in attesa della stessa persona teneva un thread. Decisione: un
  middleware `PersonQueueMiddleware`, dopo il limite di frequenza, che fa aspettare le chiamate
  di una persona su un lock asincrono per `sub`, fuori dal pool; il lock della sessione resta
  come seconda difesa.
- **Correzioni minori della revisione** (task T28): controllo del certificato TLS e degli
  `OSError` di lettura dei file segreti; nei log di terze parti si mascherano solo gli argomenti
  non numerici e, se il messaggio non si formatta, si scrive il modello senza argomenti; il
  timeout del lock del ponte passa da `FailureLog` e da `describe_failure`; la chiusura dei
  client delle sessioni tolte sta dentro il `try` e i suoi errori diventano un avviso; i numeri
  delle impostazioni si controllano per tipo e finitezza.
- **Esito sconosciuto e logout** (revisione di sicurezza delle spec 11–13, task T29 e T30):
  `ServerContext.session()` tratta come `unknown_outcome` ogni eccezione inattesa che arriva
  dopo `WritePhase.begin()`, con un messaggio fisso senza i dettagli dell'eccezione; prima di
  `begin()` resta il mascheramento di fastmcp. `auth logout` intercetta `ConfigurationError`
  (portachiavi) prima del ramo della revoca fallita: gli errori della revoca non sono mai
  `ConfigurationError`.
- **Arresto con stream aperti**: uvicorn senza `timeout_graceful_shutdown` aspetta la chiusura
  di ogni connessione, e i client MCP tengono aperto uno stream `GET /mcp` (sul campo: SIGKILL
  di systemd dopo 90 s). Decisione (task T24): `timeout_graceful_shutdown=5` in
  `make_uvicorn_server()`.
- **Le `claims` contengono email e nome**: non devono mai finire nei log. Mitigazione:
  `current_person()` restituisce solo `sub` e token; 14-C31 cerca email e nome in tutti i log.
- **Limite di Windows sulle voci del portachiavi** (2560 byte in Gestione credenziali): il JSON
  dei token del ponte può superarlo. Mitigazione: un test misura la lunghezza della voce con
  token di dimensione realistica. Se si supera, la voce si divide in due (token e client), sempre
  legate all'URL, e `--logout` le elimina entrambe. Da segnalare nella verifica se resta un
  dubbio. Esito (2026-12-01, prova 3 di T20 e task T22): il test stimava la voce con token
  finti più corti; dopo un login vero la voce misura circa 2660 caratteri e Windows ne accetta
  1280 (2560 byte in UTF-16). Due voci non bastano: il JSON si divide in parti di al più 1000
  caratteri (`mcp-bridge:<URL>#<n>`), con un indice nella voce `mcp-bridge:<URL>` (numero di
  parti e impronta SHA-256). Una scrittura rifiutata dà un avviso e lascia i token in memoria.
- **Pagina di consenso e cookie nei test**: il consenso `"remember"` usa cookie e
  `Sec-Fetch-Site`. Mitigazione: il contratto (f) fissa gli header che il browser simulato deve
  mandare.
- **CIMD e protezione SSRF**: il fetch dei metadati di Claude Code risolve il DNS e rifiuta gli
  IP privati, quindi nei test va sostituito. Mitigazione: patch mirata di
  `ssrf_safe_fetch_response` solo in 14-C25; la prova vera è nella verifica manuale 3.
- **`allowed_hosts` e reverse proxy**: dietro un proxy l'header `Host` può essere quello
  interno. Mitigazione: si ammettono l'host dell'URL pubblico e quello di `--host`; la guida dice
  di inoltrare `Host`. Se in verifica non basta, si apre una correzione della spec.
- **Aggiornamenti di fastmcp 4.2.x**: proxy, consenso e CIMD evolvono. Mitigazione: i contratti
  (a)–(h) e il vincolo `<4.3`.
- **Test con processi e porte vere (14-C12, 14-C34, 14-C36)**: possono essere lenti o instabili
  in CI. Mitigazione: porta 0, timeout espliciti, nessuna attesa fissa, `spawn` per i processi.
