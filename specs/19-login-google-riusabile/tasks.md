# Task 19 – Login Google riusabile da altri pacchetti

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: un test nuovo si scrive prima del codice e fallisce per il motivo giusto; i test
di caratterizzazione (T01, T02) nascono verdi sul codice di oggi e restano verdi fino alla fine.
Ogni test porta `# criterio: 19-Cmm` sulla riga sopra. Si committa con i cinque controlli
bloccanti verdi e la copertura ≥ 85 %, totale e per file toccato. Messaggi Conventional Commits
in italiano, con l'id del task: `feat(auth):` per i task che aggiungono interfaccia pubblica
(la spec esce come minor), `refactor(auth):` per T11, `test:` per i task di soli test, `docs:`
per i soli documenti. Nessun test marcato `10-C*`, `12-C*` o `13-C*` cambia nelle asserzioni
(19-C31): l'unica modifica ammessa è `hints=` in due chiamate di `test_google_oauth.py` (T05).

## Elenco

### [x] T01 – Caratterizzazione del login di `pynteracta`

- Criteri: 19-C21, 19-C26; prepara 19-C25 e 19-C31
- Dipende da: nessuno
- Test: `tests/unit/test_google_login.py`, quattro classi nuove: `TestMessagesUnchanged`
  (uguaglianza esatta dei messaggi di `invalid_grant` e `invalid_client` al rinnovo dal client,
  sessione assente, `keyring` assente, backend rifiutato); `TestPublicSignaturesUnchanged`
  (firme di `login`, `status`, `logout`, `session_token_provider` e campi dei risultati contro
  valori scritti nel test); `TestKeychainEntriesUnchanged` (dopo `login()`: servizio
  `pynteracta`, voci `google-session:<chiave>` e `google-client-secret:<id>` con i nomi per
  esteso, chiavi del JSON della sessione); `TestLogEventsUnchanged` (nome e campi di
  `google.login_ok`, `google.token_refreshed`, `google.session_removed`, senza il nome del
  logger)
- Passi:
  1. scrivere le quattro classi sul codice di oggi: verdi senza modifiche a `src/`;
  2. se un messaggio o un nome di voce non è quello atteso dal piano, fermarsi e dirlo al
     maintainer prima di proseguire;
  3. commit `test: …` (19-T01).

### [x] T02 – Caratterizzazione di CLI e dipendenze

- Criteri: 19-C19, 19-C29
- Dipende da: nessuno
- Test: `tests/unit/test_cli_auth.py::test_auth_options_unchanged` (nomi delle opzioni di
  `auth login`, `auth status`, `auth logout` contro un elenco scritto nel test);
  `tests/unit/test_tooling_config.py::test_dependency_names_unchanged` (nomi dei pacchetti
  nelle dipendenze di base e in ogni extra, senza i vincoli di versione)
- Passi:
  1. scrivere i due test, verdi sul codice di oggi;
  2. commit `test: …` (19-T02).

### [x] T03 – Portachiavi con il servizio di chi chiama

- Criteri: 19-C09, 19-C10 (portachiavi), 19-C20 (portachiavi), 19-C28 (apertura senza
  `keyring`), 19-C07 (voci separate per servizio, a livello di `Keychain`)
- Dipende da: T01
- Test: `tests/unit/test_keychain.py`: due `Keychain` di servizi diversi sullo stesso backend
  non vedono l'uno le voci dell'altro; `open_service_keychain` con backend `fail`, `null`, su
  file e concatenato → `ConfigurationError`, nessun file scritto; servizio vuoto senza
  importare `keyring`; voce vuota senza chiamare il backend; messaggi con e senza
  suggerimenti; sottoprocesso senza `keyring` con il suggerimento di chi chiama
- Passi:
  1. `google_fakes.py`: `MemoryKeychain.for_service(service)` ed `entries_of(service)`;
     `conftest.py`: fixture `service_keychains`;
  2. scrivere i test, rossi;
  3. `keychain.py`: `Keychain(backend, service=SERVICE)` con la proprietà `service` e il
     rifiuto della voce vuota; `open_service_keychain(service, *, install_hint,
     unavailable_hint)`; `open_keychain()` che la chiama con servizio e suggerimenti di
     `pynteracta`; `__all__`;
  4. controllare che `TestMessagesUnchanged` (T01) e i test `10-C05`, `10-C06` restino verdi;
  5. commit `feat(auth): …` (19-T03).

