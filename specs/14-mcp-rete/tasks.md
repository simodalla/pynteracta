# Task 14 – Server MCP di rete in sola lettura, con il ponte locale

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regole comuni a ogni task con codice:

- I test si scrivono prima del codice. Si eseguono e si annota che sono rossi per il motivo giusto:
  modulo, funzione, opzione o campo che non esiste ancora.
- Poi si scrive il codice. Il commit arriva solo con i cinque controlli bloccanti verdi.
- Ogni test porta `# criterio: 14-Cmm` sulla riga sopra.
- Messaggi di commit in Conventional Commits, con la descrizione in italiano e l'id del task nella
  descrizione. Tipi: `test`, `build`, `refactor`, `feat(mcp)`, `feat(cli)`, `docs`.
- Gli snapshot syrupy nuovi o cambiati si generano con `--snapshot-update` e si leggono nel diff
  prima del commit.
- Nessuna rete esterna e nessun browser reale:
  - Interacta con `respx` (`assert_all_mocked=True`);
  - Google con `FakeGoogle` (`httpx2.MockTransport`) di `tests/unit/mcp_http_helpers.py`;
  - portachiavi con il `MemoryKeychain` di `tests/unit/google_fakes.py`;
  - server HTTP in processo con `fastmcp.utilities.tests.asgi_server`;
  - uvicorn vero su `127.0.0.1`, porta 0, solo in T13 (TLS e log di uvicorn), T17 (due ponti)
    e T18 (ponte come sottoprocesso).
- Test asincroni con `pytest-asyncio` in modalità `strict` e `@pytest.mark.asyncio` esplicito.
- Valori finti nei fixture, scelti per essere riconoscibili nei test dei log:
  - client secret `segreto-finto-client-web`;
  - chiave del server di 32 byte nota;
  - token Google `ya29.finto-A-…` e `ya29.finto-B-…`;
  - refresh token `1//finto-A-…`;
  - `sub` `sub-finto-A` e `sub-finto-B`;
  - persone `Mario Rossi` / `mario.rossi@example.org` e `Anna Bianchi` / `anna.bianchi@example.org`.
- I file segreti dei test si scrivono con `0o600`; i test sui permessi sono `skipif` su Windows.

## Elenco

### [x] T01 – Test di caratterizzazione del server stdio e della configurazione

- Criteri: nessuno direttamente. Fissa il comportamento che 14-C01, 14-C20 e 14-C23 devono
  conservare su stdio.
- Dipende da: nessuno
- Test:
  - `test_mcp_server_read.py`: `get_current_identity` su stdio restituisce il dizionario esatto di
    oggi, per un profilo SA e per uno Google. Il client del profilo è costruito una volta e
    riusato. Dopo un errore di costruzione, la chiamata successiva riprova.
  - `test_mcp_server_errors.py`: testo esatto dell'errore `authentication`, con `invalid_client`
    e senza. Si aggiunge solo se i test di oggi non confrontano il testo intero.
  - `test_config.py`: un `config.toml` con una tabella `[mcp_server]` qualunque si carica, e il
    profilo risolto non cambia. Una variabile `PYNTERACTA_MCP_PUBLIC_URL` nell'ambiente non entra
    nel profilo.
- Passi:
  1. Scrivere i test contro il codice di oggi. Devono essere verdi subito. Se uno è rosso, il
     piano descrive male il comportamento attuale: fermarsi e dirlo al maintainer.
  2. Controlli bloccanti. Commit: `test: caratterizzazione del server MCP su stdio e della
     configurazione (14-T01)`.

### [x] T02 – Dipendenza filelock e garanzie di fastmcp

- Criteri: nessuno direttamente. Fissa le ipotesi (a)–(h) del piano.
- Dipende da: nessuno
- Test: `test_mcp_fastmcp_contract.py`, un test per ciascuna garanzia:
  - (a) `get_access_token()` dentro uno strumento sincrono, eseguito in un thread di lavoro;
  - (b) `@custom_route` raggiungibile senza bearer con `auth` attivo;
  - (c) un middleware ASGI esterno vede `scope["user"]` dopo l'autenticazione;
  - (d) `create_proxy` con un `Client` non connesso entra in un client nuovo a ogni richiesta;
  - (e) `FernetEncryptionWrapper(raise_on_decryption_error=False)` tratta un'altra chiave come
    assenza;
  - (f) con `require_authorization_consent="remember"` il secondo `/authorize` salta il
    consenso, e sono fissati gli header che servono al browser simulato;
  - (g) `allowed_client_redirect_uris` rifiuta host non elencati;
  - (h) scambio e rinnovo passano da `_create_upstream_oauth_client`.
- Passi:
  1. `pyproject.toml`: `filelock>=3.12` nell'extra `mcp`; `uv lock` e `uv sync --extra mcp`.
  2. Scrivere i contratti. Devono essere verdi con fastmcp 4.2.4. Se (a) è rosso, adottare
     l'alternativa del piano (`ContextVar` impostata da un middleware asincrono) e dirlo al
     maintainer. Se è rosso un altro contratto, fermarsi: il piano va corretto.
  3. Controlli bloccanti. Commit: `build: filelock nell'extra mcp e garanzie di fastmcp per il
     server di rete (14-T02)`.

### [x] T03 – Sorgente del client dietro `ctx.session()`

- Criteri: nessuno direttamente. Rifattorizzazione: i test di T01 e della spec 11 restano verdi
  senza modifiche.
- Dipende da: T01
- Test: la suite di oggi; un test di `sources.py` che prova `ProfileSource` da sola (un client,
  un lock, portachiavi aperto solo per `google_oauth2` senza token statico).
