# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## STOP — Workflow obbligatorio prima di ogni modifica

> **Non toccare alcun file finché non sei sul branch corretto.**

1. Crea e fai checkout del branch:
   - feature: `git checkout -b feature_<short_name>`
   - milestone: `git checkout -b m<n>_<short_name>`
   - bugfix: `git checkout -b bugfix_<short_name>`
2. Verifica: `git branch --show-current` — non deve essere `main`.
3. Solo allora modifica file o crea commit.

---

## What This Project Is

`pynteracta` is an unofficial Python 3.12+ library and CLI client for the Interacta™ REST API (`external_v2`). The library is synchronous-only (async client deferred, see `ROADMAP.md`). Current scope: service-account and Google OAuth2 auth (static token, or browser sign-in with the session in the system keychain and automatic renewal, spec 10), JWT lifecycle + caching, read access to auth/identity, users, posts, communities, catalogs, attachments, tasks, groups, hashtags and admin forms; the full write surface of [ADR 0001](specs/adr/0001-apertura-della-superficie-di-scrittura.md) (custom and event posts, comments and workflow, tasks, admin users/groups/catalogs/workspace, attachment upload), delivered by specs 02–08; the local stdio MCP server of [ADR 0002](specs/adr/0002-server-mcp-locale-e-login-google-integrato.md) (`pynteracta mcp serve`: curated read tools, never the admin area), delivered by spec 11; the network MCP server of [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md) (`pynteracta mcp serve --transport http`: the same tools over HTTP inside the organisation's network, personal Google identity per request through an OAuth proxy, encrypted state on file, opaque ids in the logs) and the local bridge `pynteracta mcp bridge` for Claude Desktop (tokens in the system keychain), delivered by spec 14; MCP writes switched on by group (`--enable-writes tasks,comments,posts,workflow`, `--enable-task-writes` = `tasks`) on stdio and on the network, with a community allowlist, a write limit (per process on stdio, per person on the network), a dry-run mode, field validation and Markdown text, delivered by spec 15: 13 read tools always on, never post deletion or the admin area; the defences of spec 18 ([ADR 0008](specs/adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md)): the write limit covers every group, tasks included, every write leaves an `mcp.write` trace line in the logs (ids only, opaque person id on the network), and the network server expires client registrations and deletes expired state files; the Google login reusable by other packages (spec 19): a declared public interface (`pynteracta.google_oauth`, `pynteracta.google_session`, `pynteracta.keychain`) for a generic sign-in without Interacta, with the caller's scopes, keychain service and entry, error hints and Google transport, and a sign-in without a browser on the same machine, library only. Optional extras: `yaml` and `parquet` for `--export` CLI support, `google` (`keyring`) for the browser sign-in, `mcp` (`fastmcp` + `keyring` + `filelock` + `mistune`) for the MCP server, network server and bridge.

Le scritture via MCP a gruppi di [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md)
(task, commenti, post e workflow, su stdio e in rete) sono realizzate dalla spec 15; il
server di rete e il ponte dalla spec 14. La ricerca di utenti e gruppi via MCP è ritirata da
[ADR 0005](specs/adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md): per un utente
ordinario Interacta non trova nessuno.

La fonte di verità sui requisiti è [`specs/prd.md`](specs/prd.md).

## Regole non negoziabili

Vincoli che nessuna spec può violare. Le violazioni note stanno nella linea di partenza
(`specs/00-partenza/partenza.md`, id `P-<mm>`).

- **Token e segreti mai nei log.** Il transport redige `Authorization`, i JWT e i campi
  `token|password|secret|privatekey|assertion|jwt` dei body prima che richieste e risposte
  raggiungano log, audit log e hook; nessuna credenziale compare in log applicativi, audit log o
  messaggi di eccezione. (Da "Architecture > `transport.py`" e dalla v0.9.3.) Vale anche per i
  segreti del login Google, sulle chiamate agli endpoint di Google: refresh token, authorization
  code, verificatore PKCE, id token e client secret. (Da
  [ADR 0002](specs/adr/0002-server-mcp-locale-e-login-google-integrato.md).) Vale anche per il
  server MCP di rete e per il ponte: i bearer token MCP sono redatti, e il log di accesso non
  registra la query delle richieste, che porta authorization code e `state`. (Da
  [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md).)
- **Cache del token con permessi stretti.** Su POSIX il file è `0o600` e la cartella `0o700`, e la
  cache si rifiuta di leggere se i permessi sono più larghi; la chiave di cache è per tenant; su
  Windows avviso una tantum e raccomandazione di `token_cache = "memory"`. (Da "Token cache
  security".)
- **Segreti di lunga durata solo nel portachiavi di sistema.** Il refresh token Google e il
  client secret OAuth stanno nel portachiavi (Portachiavi di macOS, Gestione credenziali di
  Windows): mai in `config.toml`, mai in un file in chiaro, mai come argomento di riga di
  comando. Se il portachiavi non è disponibile il login integrato fallisce con un messaggio
  chiaro, senza ripiegare in silenzio su un file. (Da
  [ADR 0002](specs/adr/0002-server-mcp-locale-e-login-google-integrato.md).) Vale per le
  postazioni: login integrato, server stdio e ponte. (Precisato da
  [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md).)
- **Segreti e log del server MCP di rete.** I refresh token Google delle persone e il client
  secret del client "Web" non stanno mai in chiaro su disco, mai nel repository né in
  `config.toml`, mai in un argomento di riga di comando, mai nei log; la tecnica (archivio
  cifrato o sola memoria) la fissa la spec del server di rete. In rete l'audit log con i body
  è vietato e le persone compaiono nei log con un identificativo opaco, mai con nome o email.
  L'identità è solo personale: un service account è rifiutato all'avvio, e il token di una
  persona non serve mai la richiesta di un'altra. (Da
  [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md).)
- **Segreti fuori dal repository.** Nessuna credenziale nel codice né in file versionati, e nessun
  id o segreto di client OAuth distribuito con il codice; le chiavi
  di esempio sono finte e riconoscibili; `tests/integration/.secrets/`, `*.env` e `audit.log`
  restano in `.gitignore`. (Da "Before Committing".)
- **Soglie che non scendono.** La copertura minima (85 %), i controlli bloccanti e le regole di
  ruff e del verificatore dei tipi non si allentano senza un ADR. Il verificatore è ty con le
  regole di [ADR 0006](specs/adr/0006-ty-al-posto-di-mypy.md).
- **Dati personali fuori dai log, con l'eccezione dell'audit log.** Nomi, email e contenuti dei
  post non compaiono nei log applicativi. L'audit log opzionale (`audit_log`), che con
  `audit_log_bodies` registra i body delle risposte, è l'eccezione documentata, a carico di chi lo
  abilita.
- **Nessuna operazione ripetuta in automatico verso Interacta.** Una scrittura (creazione,
  modifica, eliminazione, upload) che fallisce in modo incerto — timeout, errore di rete dopo
  l'invio — non si ritenta da sola: l'errore risale al chiamante con esito sconosciuto. Un
  eventuale retry/backoff vale solo per le letture. I conflitti di concorrenza (`occToken`, `409`
  → `ConcurrencyError`) non si risolvono rileggendo e riprovando. (Da
  [ADR 0001](specs/adr/0001-apertura-della-superficie-di-scrittura.md).) Vale anche per il
  server MCP: un esito incerto torna al modello come "esito sconosciuto, non ripetere". (Da
  [ADR 0002](specs/adr/0002-server-mcp-locale-e-login-google-integrato.md).)
- **Il canale stdio del server MCP è riservato al protocollo.** In modalità server lo standard
  output porta solo messaggi MCP; log e diagnostica vanno sullo standard error. Il server non apre
  mai il browser. (Da [ADR 0002](specs/adr/0002-server-mcp-locale-e-login-google-integrato.md).)
  Vale per il server su stdio e per il ponte; il server, su stdio o in rete, non apre mai il
  browser: lo apre solo il ponte, per il login della persona. (Precisato da
  [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md).)
- **Le scritture via MCP si accendono a gruppi, e le difese stanno sul server.** Ogni gruppo
  (task, commenti, post, workflow) è registrato solo se acceso in modo esplicito all'avvio;
  le conferme del client sono un di più, mai l'unica barriera. Mai via MCP senza un nuovo ADR:
  eliminazione dei post, marcatura per cancellazione, scritture dell'area admin, elenchi
  completi di utenti e gruppi. (Da
  [ADR 0003](specs/adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md).) Lo
  stesso per la ricerca di utenti e gruppi e per i membri dei gruppi. (Da
  [ADR 0005](specs/adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md).)

## Branch Discipline

Vedi la sezione **STOP** in cima a questo file. Ogni modifica deve avvenire su un branch dedicato, mai su `main`.

## Prima di lavorare

Leggere sempre le regole non negoziabili qui sopra. Poi, secondo il lavoro:

- PRD (`specs/prd.md`): l'indice delle sezioni e le parti che toccano i requisiti in gioco
  (`RF-xxx`, `RNF-xxx`); per intero lo leggono da sé `/sddpa:specifica`, `/sddpa:piano`,
  `/sddpa:verifica` e `/sddpa:adr`, insieme agli ADR.
- ADR in `specs/adr/`: quelli il cui titolo riguarda ciò che si tocca.
- `specs/00-partenza/partenza.md`: la linea di partenza (controlli, copertura, violazioni note
  `P-<mm>`), prima di modificare codice.
- La spec in corso in `specs/<nn>-<nome>/` (`spec.md`, `plan.md`, `tasks.md`), se ce n'è una.
- [`ROADMAP.md`](ROADMAP.md): tabella delle versioni, inventario della superficie e backlog; per
  scegliere "cosa viene dopo" e all'apertura di una spec (riga ⏳).
- [`WORKFLOW.md`](WORKFLOW.md): il processo per versione (plan → branch → implement → gate → log →
  release) e le istruzioni per Claude Code; all'apertura di una versione e alla fase RELEASE, che
  resta fuori dal ciclo `/sddpa:*`.
- [`PROGRESS.md`](PROGRESS.md): build log append-only, con la "Version map" che riconcilia milestone
  e tag; per la storia di una milestone e alla chiusura di una spec (sezione `M<n>`).
- [`specs/legacy/`](specs/legacy/): le spec per versione precedenti al metodo (`vX.Y-<slug>.md`),
  congelate, mai da modificare; solo per la storia di una funzione.
- [`CHANGELOG.md`](CHANGELOG.md): generato da `git-cliff`, non si modifica a mano; non va letto.

Versioning: pre-1.0, one coherent endpoint group (read or write) per minor. For the current objective and backlog see [`ROADMAP.md`](ROADMAP.md).

## Commands

```bash
uv sync                          # install all deps (incl. dev group)
uv run ruff check .              # lint
uv run ruff format .             # format
uv run ty check                  # type-check (ADR 0006 rules)
uv run pytest                    # all tests (unit only by default)
uv run pytest tests/unit/test_transport.py  # single file
uv run pytest -m contract        # contract tests (require swagger.json fixture)
uv run pytest -m integration     # integration tests (opt-in, hits real tenant)
uv run pytest --cov --cov-fail-under=85  # with coverage gate
pre-commit run --all-files       # run all hooks
uv run python scripts/docs_site.py build  # docs site: language check + both builds (strict)
uv run python scripts/docs_site.py check  # docs site: language check only
uv run python scripts/docs_site.py serve  # docs site: build, then serve on 127.0.0.1:8000
```

## Architecture

### Module map (`src/pynteracta/`)

| Module | Role |
|---|---|
| `config.py` | `Profile` + `Config` pydantic models; `load_config()` / `resolve_profile()` with 4-level precedence: defaults < file < env < CLI overrides; `resolve_profile_name()` (current profile as default), `write_profile_fields()` (tomlkit); only the profile in use is validated (`load_config()` validates them all), and `checked_profile()` turns every configuration problem into a `ConfigurationError` without values |
| `urls.py` | `build_api_base()` normalization + `WebUrls` helper for deep-link URLs |
| `exceptions.py` | Error hierarchy rooted at `InteractaError`; every exception carries `status_code`, `request_method`, `request_url`, `response_body`, `request_id` |
| `auth.py` | `ServiceAccountKey`, `TokenManager`, `GoogleOAuth2TokenManager`, `FileTokenCache` / `MemoryTokenCache`; `clear_cached_token()` used by logout and login |
| `keychain.py` | System keychain via the optional `keyring` (extra `google`), imported lazily; allowlist of accepted backends (no plain-file fallback), the same for every service; entry names for the Google session (profile + tenant) and the client secret (client id) in the `pynteracta` service. Public for other packages (spec 19, `__all__`): `open_service_keychain(service, …)` with the caller's service name and hints, `Keychain`, `KeyringBackend` |
| `google_oauth.py` | Google OAuth protocol: PKCE, consent URL with the caller's scopes (`DEFAULT_SCOPES` is `email`), loopback listener on `127.0.0.1`, `read_redirect_url()` for a pasted redirect address (same checks as the listener), token/userinfo/revoke calls with the caller's `LoginHints` in the error messages, `read_client_file()` for the console JSON, `google_transport()` for the Google endpoints; never logs codes, verifiers, tokens or the pasted address. The names in `__all__` are public for other packages (spec 19) |
| `google_session.py` | Generic Google sign-in for any package (spec 19), without Interacta, profile or `config.toml`: `sign_in()` from the browser, `begin_manual_sign_in()` / `complete_sign_in()` without a browser, both returning tokens, email, granted scopes and lifetime and saving nothing; then separate steps on a keychain and an entry chosen by the caller (`save_session()`, `read_session()`, `session_status()`, `renew_session()`, `delete_session()`, `revoke_session()`, client secret per client id). The names in `__all__` are public, pictured by `tests/unit/test_public_login_api.py`; never writes to stdout, never logs tokens, secrets or the email |
| `google_login.py` | Public `login()` / `status()` / `logout()` on a profile and `GoogleSessionTokenProvider` (renewal from the saved session, used by `InteractaClient`), built on `google_session` with the hints of `pynteracta`; adds the validation on Interacta, and writes profile and keychain only after a successful exchange; never writes to stdout |
| `transport.py` | `HttpTransport` wraps `httpx.Client`; injects `Authorization`, `User-Agent`, calls hooks, maps HTTP errors to exceptions; redaction of tokens: see "Regole non negoziabili"; `request_external()` for Google endpoints: method, URL and status reach log, audit and hooks, never the bodies |
| `hooks.py` | `ClientHooks` Protocol + `RequestInfo` / `ResponseInfo` dataclasses — **no `httpx` types leak here** |
| `logging.py` | Named logger factory + `setup_default_logging()` opt-in helper; **never calls `structlog.configure()` at import time** |
| `models/generated/` | Auto-generated by `datamodel-code-generator`; **never hand-edit**; excluded from ruff and ty |
| `models/facade/` | Hand-written ergonomic wrappers; use `ConfigDict(extra="ignore")` for forward-compat; `.raw` is a documented public escape hatch |
| `client.py` | `InteractaClient` top-level façade aggregating all resource APIs; supports service-account and Google OAuth2 auth |
| `api/_base.py` | `ResourceClient` base; one sub-client per resource: `auth`, `users`, `posts` (+ `posts_write.py`, `posts_event.py` mixins), `communities`, `catalogs`, `attachments`, `tasks`, `groups`, `hashtags`, `admin_manage` |
| `api/_utils.py` | `build_paginated_body()` / `build_query_params()` shared helpers; `snake_to_camel()` conversion |
| `pagination.py` | `PageIterator` — lazy, stops on empty `nextPageToken` |
| `_task_patch.py` | Internal: `task_edit_base()` / `drop_delta_if_plain()`, the read-back base of a task edit, shared by `cli/tasks.py` and the MCP server |
| `_post_patch.py` | Internal: `edit_base()` / `copy_base()` / `screen_base()`, the read-back base of post edits, copies and workflow writes (read references turned into ids), shared by `cli/posts_write.py` and the MCP server |
| `mcp_server/` | MCP server, extra `mcp`: local on stdio (spec 11) and read-only network server over HTTP plus the bridge (spec 14). `serve()` / `build_server()` / `build_http_server()` / `build_asgi_app()` / `bridge()` / `bridge_logout()` in `__init__.py`, which never imports fastmcp at module level. `_fastmcp_env.py` forces the `FASTMCP_*` settings before the import; `server.py` resolves the profile without network, holds `ServerContext` and quiets and redacts the third-party loggers; `sources.py` is the client source behind `ctx.session()` (`ProfileSource` on stdio, `PersonSessions` per Google `sub` in the network server); `tools_read.py` / `tools_write.py` register the tools; `results.py` reduces DTOs to the returned fields; `errors.py` translates errors (categories, unknown outcome on writes, `rate_limited`, hints by transport); `inputs.py` checks page size, zoned dates and field filters. Write groups (spec 15): `writes.py` (`WriteGroup`, `WritePolicy` decided at startup, `WriteBudget` counted per key, `local` on stdio and the Google `sub` on the network, reset after `session_idle_timeout`); `ServerContext.send_write()` is the only place a write leaves from (allowlist, limit of every group, tasks included, dry run), and `ServerContext.session()` writes the trace line of a write tool when it ends; `trace.py` (spec 18) decides the outcome of a write (`write_outcome()`) and writes the `mcp.write` line (`log_write()`) from a closed list of fields: tool, group, outcome, Interacta ids, error category and, on the network, the opaque person id from `ClientSource.trace_person()`; `tools_write.py` (tasks) and `tools_posts.py` (comments, posts, workflow) register the write tools of the groups enabled, through `server.register_tools()`, shared by the two transports; `delta.py` converts the Markdown subset to the Interacta delta and back (`formatting_lost`), importing `mistune` lazily; `fields.py` validates custom and screen fields (`FieldSpec`, `validate_values()`, `CatalogCache`) and converts them between input and write form. Network server: `http_settings.py` (settings with option > env > `[mcp_server]` precedence, secrets only from files; `client_registration_ttl`, 30 days by default, is the lifetime of a client registration since its last token), `keys.py` (keys derived from the server key: state encryption, token signing, opaque person id), `http_server.py` (Google OAuth proxy, encrypted file state, uvicorn with a 5 s graceful shutdown), `google_check.py` (Google verification cached 5 min upstream, Google not answering → `503`), `access_log.py` (one line per request, no query, opaque id), `state_cleanup.py` (spec 18: `StateCleaner`, run from the server `lifespan`, deletes expired state files at startup and every hour; `LegacyRegistrations` gives an expiry to client registrations saved without one; errors become warnings with the error type or a count only), `rate_limit.py` (per person: write activity that postpones the reset of the write limit, rate limit, and one call at a time with the waiting ones kept off the thread pool). Bridge: `bridge_client.py` (tokens in keychain entries split in parts within the Windows limit, file lock between bridges, readable connection errors) |
| `cli/` | Typer-based CLI; the root callback, `mcp_server.serve()` and `mcp_server.bridge()` are the only callers of `setup_default_logging()`; `cli/mcp.py` holds the thin `mcp serve [--transport stdio\|http]` and `mcp bridge [--logout]` commands |

### Key design decisions

- **Hooks are httpx-free**: `RequestInfo`/`ResponseInfo` are plain dataclasses so the transport backend is swappable without breaking the public API.
- **Library never configures logging**: `structlog.configure()` is only called inside `setup_default_logging()`; importers of the library see no side effects.
- **Facade `.raw` is intentional**: composition exposes `.raw: generated.SomeDTO` as the documented escape hatch for fields not yet surfaced by the facade.
- **One method, one shape**: resource methods take explicit kwargs only; `*_raw(req: DTO)` variants exist for callers with pre-built DTOs.
- **Error mapping lives in `transport.py`**: `_map_error()` converts every HTTP status to the right `InteractaError` subclass.

### URL construction

API base: `{base_url}{base_path}/api/external/v{api_version}/`

`build_api_base` normalizes: strips whitespace, ensures scheme, strips trailing slashes, joins with single `/`. All four canonicalization vectors in `test_urls.py` must produce the same result.

### Configuration precedence

CLI flags > `PYNTERACTA_*` env vars > config file profile > built-in defaults.
Config file location: `platformdirs.user_config_dir("pynteracta") / "config.toml"` (override via `PYNTERACTA_CONFIG_FILE`).
`tomlkit` is used for any write operation to preserve user comments and formatting.

### Token cache security

See "Regole non negoziabili" (cache del token con permessi stretti).

## Testing Layout

```
tests/
├── unit/       # respx-mocked, no network — the default test run
├── contract/   # generated models vs pinned tests/fixtures/swagger.json
└── integration/  # opt-in (-m integration); requires .secrets/sa.json + env vars
```

Contract tests: regenerate models with `scripts/generate_models.py`, then run `pytest -m contract` to validate facade models still match the schema.

Integration test env vars (see `tests/integration/.env.example`): `PYNTERACTA_BASE_URL`, `PYNTERACTA_SERVICE_ACCOUNT_KEY`, `PYNTERACTA_TEST_COMMUNITY_ID`, `PYNTERACTA_TEST_USER_ID`, `PYNTERACTA_TEST_POST_ID`.

## Code Conventions

- All source files carry `# SPDX-License-Identifier: Apache-2.0` at the top.
- Line length: 100 (ruff). Ruff rule set: `E,F,W,I,B,UP,SIM,RUF,N,PT,PL`.
- `models/generated/` is excluded from ruff and ty checks.
- Commit messages follow **Conventional Commits** (`feat:`, `fix:`, `perf:`, etc.), description in Italian (see "Lingua"). `BREAKING CHANGE:` footer triggers a major bump.
- `uv` is the package manager — use `uv add`, `uv sync`, `uv run`.
- Use `structlog.get_logger("pynteracta.<module>")` for all logging; never use `print`.
- Write automated tests for all code. Never delete test files.

## Before Committing

- `uv run ruff check .` and `uv run ruff format --check .` pass
- `uv run ty check` passes
- `uv run pytest --cov --cov-fail-under=85` passes
- No commented-out code, debug prints, or hardcoded credentials (see "Regole non negoziabili")

## Stack

Python ≥ 3.12; `httpx` (client sincrono), `pydantic` v2 + `pydantic-settings`, `typer` + `rich`
(CLI), `structlog`, `platformdirs`, `tomlkit`, `PyJWT` + `cryptography`; extra opzionali
`ruamel.yaml` e `pyarrow`, `keyring` (extra `google`, login Google dal browser), `fastmcp`
4.2.x con `keyring`, `filelock` e `mistune` (extra `mcp`: server MCP su stdio e in rete, con
uvicorn e starlette portati da fastmcp, ponte, Markdown delle scritture a gruppi). Gestore delle dipendenze `uv`, lint e formato con `ruff`, tipi con `ty` (minore bloccata, ADR 0006), build `hatchling`, modelli generati con
`datamodel-code-generator`, test con `pytest` + `respx` + `syrupy` + `pytest-asyncio` (modalità
`strict`, solo per i test del server MCP), sito con Zensical (minore bloccata, variante
`modern` con un solo menu laterale a sezioni,
[ADR 0010](specs/adr/0010-variante-modern-e-sezioni-del-sito.md), spec 24) e
mkdocstrings, bilingue con due build lanciate da `scripts/docs_site.py`
([ADR 0009](specs/adr/0009-sito-della-documentazione-con-zensical.md), spec 22): pubblica
`docs/` su GitHub Pages (PRD, ADR e spec non vanno lì); `mkdocs.yml` resta l'unica fonte della
configurazione, con i titoli italiani in `extra.i18n.it`. I comandi stanno nella Configurazione
SDD.

## Metodo

Spec-driven development con il plugin `sddpa` del marketplace interno `ucrls`, abilitato in
`.claude/settings.json`. Ogni modifica di comportamento passa da una spec, con il suo branch, e segue
il ciclo:

`/sddpa:specifica <ambito>` → `/sddpa:piano <nn>` → `/sddpa:task <nn>` → `/sddpa:implementa [<nn>] <task>`
→ `/sddpa:verifica <nn>`, più `/sddpa:adr <titolo>` per le decisioni che cambiano il PRD o questo file.

Le regole del metodo (la spec dice cosa e il piano come, criteri `<nn>-C<mm>` mai riusati, test prima
del codice, approvazione che vale come commit, un commit per task) stanno nel plugin, in
`riferimenti/metodo.md`. Il progetto è in modalità `esistente`: si specifica solo ciò che si tocca,
e i controlli e la copertura non possono peggiorare rispetto alla linea di partenza. Ciò che è
proprio del progetto sta nella sezione "Configurazione SDD".

Rispetto a `WORKFLOW.md`: le fasi PLAN, BRANCH, IMPLEMENT, GATE e LOG sono svolte dal ciclo
`/sddpa:*` (la spec sostituisce `specs/vX.Y-<slug>.md`; `verifica` chiude la spec e aggiorna
ROADMAP e PROGRESS); la fase RELEASE (semantic-release, git-cliff, PyPI) resta quella del progetto.

## Configurazione SDD

Plugin: `sddpa` 0.4.2. Regole del metodo in `riferimenti/metodo.md` del plugin.

- Modalità: esistente
- Linea di partenza: `specs/00-partenza/partenza.md`
- PRD: `specs/prd.md`; requisiti: RF-xxx, RNF-xxx
- Spec: `specs/<nn>-<nome>/` (le spec per versione precedenti all'adozione sono in `specs/legacy/`, congelate)
- ADR: `specs/adr/`
- Branch principale: `main`
- Branch delle spec: `m<n>_<nome>`, dove `<n>` è il numero di milestone successivo all'ultimo usato in `PROGRESS.md` e nella tabella di `ROADMAP.md` (all'adozione l'ultimo è M26, quindi la spec 01 usa `m27_<nome>`)
- Deroghe al metodo: messaggi di commit: Conventional Commits (imposti da pre-commit e da semantic-release), descrizione in italiano
- Ambiente dei controlli: nessuno
- Controlli bloccanti: `uv run ruff check .`, `uv run ruff format --check .`, `uv run ty check`, `uv run pytest -m "not integration and not contract"`, `uv run pytest -m contract`
- Controlli a cricchetto: nessuno
- Copertura: `uv run pytest -m "not integration and not contract" --cov --cov-report=term-missing`; soglie: totale ≥ 85 % e mai sotto la linea di partenza; file toccati da una spec ≥ 85 %
- Marker dei criteri: `# criterio: <nn>-C<mm>` (commento sulla riga sopra il test)
- Controlli di verifica aggiuntivi: `uv run python scripts/docs_site.py build`, `uv run pre-commit run --all-files`
- Voci aggiuntive della checklist:
  - endpoint e DTO del swagger pinnato toccati; serve rigenerare i modelli con `scripts/generate_models.py` (solo se il swagger cambia)?
  - esposizione in CLI tramite `render_output` (così `--output`, `--full`, `--fields`, `--web-url`, `--export` compongono) e snapshot `syrupy`?
  - pagine di `docs/` da aggiornare (`usage/cli/*.md` con la riga nell'indice, `api/*.md`, guide), con la loro traduzione `.it.md` se c'è (stessi titoli e ancore, blocchi di codice e link)? Il sito è pubblico e `uv run python scripts/docs_site.py build` lo verifica
  - la spec aggiunge, sposta o toglie una pagina di `docs/`? L'indirizzo nuovo va in `tests/fixtures/docs_site/published_urls.txt`, da cui non si toglie mai niente, e quello vecchio prende un redirect in `mkdocs.yml` (ADR 0010)
  - la spec cambia la superficie o lo scope (nuovo gruppo di endpoint, scritture, auth, async)? Allora vanno aggiornati anche `docs/index.md` (home del sito) e `README.md`, che descrivono cosa c'è e cosa manca; non devono citare numeri di versione, che invecchiano a ogni release
  - riga ⏳ in `ROADMAP.md` all'apertura e sezione `M<n>` in `PROGRESS.md` (Done / Decisions / Follow-ups) alla verifica

## Lingua

Italiano per comunicazione, documenti, messaggi di commit e interfaccia, e per commenti e docstring
del codice nuovo o modificato. Nomi tecnici di classi, funzioni e variabili in inglese. Il codice e
la documentazione esistenti sono in inglese: restano come sono finché una modifica non li tocca.
Eccezione: l'interfaccia utente della CLI (help, prompt, messaggi) resta in inglese, per coerenza
con la CLI e il sito esistenti (decisione della spec 02).