### [x] T04 – Scope come parametro dell'indirizzo di consenso

- Criteri: 19-C01, 19-C02 (`build_auth_url`)
- Dipende da: nessuno
- Test: `tests/unit/test_google_oauth.py::TestBuildAuthUrl`: più scope nell'ordine dato e
  nessun altro; senza `scopes` il solo `email`; altri parametri uguali al test di 10-C01;
  elenco vuoto, scope vuoto, scope con spazio e stringa nuda → `ConfigurationError`
- Passi:
  1. scrivere i test, rossi;
  2. `google_oauth.py`: `DEFAULT_SCOPES`, `_check_scopes`, parametro `scopes` di
     `build_auth_url`; `SCOPE` resta;
  3. commit `feat(auth): …` (19-T04).

### [x] T05 – Suggerimenti di chi chiama e risposta del token endpoint

- Criteri: 19-C20 (`invalid_grant`, `invalid_client`), 19-C04 (scope concessi e durata),
  19-C05 (`GoogleTokens`)
- Dipende da: T01
- Test: `tests/unit/test_google_oauth.py`: `exchange_code`, `refresh_access_token` e `revoke`
  con `LoginHints` di prova (il messaggio contiene il suggerimento e nessuna stringa di
  `pynteracta`) e senza (nessun comando, punto finale); `GoogleTokens.scope` ed `expires_in`
  dalla risposta, `None` se assenti o non validi; `repr` senza segreti
- Passi:
  1. scrivere i test, rossi;
  2. `google_oauth.py`: `LoginHints`; parametro `hints` di `exchange_code`,
     `refresh_access_token`, `revoke` e composizione dei messaggi in
     `_raise_for_google_error`; `scope` ed `expires_in` in `GoogleTokens` e `_tokens`;
  3. `google_login.py`: `_HINTS` con i due suggerimenti di `pynteracta`, passato alle tre
     chiamate di base, così i messaggi restano quelli di oggi;
  4. `test_google_oauth.py`: `hints=` nelle due chiamate dei test di 10-C20 e 10-C21 che si
     aspettano i comandi di `pynteracta`; asserzioni invariate;
  5. `TestMessagesUnchanged` (T01) verde; commit `feat(auth): …` (19-T05).

### [x] T06 – Lettura dell'indirizzo di ritorno incollato

- Criteri: 19-C16, 19-C17, 19-C18
- Dipende da: nessuno
- Test: `tests/unit/test_google_oauth.py::TestReadRedirectUrl`: codice restituito con `state`
  giusto; casi parametrizzati di rifiuto (`state` diverso o assente, `error`, `code` assente,
  testo libero, solo il codice, schema, host, porta e percorso diversi) senza richieste;
  messaggio, `__cause__`, `__context__` e log senza indirizzo, codice e `state`; spazi e a capo
  ignorati; `loopback_redirect_uri()` tra 49152 e 65535, e con la porta indicata
- Passi:
  1. `google_fakes.py`: `pasted_redirect(...)`; scrivere i test, rossi;
  2. `google_oauth.py`: estrarre `_outcome_from_query` e `_code_from_outcome` da
     `_Handler.do_GET` e da `LoopbackReceiver.wait`, senza cambiarne gli esiti (test di
     10-C08, 10-C09, 10-C10 e 10-C36 verdi);
  3. `loopback_redirect_uri(port=None)` e `read_redirect_url(url, *, redirect_uri, state)`,
     con gli errori sollevati fuori dai blocchi `except`;
  4. commit `feat(auth): …` (19-T06).

### [x] T07 – Trasporto per gli endpoint di Google

- Criteri: 19-C22
- Dipende da: nessuno
- Test: `tests/unit/test_google_oauth.py::TestGoogleTransport`: `User-Agent` indicato da chi
  chiama su token, userinfo e revoca; senza, quello predefinito; `Authorization` solo su
  userinfo, con il token Google; il risultato si chiude con `with`