- Passi:
  1. `mcp_server/sources.py`: protocollo `ClientSource` (`acquire()` e `identity_fields()`) e
     `ProfileSource`, con la logica di oggi di `ServerContext.get_client()` e del lock.
  2. `server.py`: `ServerContext` riceve `source` e `mode` e delega `session()` ad `acquire()`.
     `create_server()` costruisce una `ProfileSource` con `mode="stdio"`.
  3. Controlli bloccanti. Commit: `refactor: sorgente del client del server MCP (14-T03)`.

### [x] T04 – Sessioni per persona

- Criteri: 14-C21
- Dipende da: T03
- Test: `test_mcp_http_sessions.py::TestPersonSessions`, con `PersonSessions` da sola, un
  orologio iniettato e una fabbrica di client finta:
  - oltre `idle_timeout` la sessione è chiusa (`close()` del client chiamato) e la richiesta
    successiva crea un client nuovo;
  - con `max_sessions=2` e tre persone è chiusa la meno recente;
  - una sessione in uso non è chiusa;
  - il lock di una persona non blocca le altre;
  - il token Google corrente è aggiornato a ogni `acquire()`.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `sources.py`: `PersonSession` e `PersonSessions(base_url, base_path, api_version, timeout,
     idle_timeout, max_sessions, clock)`. Il client è
     `InteractaClient(..., google_token_provider=lambda: session.google_token)`.
  3. Controlli bloccanti. Commit: `feat(mcp): sessioni per persona del server di rete (14-T04)`.

### [x] T05 – Identità ed errori secondo il modo