- Passi:
  1. scrivere i test, rossi;
  2. `google_oauth.py`: `GOOGLE_OAUTH_BASE` (spostata) e `google_transport(...)`;
  3. `google_login.py`: reimporta `GOOGLE_OAUTH_BASE` e costruisce i due trasporti con
     `google_transport`; `client.py`: lo stesso per il trasporto dedicato a Google;
  4. commit `feat(auth): …` (19-T07).

### [x] T08 – Flusso generico di login

- Criteri: 19-C02 (`sign_in`, `begin_manual_sign_in`), 19-C03, 19-C04 (email), 19-C05
  (`GoogleSignIn`, `ManualSignIn`), 19-C06, 19-C15
- Dipende da: T04, T05, T06, T07
- Test: `tests/unit/test_google_session.py` (nuovo): `sign_in` con `FakeBrowser` e Google
  simulato (cinque campi, portachiavi e `config.toml` mai toccati, nessuna richiesta a
  Interacta); email assente; scope non validi prima di browser, socket e rete; consenso
  negato, `state` diverso, timeout, risposta senza refresh token, errore di rete;
  `begin_manual_sign_in` → `read_redirect_url` → `complete_sign_in` con gli stessi campi e
  senza socket in ascolto; trasporto chiuso dopo un timeout del consenso; `repr` senza segreti
- Passi:
  1. `google_fakes.py`: `token_response(..., scope=…, expires_in=…)`; scrivere i test, rossi;
  2. `google_session.py` (nuovo): `GoogleSignIn`, `_open_auth_url` (spostata da
     `google_login`, che la reimporta), `complete_sign_in`, `sign_in`;
  3. `ManualSignIn` e `begin_manual_sign_in`;
  4. commit `feat(auth): …` (19-T08).

### [x] T09 – Sessione e client secret nel portachiavi di chi chiama

- Criteri: 19-C07, 19-C08, 19-C10 (funzioni della sessione), 19-C11, 19-C12, 19-C13, 19-C14,
  19-C20 (sessione assente), 19-C05 (`GoogleSession`, `SessionStatus`)
- Dipende da: T03, T05, T07, T08
- Test: `tests/unit/test_google_session.py`: sessione e secret visibili solo nel proprio
  servizio, anche rispetto a `pynteracta`; `session_status` nei cinque casi, senza rete e
  senza segreti; `renew_session` (una richiesta, scope e durata, refresh token nuovo salvato
  con email e data invariate, errori e voce intatta); `delete_session` e `revoke_session`
  (revoca fallita: voce eliminata ed errore rilanciato; sessione assente: nessuna richiesta);
  voce vuota rifiutata; messaggio di sessione assente con e senza suggerimento
- Passi:
  1. scrivere i test, rossi;
  2. `google_session.py`: `GoogleSession`, `save_session`, `read_session`, `delete_session`;
  3. `SessionStatus`, `KEYCHAIN_AVAILABLE`, `session_status`;
  4. `save_client_secret`, `read_client_secret`, `delete_client_secret`; `renew_session` e
     `revoke_session`;
  5. commit `feat(auth): …` (19-T09).

### [x] T10 – Segreti ed email fuori da log, audit e hook

- Criteri: 19-C23, 19-C24
- Dipende da: T08, T09
- Test: `tests/unit/test_google_session.py::TestNoSecretsLeak`: trasporto con audit, corpi e
  un hook che registra tutto; flusso generico, login senza browser, rinnovo, revoca ed errori
  di Google; i valori sentinella di refresh token, codice, verificatore, client secret, access
  token e indirizzo incollato non compaiono in log, audit, hook né eccezioni; le chiamate a
  Google hanno metodo, URL e stato e corpo assente; l'email non compare nei log applicativi di
  nessuna funzione di `google_session`
- Passi:
  1. scrivere i test;
  2. se un test è rosso, correggere il codice di T05–T09 nello stesso commit e dirlo nel
     messaggio;
  3. commit `test: …` (19-T10), oppure `fix(auth): …` se è servita una correzione.

### [x] T11 – `google_login` si appoggia a `google_session`

- Criteri: 19-C25, 19-C31
- Dipende da: T01, T08, T09
- Test: `tests/unit/test_google_login.py`: una voce scritta nel backend in memoria con
  servizio e nome per esteso, senza le funzioni del codice, è usata da
  `InteractaClient(profile_name=…)` per rinnovare e scambiare senza browser (19-C25); i test
  di T01 e tutti i test marcati `10-C*`, `12-C*`, `13-C*` restano verdi senza modifiche
- Passi:
  1. scrivere il test di 19-C25, verde già sul codice di oggi (caratterizzazione);
  2. `login()`: `google_session.sign_in` con `_HINTS`, poi la convalida su Interacta, poi
     `save_session`; ordine delle scritture, ripristino e pulizia della cache invariati;
  3. `status()` e `logout()` su `read_session`, `revoke_session`, `delete_session`;
     `GoogleSessionTokenProvider.__call__` con il proprio controllo e `renew_session`;
     `_Session` e `_read_session` come alias;
  4. eseguire i test marcati delle spec 10, 12 e 13 e leggere `git diff main -- tests/` sui
     loro file: nessuna asserzione modificata;
  5. commit `refactor(auth): …` (19-T11).

### [x] T12 – Interfaccia pubblica dichiarata e fotografata

- Criteri: 19-C27, 19-C28 (importazione dei moduli)
- Dipende da: T03, T04, T05, T06, T07, T08, T09
- Test: `tests/unit/test_public_login_api.py` (nuovo): ogni nome di `__all__` dei tre moduli è
  importabile; firme, campi delle dataclass e metodi pubblici confrontati con lo snapshot
  `syrupy`; l'insieme dei nomi coincide con i `members` di `docs/api/google_session.md`;
  `tests/unit/test_keychain.py`: il sottoprocesso senza `keyring` importa anche
  `google_oauth` e `google_session`
- Passi:
  1. scrivere i test, rossi;
  2. `__all__` in `google_oauth.py` e `google_session.py` (quello di `keychain.py` è di T03);
  3. `docs/api/google_session.md` con i tre moduli e i membri elencati, e la nota che
     `HttpTransport` è un oggetto da passare e chiudere; voce in `mkdocs.yml`;
  4. generare lo snapshot e rileggerlo; `uv run mkdocs build --strict`;
  5. commit `feat(auth): …` (19-T12).

### [x] T13 – Documentazione per chi usa il login da un altro pacchetto

- Criteri: 19-C30
- Dipende da: T12
- Test: `tests/unit/test_docs_snippets.py::test_reusable_google_login_pages` (sezione di
  `docs/authentication.md` con l'avvertenza sulla revoca, riga in `README.md` e in
  `docs/index.md`, nessun numero di versione, rimando alla pagina di riferimento); il
  controllo degli snippet esistente sugli esempi nuovi; `uv run mkdocs build --strict`
- Passi:
  1. scrivere il test, rosso;
  2. `docs/authentication.md`: sezione "Using the Google login from another package" (scope,
     servizio e voce propri, login dal browser e incollando l'indirizzo, convalida prima del
     salvataggio, suggerimenti, revoca), con valori di esempio finti;
  3. una riga in `README.md` e in `docs/index.md`;
  4. commit `docs: …` (19-T13).

### [x] T14 – Prova sul client dell'ente (manuale)

- Criteri: verifica manuale 1, 2 e 3 della spec
- Chi: maintainer, su macOS, con il client "Desktop" dell'ente
- Cosa fare:
  1. `pynteracta auth login --google`, `auth status`, un comando di lettura: tutto come prima;
  2. da uno script di prova fuori dal repository: `sign_in` con `email` più un altro scope,
     `save_session` in un servizio e in una voce propri, `renew_session`; poi `pynteracta auth
     status --check`, che deve riuscire con la sessione di `pynteracta`;
  3. dallo stesso script: `begin_manual_sign_in`, apertura dell'indirizzo in un browser,
     indirizzo di ritorno incollato, `read_redirect_url` e `complete_sign_in`;
  4. eliminare la sessione di prova (`delete_session`) senza revocarla, per non far decadere
     quella di `pynteracta`.