- Criteri: 14-C01 (snapshot su stdio), 14-C20 (testo del suggerimento), 14-C23 (parte stdio)
- Dipende da: T03
- Test:
  - `test_mcp_server_startup.py`: lo snapshot dell'elenco su stdio cambia solo nella descrizione
    di `get_current_identity`. Il test confronta, campo per campo, il vecchio elenco (salvato
    prima dell'aggiornamento come costante del test) con il nuovo.
  - `test_mcp_server_read.py`: il dizionario di T01 su stdio resta uguale.
  - `test_mcp_server_errors.py`: con `mode="http"` l'errore `authentication` contiene "Sign in
    again from your MCP client" e non contiene `pynteracta auth login`. Con `mode="stdio"` il
    testo è quello di T01. La categoria `rate_limited` ha il suo suggerimento.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `tools_read.py`: nuova `_IDENTITY`. `get_current_identity` usa `ctx.identity_fields()`.
  3. `results.identity()`: `profile_name` facoltativo e `origin`. Su stdio la forma resta
     quella della spec 11.
  4. `errors.py`: `RATE_LIMITED`, `tool_error(..., mode)`, suggerimento di autenticazione per
     modo. `ServerContext.session()` passa il modo.
  5. `--snapshot-update`, lettura del diff, controlli bloccanti. Commit: `feat(mcp): identità ed
     errori del server secondo il trasporto (14-T05)`.

### [x] T06 – Impostazioni del server di rete

- Criteri: 14-C08, 14-C09, 14-C10, 14-C11, 14-C12 (certificato senza chiave e viceversa),
  14-C13, 14-C14 (tabella e variabili)
- Dipende da: nessuno
- Test: `test_mcp_http_startup.py::TestSettings`, su `resolve_http_settings()`,
  `load_secret_file()` e `prepare_state_dir()` senza fastmcp:
  - URL pubblico `http://` non locale rifiutato; `http://localhost:…` e `https://…` accettati;
  - impostazioni obbligatorie mancanti, ciascuna nominata nel messaggio;
  - file segreti mancanti, vuoti o `0o644`: il messaggio ha il percorso e non il contenuto;
    chiave di 31 byte rifiutata;
  - cartella dello stato `0o755` rifiutata; cartella assente creata `0o700`;
  - TLS incompleto rifiutato;
  - precedenza opzione > variabile > tabella > predefinito su più impostazioni;
  - chiavi sconosciute, `client_secret` e `server_key` nella tabella rifiutate senza mostrarne
    il valore;
  - `repr()` di `SecretBytes` redatto.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `config.py`: `Config.mcp_server: dict[str, Any] = {}`. I test di T01 restano verdi.
  3. `mcp_server/http_settings.py`: `HttpSettings`, `SecretBytes`, `resolve_http_settings`,
     `load_secret_file`, `prepare_state_dir`, avviso su Windows. Ogni errore è una
     `ConfigurationError`.
  4. Controlli bloccanti. Commit: `feat(mcp): impostazioni e controlli d'avvio del server di
     rete (14-T06)`.

### [x] T07 – Chiavi derivate dalla chiave del server

- Criteri: 14-C29 (chiavi distinte), 14-C32 (identificativo opaco)
- Dipende da: nessuno
- Test: `test_mcp_http_logs.py::TestServerKeys`:
  - le tre chiavi derivate sono diverse tra loro, e la chiave Fernet è valida;
  - `opaque_id`: stesso `sub` e stessa chiave danno lo stesso valore, anche in due derivazioni
    separate; chiave diversa dà un valore diverso; due `sub` danno valori diversi;
  - il valore ha 12 caratteri esadecimali e non contiene il `sub`.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/keys.py`: `ServerKeys.derive()` con HKDF-SHA256 e le tre etichette del piano,
     `opaque_id()` con HMAC-SHA256.
  3. Controlli bloccanti. Commit: `feat(mcp): chiavi derivate e identificativo opaco del server
     di rete (14-T07)`.

### [x] T08 – Server di rete: login, metadati, registrazione, consenso, `/health`

- Criteri: 14-C02, 14-C15, 14-C16, 14-C25, 14-C26, 14-C33
- Dipende da: T02, T05, T06, T07
- Test:
  - `tests/unit/mcp_http_helpers.py`: `FakeGoogle`, file segreti, `http_settings()` di prova,
    `login(asgi, person)` headless sul trasporto ASGI, `bearer_client(asgi, token)`. Una
    fixture `autouse` in `conftest.py` sostituisce `webbrowser.open` con una sonda che fa
    fallire i test del server.
  - `test_mcp_http_auth.py`: 14-C15 (nessuna chiamata a Google, Interacta o browser fino alla
    prima richiesta), 14-C16 (`401` con `WWW-Authenticate` e scope nei metadati), 14-C25
    (registrazione su loopback sì, altri host no; CIMD di Claude Code con il fetch sostituito),
    14-C26 (consenso la prima volta, poi `302` verso Google).
  - `test_mcp_http_tools.py`: 14-C02, cioè elenco in rete uguale allo snapshot e all'elenco
    stdio senza scritture.
  - `test_mcp_http_logs.py`: 14-C33, cioè `/health` con il corpo esatto e nessuna chiamata
    simulata.
- Passi:
  1. Scrivere helper e test e vederli rossi.
  2. `mcp_server/http_server.py`: `PynteractaGoogleProvider` con trasporto `httpx2`
     facoltativo, archivio `FernetEncryptionWrapper(FileTreeStore(state_dir))`, firma con la
     chiave derivata, redirect su loopback, consenso `"remember"`, scope `openid` ed `email`.
  3. `build_http_server()`: contesto `mode="http"` con `PersonSessions`, strumenti di lettura,
     `ErrorTranslationMiddleware`, `INSTRUCTIONS_HTTP`, rotta `GET /health`.
     `build_asgi_app()` con `allowed_hosts`.
  4. `mcp_server/__init__.py`: `build_http_server()` pubblica per i test, con lo stesso import
     protetto dall'extra.
  5. `--snapshot-update`, lettura del diff, controlli bloccanti. Commit: `feat(mcp): server di
     rete con login Google tramite il proxy OAuth (14-T08)`.

### [x] T09 – Identità della persona a ogni chiamata

- Criteri: 14-C17, 14-C18, 14-C19, 14-C20, 14-C23 (parte rete), 14-C24
- Dipende da: T04, T08
- Test:
  - `test_mcp_http_sessions.py`:
    - 14-C17: A e B, chiamate alternate e contemporanee; ogni richiesta a Interacta porta il
      token giusto;
    - 14-C18: chiamata lenta di A, B e `/health` rispondono, seconda chiamata di A in coda;
    - 14-C19: token Interacta scaduto e token Google nuovo per lo stesso `sub`;
    - 14-C20: scambio `401` e `403`, e token rifiutato da Google con `401` all'HTTP.
  - `test_mcp_http_tools.py`:
    - 14-C23: dizionario esatto in rete, senza `profile_name`;
    - 14-C24: gli 11 strumenti parametrizzati su `ALL_TOOL_CALLS`, stesso risultato e stessi
      errori (`404`, `403`, timeout) nei due modi.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `http_server.py`: `current_person()` legge `get_access_token()` e restituisce solo `sub` e
     token. `PersonSessions.acquire(person)` è collegata a `ctx.session()` in rete.
  3. `PersonSessions.identity_fields()`: `google_oauth2`, `server_login`, tenant, scritture spente,
     nessun avviso.
  4. Controlli bloccanti. Commit: `feat(mcp): identità della persona a ogni chiamata in rete
     (14-T09)`.

### [x] T10 – Archivio cifrato e riavvio del server

- Criteri: 14-C27, 14-C28, 14-C29 (cambio del client secret)
- Dipende da: T08
- Test: `test_mcp_http_auth.py::TestState`:
  - 14-C27: dopo un login, nessun valore finto noto nei byte della cartella dello stato;
  - 14-C28: riavvio con la stessa chiave, quindi rinnovo e chiamata senza `/authorize`; con
    un'altra chiave, avvio riuscito, `invalid_grant` al rinnovo e nessun `ERROR` di pynteracta;
  - archivio corrotto trattato come assente;
  - 14-C29: archivio scritto con il client secret S1 e letto con S2, rinnovo riuscito.
- Passi:
  1. Scrivere i test. Se sono già verdi grazie a T08, annotarlo nel commit. Se no, vederli rossi
     per il motivo giusto.
  2. Correggere `http_server.py` dove serve (percorso dell'archivio, chiave Fernet, niente
     archivio predefinito di fastmcp sotto `~/.fastmcp`).
  3. Controlli bloccanti. Commit: `test: archivio cifrato e riavvio del server di rete (14-T10)`,
     oppure `feat(mcp): …` se è servito codice.

### [x] T11 – Limite di frequenza per persona

- Criteri: 14-C22
- Dipende da: T09
- Test: `test_mcp_http_sessions.py::TestRateLimit`:
  - con `rate_limit=2` e orologio fermo, la terza chiamata di A dà `[rate_limited]` e nessuna
    richiesta a Interacta;
  - B riesce nello stesso minuto;
  - dopo 60 s simulati A riesce di nuovo.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/rate_limit.py`: `PersonRateLimitMiddleware` con finestra scorrevole per `sub` e
     orologio iniettabile. Registrato in `build_http_server()` dopo la traduzione degli errori.
  3. Controlli bloccanti. Commit: `feat(mcp): limite di frequenza per persona nel server di rete
     (14-T11)`.

### [x] T12 – Log di accesso e log senza segreti né dati personali

- Criteri: 14-C30 (riga di accesso), 14-C31, 14-C32 (righe di log)
- Dipende da: T09, T11
- Test: `test_mcp_http_logs.py`:
  - 14-C30: `GET /auth/callback?code=CODICE-FINTO&state=STATO-FINTO` e `GET /health?x=1`
    producono la riga `mcp.http.request` con metodo, percorso, stato e durata, senza query, e
    nessun log contiene i valori;
  - 14-C31: flusso completo con errori del proxy e nessun valore finto noto nei log catturati
    (`capfd`, `caplog`, structlog);
  - 14-C32: righe di A e B con `person` diversi e stabili.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/access_log.py`: middleware ASGI puro, con `lifespan` passato invariato e
     `person` preso da `scope["user"]`. Avvolge l'app in `build_asgi_app()`.
  3. `server.py`: `quiet_third_party_loggers()` aggiunge `uvicorn`, `uvicorn.error` e
     `uvicorn.access`, più il filtro di redazione (`redact_string` più `code=`, `state=`,
     `ya29.` e `1//`). I test di startup della spec 11 restano verdi.
  4. Controlli bloccanti. Commit: `feat(mcp): log di accesso senza query e redazione dei log del
     server di rete (14-T12)`.

### [x] T13 – Avvio in rete: `serve(transport="http")`, uvicorn, TLS, rifiuti, browser

- Criteri: 14-C01 (`serve()` stdio), 14-C05, 14-C06, 14-C07, 14-C12 (HTTPS), 14-C30 (uvicorn),
  14-C40, 14-C41 (parte `serve()`)
- Dipende da: T08, T12
- Test:
  - `test_mcp_http_startup.py`:
    - 14-C05/06/07: `serve(transport="http", …)` con profilo SA, con `enable_task_writes` e con
      `audit_log_bodies` o `audit_log_raw` solleva `ConfigurationError` con il messaggio
      atteso, e `run_http` (sonda) non è mai chiamata;
    - 14-C01 e 14-C41: `serve()` senza argomenti nuovi e con `transport="stdio"` chiama
      `run(transport="stdio")`.
  - `test_mcp_http_tls.py`:
    - 14-C12: certificato e chiave di prova generati con `cryptography`, `run_http` in un thread,
      `GET /health` in HTTPS dà `200`;
    - 14-C30: `config.access_log is False` e nessuna riga `uvicorn.access`.
  - `test_mcp_http_auth.py`, 14-C40: login, errore di autenticazione e rinnovo in rete con zero
    chiamate alla sonda del browser; il modulo del server non importa `webbrowser`.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `http_server.py`: `run_http()` con `uvicorn.Server(Config(app, host, port,
     access_log=False, log_config=None, ssl_certfile, ssl_keyfile))`.
  3. `mcp_server/__init__.py`: `serve(transport=…, http=…)` segue il flusso d'avvio del piano. I
     rifiuti legati al profilo e alle scritture arrivano prima di aprire la porta, e il logging
     è configurato senza audit dei body.
  4. Controlli bloccanti. Commit: `feat(mcp): avvio del server di rete con uvicorn e TLS
     (14-T13)`.

### [x] T14 – CLI: `mcp serve --transport http`

- Criteri: 14-C03 (`mcp serve`), 14-C04, 14-C05, 14-C06, 14-C09, 14-C14 (opzioni)
- Dipende da: T13
- Test: `test_cli_mcp.py`:
  - 14-C04: le 12 opzioni di rete con `--transport stdio` danno codice `2` senza chiamare
    `serve`;
  - 14-C05, 14-C06, 14-C09: codice `2` e messaggio su stderr;
  - 14-C03: extra mancante con `--transport http`;
  - 14-C14: nessuna opzione accetta il valore di un segreto (ispezione dei parametri del
    comando);
  - le opzioni date arrivano a `serve()` invariate e le assenti restano `None`, perché le
    variabili le legge la libreria.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `cli/mcp.py`: `--transport` e le opzioni di rete, l'errore d'uso con stdio, il passaggio a
     `serve()`, help aggiornato.
  3. Controlli bloccanti. Commit: `feat(cli): opzioni di rete di mcp serve (14-T14)`.

### [x] T15 – Ponte: token nel portachiavi e logout

- Criteri: 14-C37, 14-C39
- Dipende da: T02
- Test: `test_mcp_bridge.py::TestStore`:
  - `KeychainTokenStore` scrive, legge e cancella le collezioni dell'`OAuth` in una sola voce
    `mcp-bridge:<URL normalizzato>`, con URL diversi su voci diverse;
  - la lunghezza della voce con token di dimensione realistica è misurata contro il limite di
    2560 byte di Windows (rischio del piano);
  - 14-C39: `logout_bridge(url)` con la voce presente la elimina senza rete; senza voce dà la
    nota;
  - 14-C37: con `open_keychain()` che solleva, `bridge()` esce con `2`, lo stdout è vuoto e nessun
    file nuovo compare nelle cartelle utente (`HOME` in `tmp_path`).
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/bridge.py`: `KeychainTokenStore` (un `AsyncKeyValue` sopra
     `pynteracta.keychain`), `bridge_entry(url)`, `logout_bridge()`. Il portachiavi è aperto
     prima di ogni altra cosa in `run_bridge()`. Se la voce supera il limite, dividerla come dice
     il piano.
  3. `mcp_server/__init__.py`: `bridge()` e `bridge_logout()` pubbliche, con l'import protetto
     dall'extra.
  4. Controlli bloccanti. Commit: `feat(mcp): token del ponte nel portachiavi e logout (14-T15)`.

### [x] T16 – Ponte: inoltro, login nel browser ed errori

- Criteri: 14-C35, 14-C38, 14-C41 (funzioni del ponte)
- Dipende da: T08, T15
- Test: `test_mcp_bridge.py`, con il proxy del ponte collegato al server ASGI di T08 e la sonda
  del browser che fa il login headless:
  - 14-C35: primo avvio con un'invocazione del browser e la voce scritta; secondo avvio senza
    browser; rinnovo rifiutato con il browser di nuovo;
  - 14-C38: porta chiusa ("not reachable"), `error=access_denied` ("cancelled"), timeout di 1 s
    ("did not complete"), voce mai scritta;
  - 14-C41: `mcp_server.bridge()` e `bridge_logout()` hanno gli stessi effetti.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `bridge.py`: `run_bridge(url, login_timeout)` con
     `OAuth(token_storage=…, callback_timeout=login_timeout, scopes=["openid", "email"])` e
     `create_proxy(LockedClient(...))` (in questo task ancora senza lock), più
     `BridgeErrorMiddleware` per i messaggi leggibili.
  3. Logging su stderr e impostazioni di fastmcp forzate prima di `run(transport="stdio")`.
  4. Controlli bloccanti. Commit: `feat(mcp): ponte stdio verso il server di rete (14-T16)`.

### [x] T17 – Ponte: un solo login con due processi

- Criteri: 14-C36
- Dipende da: T13, T16
- Test: `test_mcp_bridge.py::TestTwoBridges`:
  - due processi (`multiprocessing` `spawn`) verso un uvicorn locale del server di test, con un
    portachiavi finto su file condiviso, solo nel test;
  - la sonda del browser conta su file e fa il login headless;
  - risultato atteso: un'invocazione del browser e due chiamate riuscite.
- Passi:
  1. Scrivere il test e vederlo rosso: due invocazioni del browser.
  2. `bridge.py`: `LockedClient.__aenter__` con `filelock.FileLock` in
     `user_cache_dir("pynteracta")/mcp-bridge/<sha256(URL)[:16]>.lock`, timeout
     `login_timeout`. Il file contiene solo ciò che scrive filelock.
  3. Controlli bloccanti. Commit: `feat(mcp): lock tra processi del ponte per un solo login
     (14-T17)`.

### [x] T18 – CLI `mcp bridge` e protocollo su processo reale

- Criteri: 14-C03 (`mcp bridge`), 14-C34
- Dipende da: T17
- Test:
  - `test_cli_mcp.py`:
    - `mcp bridge --url`, `--login-timeout` e `--logout` chiamano le funzioni della libreria;
    - 14-C03: extra mancante per `mcp bridge` e `mcp bridge --logout`;
    - portachiavi non disponibile dà `2`.
  - `test_mcp_bridge_stdio.py` con `tests/unit/bridge_launcher.py`, 14-C34: ponte come
    sottoprocesso verso un uvicorn locale, con token già nel portachiavi in memoria del
    lanciatore. Dopo `initialize`, `tools/list` e `tools/call get_current_identity`, ogni riga di
    stdout è JSON-RPC valido, i log sono su stderr e l'elenco coincide con quello del server.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `cli/mcp.py`: comando `bridge` con `--url`, `--login-timeout` e `--logout`; codice `2` su
     `ImportError` e `ConfigurationError`; help del gruppo "MCP server and bridge commands.".
  3. Controlli bloccanti. Commit: `feat(cli): comando mcp bridge (14-T18)`.

### [x] T19 – Documentazione pubblica

- Criteri: nessuno. Si verifica con `uv run mkdocs build --strict`, `uv run pre-commit run
  --all-files` e `test_docs_snippets.py`.
- Dipende da: T14, T18
- Passi:
  1. `docs/guides/mcp-network-server.md`, per chi gestisce il server:
     - client OAuth "Web" e URI di reindirizzamento;
     - nome host con dominio pubblico nel DNS interno;
     - TLS nel server o reverse proxy, con l'inoltro di `Host`;
     - file dei segreti, con la chiave creata da `openssl rand` e `chmod 600`;
     - cartella dello stato, log e identificativo opaco;
     - riavvii e cambio della chiave;
     - sessioni e limiti;
     - esempio di unità systemd con `LoadCredential=`;
     - il server non è pensato per internet, e abilitarlo è una scelta dell'ente.
  2. `docs/guides/mcp-bridge.md`: Claude Code diretto (`claude mcp add --transport http`) e
     Claude Desktop con `pynteracta mcp bridge`, primo login, `--logout`, errori comuni.
     `docs/guides/mcp-server.md` resta la guida locale e rimanda alle due nuove.
  3. `docs/cli.md` (`mcp serve` e `mcp bridge`), `docs/configuration.md` (tabella `[mcp_server]`
     e variabili `PYNTERACTA_MCP_*`), `docs/authentication.md` (login tramite il server),
     `docs/api/mcp_server.md` (`serve`, `bridge`, `bridge_logout`), `mkdocs.yml`.
  4. `docs/index.md` e `README.md`: lo scope cambia, senza numeri di versione.
  5. Controlli bloccanti e di verifica aggiuntivi. Commit: `docs: guide del server MCP di rete e
     del ponte (14-T19)`.

### [x] T22 – Ponte: voce del portachiavi entro il limite di Windows

Aggiunto il 2026-12-01 dalla prova 3 di T20; si fa prima di riprendere la prova 3 e prima di T21.

- Criteri: 14-C35, 14-C39
- Dipende da: T15, T16
- Perché:
  - Gestione credenziali di Windows rifiuta le voci oltre 2560 byte, cioè 1280 caratteri in
    UTF-16. Verificato sulla postazione: 1200 caratteri scritti, 1300 rifiutati con
    `WinError 1783`.
  - La voce unica del ponte dopo un login misura circa 2660 caratteri: la scrittura dei token
    fallisce, il ponte lavora con i token in memoria e ogni avvio rifà il login.
  - Il test di T15 stimava la voce con token finti più corti e senza l'involucro di fastmcp.
- Test, in `test_mcp_bridge.py`:
  - `MemoryKeychain` accetta un limite facoltativo di caratteri per voce e oltre il limite
    rifiuta come Windows;
  - 14-C35: con il limite di 1280, il primo avvio fa il login e il secondo non apre il browser;
    nessuna voce supera 1280 caratteri;
  - 14-C35: la voce del formato precedente, un JSON unico, si legge ancora;
  - 14-C35: una parte mancante o con l'impronta sbagliata vale come voce assente: nuovo login,
    nessuna eccezione;
  - 14-C35: una scrittura più corta elimina le parti in più;
  - 14-C35: una scrittura rifiutata dal portachiavi dà un avviso sullo standard error senza
    valori, e il ponte continua con i token in memoria;
  - 14-C39: `logout_bridge()` elimina indice e parti, e anche la voce del formato precedente.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/bridge_client.py`:
     - il JSON del ponte si divide in parti di al più 1000 caratteri, nelle voci
       `mcp-bridge:<URL>#<n>`;
     - la voce `mcp-bridge:<URL>` diventa l'indice: formato, numero di parti, impronta SHA-256
       del JSON;
     - si scrivono prima le parti, poi l'indice, poi si eliminano le parti in più;
     - `logout_bridge()` elimina indice e parti;
     - una scrittura rifiutata dà l'avviso `mcp.bridge_keychain_write_failed` e non solleva.
  3. Piano, rischio "Limite di Windows": la divisione in due voci non basta, si annota la
     divisione in parti. Guida del ponte: i token stanno in voci legate all'URL.
  4. Controlli bloccanti. Commit: `fix(mcp): voce del portachiavi del ponte entro il limite di
     Windows (14-T22)`.

### [x] T23 – Verifica presso Google: cache e `503` quando Google non risponde

Aggiunto il 2026-12-01 dalle prove di T20 (prova 3): due verifiche su circa 230 sono andate
nel timeout di 10 s, fastmcp ha risposto `401` e il client ha riaperto il browser.

- Criteri: 14-C42, 14-C43
- Dipende da: T08, T12
- Test:
  - `test_mcp_http_auth.py`, 14-C42: contatori di
    `tokeninfo` e `userinfo` di `FakeGoogle` con due chiamate e lo stesso token; orologio della
    cache spostato oltre 300 s; token che scade prima;
  - 14-C43, parametrizzato su `ReadTimeout`, `ConnectError` e `tokeninfo` `503`: `503` con
    `Retry-After`, nessuno strumento, token assente da corpo e log; `tokeninfo` `400` → `401`;
  - 14-C43, ponte in processo verso il server con Google che non risponde: errore leggibile,
    sonda del browser mai chiamata.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/http_server.py`: `cache_ttl_seconds=300` a `GoogleProvider`; client `httpx2`
     della verifica con il trasporto che annota l'indisponibilità di Google (anche con il
     trasporto dei test).
  3. Middleware esterno (`access_log.py` o un modulo nuovo): annotazione per richiesta e
     `401` annotato → `503` con `Retry-After: 30`.
  4. Guida del server di rete: verifica ricordata 5 minuti, revoca entro 5 minuti, `503`.
  5. Controlli bloccanti. Commit: `fix(mcp): verifica presso Google con cache e 503 quando
     Google non risponde (14-T23)`.

### [x] T24 – Arresto entro 5 secondi con stream aperti

Aggiunto il 2026-12-01 dalle prove di T20 (riavvio della prova 3): lo stop aspettava gli stream
dei client e systemd ha ucciso il processo dopo 90 s.

- Criteri: 14-C44
- Dipende da: T13
- Test: `test_mcp_http_tls.py` (uvicorn vero), 14-C44: app ASGI di prova con risposta in
  streaming senza fine, una richiesta aperta, `should_exit`, fine del thread entro 5 s più la
  tolleranza.
- Passi:
  1. Scrivere il test e vederlo rosso.
  2. `make_uvicorn_server()`: `timeout_graceful_shutdown=5`.
  3. Guida del server di rete: lo stop dura al più 5 secondi.
  4. Controlli bloccanti. Commit: `fix(mcp): arresto del server di rete entro 5 secondi
     (14-T24)`.

### [x] T25 – Ponte: token riletti dal portachiavi e rinnovo sotto lock

Aggiunto il 2026-12-01 dalla revisione del codice: il server ruota il refresh token e ogni ponte
teneva i token in memoria, quindi con due ponti vivi il secondo riapriva il browser alla scadenza.

- Criteri: 14-C45, 14-C47 (parte del ponte)
- Dipende da: T16, T22
- Test, in `test_mcp_bridge.py`:
  - `FakeGoogle` con la durata dei token e il guasto del rinnovo configurabili;
  - 14-C45: due proxy del ponte tenuti in vita sullo stesso portachiavi, token di 2 secondi; dopo
    la scadenza chiamano uno dopo l'altro: una sola apertura del browser;
  - 14-C47: token scaduti e rinnovo che fallisce sul server (`5xx`): errore leggibile, nessuna
    nuova apertura del browser, token ancora nel portachiavi; tolto il guasto la chiamata riesce.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/bridge_client.py`: un solo `FileLock` per URL nel processo; `BridgeOAuth` che
     con il token mancante o scaduto prende il lock e riparte dai token del portachiavi, e che
     a un `5xx` del rinnovo solleva un errore del ponte senza cancellare i token; messaggio in
     `describe_failure`.
  3. Guida del ponte (riga degli errori) e PRD (RF-029a, RF-029b).
  4. Controlli bloccanti. Commit: `fix(mcp): il ponte rilegge i token e rinnova sotto lock
     (14-T25)`.

### [x] T26 – Server: proxy dell'ambiente nella verifica e `503` al rinnovo

Aggiunto il 2026-12-01 dalla revisione del codice: il trasporto esplicito di T23 ignorava
`HTTPS_PROXY` e non vedeva un timeout nella lettura del corpo; un guasto di Google al rinnovo
dava `500`.

- Criteri: 14-C43 (timeout nella lettura), 14-C46, 14-C47 (parte del server)
- Dipende da: T23
- Test, in `test_mcp_http_auth.py`:
  - 14-C46: con `HTTPS_PROXY` il client della verifica non usa il trasporto diretto;
  - 14-C43: nuovo caso, timeout mentre si legge la risposta di `tokeninfo` → `503`;
  - 14-C47: rinnovo con Google in timeout, connessione chiusa o `503` → `503`, `Retry-After`,
    `temporarily_unavailable`, nessun token in corpo e log; poi lo stesso refresh token → `200`.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `mcp_server/google_check.py`: client della verifica che annota in `send()`, al posto del
     trasporto; seconda annotazione per il rinnovo; il middleware trasforma il `400` annotato
     di `/token` in `503` con il corpo OAuth.
  3. `mcp_server/http_server.py`: il provider usa il client nuovo senza trasporto esplicito e
     in `exchange_refresh_token` annota errori di rete e `5xx` di Google.
  4. Guida del server di rete e PRD (RF-028c).
  5. Controlli bloccanti. Commit: `fix(mcp): proxy dell'ambiente nella verifica e 503 al rinnovo
     (14-T26)`.

### [x] T27 – Server: le chiamate in attesa di una persona fuori dal pool di thread

Aggiunto il 2026-12-01 dalla revisione del codice: ogni chiamata in attesa della stessa persona
teneva un thread, e 40 chiamate in coda fermavano le altre persone.

- Criteri: 14-C48
- Dipende da: T04, T11
- Test: `test_mcp_http_sessions.py`, 14-C48: pool di thread a 2, una chiamata di A ferma su
  Interacta e tre in coda; una chiamata di B si completa; poi tutte quelle di A riescono, una
  alla volta, e il registro delle code è vuoto.
- Passi:
  1. Scrivere il test e vederlo rosso.
  2. `mcp_server/rate_limit.py`: `PersonQueueMiddleware`, un lock asincrono per `sub` con il
     conto di chi aspetta, tolto quando nessuno lo usa.
  3. `mcp_server/http_server.py`: registrato dopo il limite di frequenza.
  4. PRD (RF-028d) e `CLAUDE.md` (mappa dei moduli).
  5. Controlli bloccanti. Commit: `fix(mcp): chiamate in attesa di una persona fuori dal pool di
     thread (14-T27)`.

### [x] T28 – Cinque correzioni minori della revisione del codice

Aggiunto il 2026-12-01 dalla revisione del codice (risultati minori 6–10).

- Criteri: 14-C49, 14-C50, 14-C51, 14-C52, 14-C53
- Dipende da: T06, T12, T16, T04
- Test:
  - `test_mcp_http_startup.py`, 14-C49: certificato TLS mancante, file segreto illeggibile;
  - `test_mcp_server_startup.py`, 14-C50: numeri, testi e messaggio non formattabile nei log di
    terze parti;
  - `test_mcp_bridge.py`, 14-C51: lock tenuto da un altro `FileLock`, `login_timeout` breve;
  - `test_mcp_http_sessions.py`, 14-C52: `close()` che solleva;
  - `test_mcp_http_startup.py`, 14-C53: booleani, decimali, `nan`, `inf`; `8765.0` accettato.
- Passi:
  1. Scrivere i test e vederli rossi.
  2. `http_settings.py` (14-C49, 14-C53), `server.py` (14-C50), `bridge_client.py` (14-C51),
     `sources.py` (14-C52).
  3. Guida del server di rete (avvio e log) e PRD (RF-028a).
  4. Controlli bloccanti. Commit: `fix(mcp): cinque correzioni minori della revisione del
     codice (14-T28)`.

### [x] T29 – Server MCP: esito sconosciuto per una risposta illeggibile a una scrittura

Aggiunto il 2026-12-01 dalla revisione di sicurezza della spec 11.

- Criteri: 14-C54
- Dipende da: nessuno
- Test: `test_mcp_server_write.py`, 14-C54, parametrizzato sui tre strumenti e su corpo non
  JSON e lista.
- Passi:
  1. Scrivere il test e vederlo rosso.
  2. `mcp_server/errors.py`: `unknown_outcome_error()` con un messaggio fisso;
     `mcp_server/server.py`: in `session()` un'eccezione inattesa dopo `begin()` la usa.
  3. PRD (RF-027c).
  4. Controlli bloccanti. Commit: `fix(mcp): esito sconosciuto per una risposta illeggibile a
     una scrittura (14-T29)`.

### [x] T30 – `auth logout`: sessione non dichiarata rimossa se il portachiavi non si legge

Aggiunto il 2026-12-01 dalla revisione di sicurezza delle spec 12 e 13 (comportamento della
spec 10).

- Criteri: 14-C55
- Dipende da: nessuno
- Test: `test_cli_auth.py`, 14-C55, portachiavi che solleva in lettura o in eliminazione, con
  e senza `--revoke`.
- Passi:
  1. Scrivere il test e vederlo rosso.
  2. `cli/auth.py`: ramo `ConfigurationError` prima del ramo della revoca fallita.
  3. Controlli bloccanti. Commit: `fix(cli): auth logout non dichiara rimossa una sessione che
     il portachiavi non ha letto (14-T30)`.

### [x] T20 – Prove sul campo (manuale)

- Criteri: verifica manuale della spec (nessun criterio automatico)
- Chi: maintainer
- Cosa fare: sul branch, `uv sync --extra mcp`, client OAuth "Web" dell'ente con il redirect
  `<URL pubblico>/auth/callback`, server avviato secondo la guida. Gli esiti vanno in
  `specs/bozze/verifiche-spec-14.md`. Le prove 1–3 sono bloccanti.
  1. **Rinnovo dopo la scadenza dell'ora**: con Claude Code collegato, una chiamata dopo più di
     un'ora dal login riesce senza nuovo login.
  2. **Due persone insieme, una delle quali utente ordinario**: `get_current_identity` e
     `list_communities` mostrano a ciascuna i propri dati. Il log del server ha due
     identificativi opachi e nessuna email.
  3. **Nome DNS interno con certificato**: login completato da Claude Code e dal ponte in Claude
     Desktop. Dopo un riavvio del server nessuno rifà il login.
  4. **Connettore `https` diretto di Claude Desktop** (informativa): dice se il ponte è
     necessario o solo comodo. L'esito decide il testo della guida, da correggere in T21 se
     serve.
- Esito (2026-12-01, dettagli in `specs/bozze/verifiche-spec-14.md`):
  - prova 1, rinnovo dopo l'ora: riuscita;
  - prova 2, due persone, una ordinaria: riuscita, nessun dato personale nel log;
  - prova 3, nome DNS con certificato, Claude Code e Claude Desktop: riuscita dopo T22 (voce del
    portachiavi oltre il limite di Windows), T23 (timeout della verifica presso Google trattato
    come `401`) e T24 (arresto bloccato dagli stream aperti), emersi durante la prova;
  - prova 4, connettore diretto di Claude Desktop: non funziona, il ponte è necessario; la
    guida del ponte resta com'è.

### [x] T21 – Chiusura: `CLAUDE.md`, PRD e guida

- Criteri: nessuno. Si verifica con la rilettura del maintainer e con la verifica.
- Dipende da: T19, T20
- Passi:
  1. PRD, requisiti nuovi della spec: RF-028a…g, RF-029a e RF-029b, RNF-014a e RNF-014b.
  2. PRD, precisazioni:
     - RF-027 (due trasporti), RF-027b, RF-027d (`rate_limited`, suggerimenti per trasporto),
       RF-027e;
     - RNF-001, RNF-012 e RNF-013b realizzati;
     - §1, §5 e §7 senza "da realizzare" per il server di rete e il ponte; RF-026g (`filelock`
       nell'extra `mcp`);
     - "Storia del documento".
  3. `CLAUDE.md`:
     - mappa dei moduli (`mcp_server/` con rete e ponte, `cli/mcp.py`);
     - "Stack" (trasporto di rete e ponte nell'extra `mcp`, `filelock`);
     - introduzione: il server di rete in sola lettura e il ponte sono realizzati.
  4. Guida del ponte allineata all'esito della prova 4 di T20.
  5. Controlli bloccanti e di verifica aggiuntivi. Commit: `docs: chiusura della spec 14, PRD e
     CLAUDE.md (14-T21)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 14-C01 | T05, T13 |
| 14-C02 | T08 |
| 14-C03 | T14, T18 |
| 14-C04 | T14 |
| 14-C05 | T13, T14 |
| 14-C06 | T13, T14 |
| 14-C07 | T13 |
| 14-C08 | T06 |
| 14-C09 | T06, T14 |
| 14-C10 | T06 |
| 14-C11 | T06 |
| 14-C12 | T06, T13 |
| 14-C13 | T06 |
| 14-C14 | T06, T14 |
| 14-C15 | T08 |
| 14-C16 | T08 |
| 14-C17 | T09 |
| 14-C18 | T09 |
| 14-C19 | T09 |
| 14-C20 | T05, T09 |
| 14-C21 | T04 |
| 14-C22 | T11 |
| 14-C23 | T05, T09 |
| 14-C24 | T09 |
| 14-C25 | T08 |
| 14-C26 | T08 |
| 14-C27 | T10 |
| 14-C28 | T10 |
| 14-C29 | T07, T10 |
| 14-C30 | T12, T13 |
| 14-C31 | T12 |
| 14-C32 | T07, T12 |
| 14-C33 | T08 |
| 14-C34 | T18 |
| 14-C35 | T16, T22 |
| 14-C36 | T17 |
| 14-C37 | T15 |
| 14-C38 | T16 |
| 14-C39 | T15, T22 |
| 14-C40 | T13 |
| 14-C41 | T13, T16 |
| 14-C42 | T23 |
| 14-C43 | T23, T26 |
| 14-C44 | T24 |
| 14-C45 | T25 |
| 14-C46 | T26 |
| 14-C47 | T25, T26 |
| 14-C48 | T27 |
| 14-C49 | T28 |
| 14-C50 | T28 |
| 14-C51 | T28 |
| 14-C52 | T28 |
| 14-C53 | T28 |
| 14-C54 | T29 |
| 14-C55 | T30 |