- Esito: 2026-12-09, maintainer, macOS (Portachiavi), tenant dell'ente, client "Desktop"
  dell'ente, codice del branch al commit `f8eb410` eseguito con `uv run`. Sulla postazione
  c'è anche la versione precedente installata come strumento (`pynteracta` senza `uv run`):
  un primo giro della prova 1 fatto con quella non conta, ma ha lasciato una sessione salvata
  dalla versione precedente, usata al punto (1).
  - (1) `auth status --check` legge e rinnova la sessione salvata dalla versione precedente,
    senza nuovo login: `google.token_refreshed` arriva dal logger `pynteracta.google_session`
    con la stessa voce di portachiavi, `check ok`. `users me` riuscito con il token in cache.
    `auth login --google` riuscito: stesse quattro chiamate nello stesso ordine della versione
    precedente (token, userinfo, scambio su Interacta, utente corrente), `google.login_ok`,
    gli stessi due messaggi finali, client secret letto dal portachiavi senza richiesta.
    `auth status` con sessione, account, data del nuovo login e secret salvato, senza
    richieste di rete.
  - (2) Script di prova non versionato, solo interfaccia pubblica: `sign_in` con `email` e
    `https://www.googleapis.com/auth/bigquery.readonly` riuscito, refresh token e access token
    presenti, durata dichiarata 3599 s, entrambi gli scope concessi; `repr` del risultato con
    i soli scope e durata. `save_session` e `save_client_secret` nel servizio
    `pynteracta-prova-spec19`, voce `sessione-di-prova`; `renew_session` riuscito senza
    browser; `session_status` senza rete dà sessione presente, e la stessa voce cercata nel
    servizio `pynteracta` non esiste. Poi `auth status --check` di `pynteracta`: rinnovo su
    Google e `check ok` con la sua sessione, data del login invariata.
  - (3) `begin_manual_sign_in`: indirizzo di consenso aperto nel browser, redirect verso una
    porta alta di `127.0.0.1` dove nessuno ascolta (errore di connessione nel browser, come
    previsto), indirizzo di ritorno incollato a un prompt che non lo mostra;
    `read_redirect_url` lo accetta e `complete_sign_in` restituisce token, account, scope e
    durata. Nulla è stato salvato.
  - (4) `delete_session` e `delete_client_secret` sulla voce di prova, senza revoca. Dopo,
    `auth status --check` di `pynteracta` con la cache del token in memoria, per forzare il
    rinnovo: `google.token_refreshed` e `check ok`. La sessione di `pynteracta` ha retto a
    due consensi successivi dello stesso account con lo stesso client.
  - Osservazioni. Google concede gli scope in forma propria: `email` come
    `https://www.googleapis.com/auth/userinfo.email`, più `openid` non chiesto, e in un ordine
    diverso tra login, rinnovo e login senza browser; chi controlla che bastino li confronta
    come insieme. Nei log comparsi durante le prove ci sono solo metodo, URL, stato e nome
    della voce del portachiavi: nessun token, codice, secret o email. La variante facoltativa
    della prova 3 con un indirizzo sbagliato non è stata fatta dal vero: è coperta dai test
    automatici.

### [x] T15 – Chiusura: PRD e `CLAUDE.md`

- Criteri: nessuno (requisiti nuovi della spec)
- Dipende da: T01–T14
- Test: nessuno; si verifica rileggendo le differenze e con `uv run mkdocs build --strict` e
  `uv run pre-commit run --all-files`
- Passi:
  1. `specs/prd.md`: RF-026h…RF-026k, RNF-012b e RNF-001d con id definitivi; RF-026f
     precisato; frase nel §1; riga "Portachiavi di sistema" del §5; storia del documento;
  2. `CLAUDE.md`: introduzione e mappa dei moduli (`keychain.py`, `google_oauth.py`,
     `google_login.py`, riga nuova `google_session.py`);
  3. `spec.md`: esiti di T14 nella sezione "Verifica manuale";
  4. commit `docs: …` (19-T15). `ROADMAP.md` e `PROGRESS.md` li aggiorna la verifica.

### [x] T16 – Correzioni della verifica: codice

- Criteri: 19-C10, 19-C14, 19-C16, 19-C17, 19-C21 (problemi P1, P3, P4, P5 e osservazione O2
  di [verifica.md](verifica.md); revisione della spec del 2026-12-09)
- Dipende da: T01–T15
- Test (scritti prima, rossi tranne l'ultimo):
  - `tests/unit/test_keychain.py`: `Keychain(backend, "")` solleva `ConfigurationError`
    (`Keychain service name is empty.`) senza alcuna chiamata al backend (19-C10);
  - `tests/unit/test_google_session.py`: `revoke_session` su una voce dal contenuto non
    leggibile non fa richieste a Google, elimina la voce e restituisce `False` (19-C14);
  - `tests/unit/test_google_oauth.py`: un `error` con un a capo finale nell'indirizzo
    incollato dà `Google sign-in failed: unknown_error.`, senza a capo nel messaggio (19-C16,
    19-C17); con `state` atteso vuoto, un indirizzo senza `state` o con `state` vuoto è
    rifiutato come "state mismatch", senza richieste (19-C16);
  - `tests/unit/test_google_login.py`: caratterizzazione, verde subito: quando la revoca del
    logout riceve `invalid_client` da Google il messaggio è quello di `main`, carattere per
    carattere (19-C21); si prova che diventa rosso togliendo `hints=` dalla revoca del logout.
- Passi:
  1. scrivere i test;
  2. `keychain.py`: il costruttore di `Keychain` controlla il nome del servizio;
  3. `google_session.py`: `revoke_session` elimina anche una voce illeggibile; docstring
     allineata;
  4. `google_oauth.py`: il filtro del codice d'errore confronta l'intera stringa, nei due
     punti in cui è usato; uno `state` atteso vuoto non corrisponde mai;
  5. controlli bloccanti verdi, fotografia dell'interfaccia invariata; commit
     `fix(auth): …` (19-T16).

### [ ] T17 – Correzioni della verifica: documenti

- Criteri: 19-C30 (problema P2 e osservazione O6 di [verifica.md](verifica.md); revisione della
  spec del 2026-12-09)
- Dipende da: T16
- Test: `tests/unit/test_docs_snippets.py::test_reusable_google_login_pages`, esteso e rosso
  prima delle modifiche: le due pagine dicono che le righe di log seguono la configurazione
  di structlog di chi chiama e che senza configurazione escono sullo standard output; la
  pagina di riferimento dice che il portachiavi si apre con `open_service_keychain`
- Passi:
  1. estendere il test;
  2. `docs/api/google_session.md` e la sezione "Using the Google login from another package"
     di `docs/authentication.md`: frase sullo standard output precisata, con l'indicazione di
     configurare i log (per esempio sullo standard error); nella pagina di riferimento,
     `open_service_keychain` come ingresso del portachiavi, perché un `Keychain` costruito a
     mano salta il controllo dei portachiavi accettati;
  3. docstring di `renew_session` e `delete_session`: il nome della voce compare nei log;
  4. `uv run mkdocs build --strict`, controlli bloccanti verdi; commit `docs: …` (19-T17).
     PRD e `CLAUDE.md` non cambiano.

Fuori da questi task, da portare tra i follow-up di `PROGRESS.md` alla chiusura: la catena
delle eccezioni di `TransportError` e di `Keychain` (osservazioni O1 e O7 della verifica), che
riguarda `transport.py` e ogni chiamata, non solo il login.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 19-C01 | T04 |
| 19-C02 | T04, T08 |
| 19-C03 | T08 |
| 19-C04 | T05, T08 |
| 19-C05 | T05, T08, T09 |
| 19-C06 | T08 |
| 19-C07 | T03, T09 |
| 19-C08 | T09 |
| 19-C09 | T03 |
| 19-C10 | T03, T09, T16 |
| 19-C11 | T09 |
| 19-C12 | T09 |
| 19-C13 | T09 |
| 19-C14 | T09, T16 |
| 19-C15 | T08 |
| 19-C16 | T06, T16 |
| 19-C17 | T06, T16 |
| 19-C18 | T06 |
| 19-C19 | T02 |
| 19-C20 | T03, T05, T09 |
| 19-C21 | T01, T16 |
| 19-C22 | T07 |
| 19-C23 | T10 |
| 19-C24 | T10 |
| 19-C25 | T01, T11 |
| 19-C26 | T01 |
| 19-C27 | T12 |
| 19-C28 | T03, T12 |
| 19-C29 | T02 |
| 19-C30 | T13, T17 |
| 19-C31 | T11 |
| Verifica manuale | T14 |
