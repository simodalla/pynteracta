# Piano 19 – Login Google riusabile da altri pacchetti

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Nessun nome esistente si sposta. `google_oauth.py` e `keychain.py` ricevono parametri nuovi con
valori predefiniti che lasciano invariato il comportamento di oggi, e dichiarano i propri nomi
pubblici con `__all__`. Un modulo nuovo, `google_session.py`, contiene ciò che oggi è cucito
dentro `google_login.login()`: il flusso generico (consenso, ritorno, scambio, email) e le
operazioni su una sessione salvata. `google_login.py` resta il login su un profilo di
`pynteracta` e diventa un chiamante di `google_session`: ci aggiunge il profilo, la convalida
su Interacta, la scrittura di `config.toml` e la pulizia della cache. La lettura dell'indirizzo
di ritorno incollato riusa la stessa funzione che oggi controlla `state`, errore e codice
dentro l'ascolto su loopback, estratta dal gestore HTTP. Il trasporto non cambia: il
costruttore di `HttpTransport` accetta già `user_agent`; si aggiunge solo una funzione che lo
costruisce per gli endpoint di Google. `keychain.open_keychain()`, senza argomenti, resta
com'è (servizio e messaggi di `pynteracta`): fixture dei test, ponte e server MCP non si
toccano; per gli altri pacchetti nasce `open_service_keychain`, con il servizio obbligatorio.
Test prima del codice; i test di caratterizzazione fissano messaggi, firme, opzioni della CLI,
nomi delle voci ed eventi di log prima di qualunque modifica.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/keychain.py` | modificato | `Keychain(backend, service=SERVICE)`: il servizio è dell'istanza (proprietà `service`); `get`/`set`/`delete` rifiutano una voce vuota con `ConfigurationError` prima di chiamare il backend. Nuova `open_service_keychain(service, *, install_hint=None, unavailable_hint=None)`: servizio vuoto → `ConfigurationError` prima di importare `keyring`; stessi controlli sul backend di oggi; messaggi "problema" più suggerimento. `open_keychain()` diventa `open_service_keychain(SERVICE, …)` con i due suggerimenti di `pynteracta`, e dà gli stessi messaggi di oggi. `__all__ = ["Keychain", "KeyringBackend", "open_service_keychain"]`; `SERVICE`, `open_keychain`, `session_entry` e `client_secret_entry` restano interni |
| `src/pynteracta/google_oauth.py` | modificato | `DEFAULT_SCOPES = ("email",)` (`SCOPE` resta, non esportato); `build_auth_url(..., scopes=DEFAULT_SCOPES)` con `_check_scopes`; `LoginHints` (dataclass congelata: `login`, `replace_secret`, `install_keyring`, `no_keychain`, tutti facoltativi); `exchange_code`, `refresh_access_token` e `revoke` prendono `hints=None` e compongono i messaggi di `invalid_grant` e `invalid_client` da problema più suggerimento; `GoogleTokens` con `scope` ed `expires_in` (facoltativi); `_outcome_from_query` e `_code_from_outcome`, estratte da `_Handler.do_GET` e da `LoopbackReceiver.wait`; `loopback_redirect_uri(port=None)`; `read_redirect_url(url, *, redirect_uri, state)`; `GOOGLE_OAUTH_BASE` (spostata qui) e `google_transport(*, timeout=30.0, hooks=None, audit=False, audit_bodies=False, user_agent=None) -> HttpTransport`; `__all__` con i nomi della sezione "Interfaccia" |
| `src/pynteracta/google_session.py` | nuovo | flusso generico e sessione: `GoogleSignIn`, `sign_in`, `ManualSignIn`, `begin_manual_sign_in`, `complete_sign_in`; `GoogleSession`, `SessionStatus`, `KEYCHAIN_AVAILABLE`, `save_session`, `read_session`, `session_status`, `renew_session`, `delete_session`, `revoke_session`; `save_client_secret`, `read_client_secret`, `delete_client_secret`; `__all__`. Logger `pynteracta.google_session` |
| `src/pynteracta/google_login.py` | modificato | `login()` chiama `google_transport` e `google_session.sign_in` con i suggerimenti di `pynteracta`, poi convalida su Interacta e salva con `save_session`; `status()` e `logout()` usano `read_session`, `revoke_session` e `delete_session`; `GoogleSessionTokenProvider.__call__` controlla sessione e secret con il proprio messaggio e delega a `renew_session`. `_Session` e `_read_session` restano come alias; `GOOGLE_OAUTH_BASE` resta importabile da qui (lo importa `client.py`); `_open_auth_url` passa a `google_session`. Firme e risultati pubblici invariati |
| `src/pynteracta/client.py` | modificato | il trasporto dedicato a Google si costruisce con `google_oauth.google_transport(...)` invece che con `HttpTransport(base_url=GOOGLE_OAUTH_BASE, ...)`: stessi argomenti, un solo punto di costruzione |
| `src/pynteracta/transport.py`, `src/pynteracta/cli/auth.py`, `src/pynteracta/mcp_server/*` | non modificati | `user_agent` è già un parametro di `HttpTransport`; la CLI e il ponte continuano a usare `open_keychain()` e `client_secret_entry` |
| `tests/unit/google_fakes.py` | modificato | `MemoryKeychain.for_service(service)` (un `Keychain` di un altro servizio sullo stesso backend in memoria) ed `entries_of(service)`; `token_response(..., scope=…, expires_in=…)`; `pasted_redirect(redirect_uri, *, code, state, error)` |
| `tests/unit/conftest.py` | modificato | fixture `service_keychains`: sostituisce `keychain.open_service_keychain` con una funzione che restituisce `memory_keychain.for_service(service)` e registra i suggerimenti ricevuti. `memory_keychain` resta com'è |
| `tests/unit/test_google_session.py` | nuovo | flusso generico, login senza browser dall'inizio alla fine, sessione (salvataggio, stato, rinnovo, eliminazione, revoca), client secret per servizio, segreti ed email fuori da log, audit e hook |
| `tests/unit/test_public_login_api.py`, `tests/unit/__snapshots__/test_public_login_api.ambr` | nuovi | fotografia di nomi e firme dei tre moduli pubblici; confronto tra `__all__` e i nomi elencati nella pagina di riferimento |
| `tests/unit/test_google_oauth.py`, `test_keychain.py`, `test_google_login.py`, `test_cli_auth.py`, `test_tooling_config.py`, `test_docs_snippets.py` | modificati | criteri della spec e test di caratterizzazione. In `test_google_oauth.py` due test esistenti (10-C20, 10-C21) chiamano le funzioni di base e si aspettano i comandi di `pynteracta` nel messaggio: alle loro chiamate si aggiunge `hints=`, le asserzioni non cambiano |
| `docs/api/google_session.md`, `mkdocs.yml` | nuovo, modificato | pagina "Reusable Google login": `pynteracta.google_session`, `pynteracta.google_oauth` e `pynteracta.keychain` con `mkdocstrings`, ciascuno con l'elenco esplicito dei membri pubblici; voce di navigazione dopo "Google login" |
| `docs/authentication.md` | modificato | sezione "Using the Google login from another package": scope, servizio e voce propri, login dal browser e incollando l'indirizzo, convalida prima del salvataggio, suggerimenti, avvertenza sulla revoca; rimando alla pagina di riferimento |
| `README.md`, `docs/index.md` | modificati | una riga: il login Google è riusabile da altri pacchetti; nessun numero di versione |
| `CLAUDE.md` | modificato | introduzione (spec 19) e mappa dei moduli: righe `keychain.py`, `google_oauth.py`, `google_login.py` aggiornate, riga nuova `google_session.py` |
| `specs/prd.md` | modificato (task di chiusura) | RF-026h…k, RNF-012b e RNF-001d dal provvisorio al definitivo; RF-026f precisato; §1 e riga "Portachiavi di sistema" del §5; storia del documento |

## Modello dati e migrazioni

Nessuna modifica ai dati di `pynteracta` e nessuna migrazione.

- **Portachiavi, servizio `pynteracta`**: voci `google-session:<chiave>` e
  `google-client-secret:<client_id>`, con lo stesso contenuto di oggi (JSON
  `{"refresh_token", "email", "login_at"}` per la sessione, stringa per il secret).
- **Portachiavi, servizio di un altro pacchetto**: la voce della sessione ha il nome scelto da
  chi chiama e lo stesso JSON; il client secret sta in `google-client-secret:<client_id>` dentro
  quel servizio. Il formato del JSON e il nome della voce del secret non sono interfaccia
  pubblica: chi chiama li usa solo attraverso le funzioni.
- `GoogleSession` è `_Session` di oggi resa pubblica, con gli stessi tre campi. Scope concessi e
  durata non sono salvati.

## Flussi

Flusso generico con il browser (`google_session.sign_in`):

```
sign_in(transport, client_id, client_secret, scopes, open_browser, timeout, on_auth_url, hints)
  _check_scopes(scopes)                 # vuoto, stringa nuda, scope con spazi → ConfigurationError
  pkce = new_pkce()
  with LoopbackReceiver() as r:
      url = build_auth_url(..., redirect_uri=r.redirect_uri, scopes=scopes)
      _open_auth_url(url, open_browser, on_auth_url)
      code = r.wait(pkce.state, timeout)      # AuthenticationError: negato, state, timeout
  return complete_sign_in(transport, code, pkce.verifier, client_id, client_secret,
                          r.redirect_uri, hints)

complete_sign_in(...)
  tokens = exchange_code(transport, ..., hints=hints)   # una richiesta; refresh token obbligatorio
  email  = fetch_email(transport, tokens.access_token)  # None se non disponibile
  return GoogleSignIn(access_token, refresh_token, email, scope, expires_in)
```

Login senza browser (composto da chi chiama):

```
m = begin_manual_sign_in(client_id=..., scopes=..., port=None)
      # pkce nuovi; redirect_uri = loopback_redirect_uri(port)  → http://127.0.0.1:<49152–65535>
      # auth_url = build_auth_url(..., redirect_uri, scopes)     → nessun socket aperto
chi chiama mostra m.auth_url e riceve dalla persona l'indirizzo incollato
code = read_redirect_url(incollato, redirect_uri=m.redirect_uri, state=m.pkce.state)
      # strip; urlsplit; schema, host e porta uguali a redirect_uri, percorso "" o "/";
      # _outcome_from_query(query, state) → _code_from_outcome(outcome)
      # ogni rifiuto: AuthenticationError sollevata fuori dai blocchi except
signed = complete_sign_in(transport, code=code, verifier=m.pkce.verifier,
                          redirect_uri=m.redirect_uri, ...)
```

`_outcome_from_query` e `_code_from_outcome` sono le stesse usate da `_Handler.do_GET` e da
`LoopbackReceiver.wait`: un solo punto decide se `state`, errore e codice vanno bene, con gli
stessi messaggi. Una query senza `code` né `error` nel gestore HTTP resta un `404` che non
conta; in `read_redirect_url` è un errore.

Sessione nel portachiavi (funzioni su un `Keychain` del servizio di chi chiama):

```
kc = keychain.open_service_keychain(service, install_hint=…, unavailable_hint=…)
save_session(kc, entry, signed)        → GoogleSession (login_at = adesso, UTC)
read_session(kc, entry)                → GoogleSession | None (voce assente o illeggibile)
session_status(service, entry, hints)  → SessionStatus; apre da sé il portachiavi e, se non è
                                         leggibile, riporta il motivo senza sollevare
renew_session(transport, kc, entry, client_id, hints) → GoogleTokens
      sessione o secret assenti → AuthenticationError ("No saved Google session" + login)
      refresh_access_token(..., hints)  # una richiesta
      refresh token nuovo e diverso → kc.set(entry, …) con email e login_at invariati
delete_session(kc, entry)              → bool, senza rete
revoke_session(transport, kc, entry, hints) → bool
      sessione assente → False, senza rete
      try: revoke(transport, refresh_token)  finally: delete_session(kc, entry)
save_client_secret / read_client_secret / delete_client_secret (kc, client_id)
```

Login di `pynteracta` dopo la modifica (`google_login.login`), nello stesso ordine di oggi:

```
profilo, file del client, id del client, kc = keychain.open_keychain(), secret   # invariato
with google_oauth.google_transport(hooks, timeout, audit, audit_bodies) as transport:
    signed = google_session.sign_in(transport, client_id, secret, open_browser, timeout,
                                    on_auth_url, hints=_HINTS)        # scope predefinito: email
user_name = _validate_with_interacta(profile, name, signed.access_token, hooks)
# --- solo da qui si scrive ---  (invariato: sessione, secret, profilo, ripristino, cache)
save_session(kc, entry, signed); …; _log.info("google.login_ok", session=entry)
```

L'ascolto su loopback si chiude prima dello scambio del codice, come oggi; il trasporto è
aperto prima del consenso invece che dopo, senza richieste in più.

## Interfaccia

Nessuna pagina, nessun comando, nessuna opzione della CLI. L'interfaccia è quella di libreria,
dichiarata dagli `__all__` e dalla pagina `docs/api/google_session.md`.

`pynteracta.keychain`

```python
class Keychain:                       # get(entry), set(entry, value), delete(entry), .service
class KeyringBackend(Protocol): ...
def open_service_keychain(service: str, *, install_hint: str | None = None,
                          unavailable_hint: str | None = None) -> Keychain
```

`pynteracta.google_oauth`

```python
DEFAULT_SCOPES: tuple[str, ...] = ("email",)
class Pkce;  def new_pkce() -> Pkce
class LoginHints:                     # login, replace_secret, install_keyring, no_keychain
def build_auth_url(*, client_id, redirect_uri, challenge, state,
                   scopes: Sequence[str] = DEFAULT_SCOPES) -> str
class LoopbackReceiver                # invariato
def loopback_redirect_uri(port: int | None = None) -> str
def read_redirect_url(url: str, *, redirect_uri: str, state: str) -> str
class GoogleTokens                    # access_token, refresh_token, scope, expires_in
def exchange_code(transport, *, code, verifier, client_id, client_secret, redirect_uri,
                  hints: LoginHints | None = None) -> GoogleTokens
def refresh_access_token(transport, *, refresh_token, client_id, client_secret,
                         hints: LoginHints | None = None) -> GoogleTokens
def fetch_email(transport, access_token) -> str | None
def revoke(transport, token, *, hints: LoginHints | None = None) -> None
class OAuthClient;  def read_client_file(path) -> OAuthClient
def google_transport(*, timeout: float = 30.0, hooks: ClientHooks | None = None,
                     audit: bool = False, audit_bodies: bool = False,
                     user_agent: str | None = None) -> HttpTransport
```

`pynteracta.google_session`

```python
class GoogleSignIn                    # access_token, refresh_token, email, scope, expires_in
def sign_in(transport, *, client_id, client_secret, scopes=DEFAULT_SCOPES, open_browser=True,
            timeout=300.0, on_auth_url=None, hints=None) -> GoogleSignIn
class ManualSignIn                    # auth_url, redirect_uri, pkce
def begin_manual_sign_in(*, client_id, scopes=DEFAULT_SCOPES, port=None) -> ManualSignIn
def complete_sign_in(transport, *, code, verifier, client_id, client_secret, redirect_uri,
                     hints=None) -> GoogleSignIn
class GoogleSession                   # refresh_token, email, login_at
class SessionStatus                   # keychain, session, account, login_at
KEYCHAIN_AVAILABLE = "available"
def save_session(kc, entry, signed_in) -> GoogleSession
def read_session(kc, entry) -> GoogleSession | None
def session_status(service, entry, *, hints=None) -> SessionStatus
def renew_session(transport, kc, entry, *, client_id, hints=None) -> GoogleTokens
def delete_session(kc, entry) -> bool
def revoke_session(transport, kc, entry, *, hints=None) -> bool
def save_client_secret(kc, client_id, secret) -> None
def read_client_secret(kc, client_id) -> str | None
def delete_client_secret(kc, client_id) -> bool
```

`HttpTransport` compare nelle firme come tipo: per chi chiama è un oggetto da passare alle
funzioni e da chiudere (`close()` o `with`); i suoi altri metodi non sono interfaccia pubblica,
e la pagina di riferimento lo dice. Gli errori sono quelli di `pynteracta.exceptions`, già
pubblici: `ConfigurationError`, `AuthenticationError`, `TransportError`, `ServerError`.

Messaggi (in inglese): un problema, poi `: ` e il suggerimento di chi chiama, oppure un punto.

| Caso | Problema | Suggerimento | Con i suggerimenti di `pynteracta` |
|---|---|---|---|
| `invalid_grant` | `Google rejected the saved session (invalid_grant)` | `login` | identico a oggi |
| `invalid_client` | `Google rejected the OAuth client (invalid_client)` | `replace_secret` | identico a oggi |
| `keyring` non installato | `The integrated Google login needs the system keychain support` | `install_hint` | identico a oggi |
| portachiavi non disponibile | `No system keychain available` | `unavailable_hint` | identico a oggi |
| sessione assente (`renew_session`) | `No saved Google session` | `login` | non usato: `google_login` solleva il proprio messaggio, identico a oggi |
| servizio o voce vuoti | `Keychain service name is empty` / `Keychain entry name is empty` | nessuno | nuovo |
| scope non validi | `No OAuth scope requested` / `Invalid OAuth scope` | nessuno | nuovo |
| indirizzo incollato rifiutato | `The pasted address is not the sign-in redirect address`; `state`, errore e codice mancante con i messaggi dell'ascolto | nessuno | nuovo |

I messaggi nuovi non riportano mai il valore ricevuto.

## Configurazione

Nessuna variabile d'ambiente e nessun campo di profilo nuovi.

## Sicurezza e dati personali

- **Token e segreti mai nei log** (RNF-001, RNF-001c, RNF-001d). Le chiamate a Google passano
  sempre da `HttpTransport.request_external`, che non registra corpi qualunque sia la
  configurazione: `google_transport` non offre un modo di cambiarlo. `read_redirect_url` non
  registra nulla e solleva gli errori fuori dai blocchi `except` (come `read_client_file`),
  così `__cause__` e `__context__` non portano l'indirizzo né l'eccezione del parser.
  `GoogleSignIn`, `GoogleSession`, `GoogleTokens`, `Pkce` e `ManualSignIn` tengono token, email,
  verificatore e `state` fuori dal `repr`. L'indirizzo di consenso contiene `state` e challenge,
  che non sono segreti riutilizzabili: `ManualSignIn.auth_url` resta visibile.
- **Segreti di lunga durata solo nel portachiavi** (RNF-012, RNF-012b).
  `open_service_keychain` passa dallo stesso controllo dei backend di `open_keychain`: nessun
  ripiego su file per nessun servizio. Nessuna funzione nuova scrive file. `sign_in` e
  `complete_sign_in` consegnano il refresh token a chi chiama, come previsto dalla spec.
- **Dati personali fuori dai log**: le funzioni di `google_session` registrano solo il nome
  dell'evento e il nome della voce, mai l'email; gli eventi `google.token_refreshed` e
  `google.session_removed` conservano nome e campi di oggi.
- **Nessuna operazione ripetuta**: scambio, rinnovo e revoca fanno una sola richiesta.
- **Segreti fuori dal repository**: valori di esempio di `google_fakes.py`, finti e
  riconoscibili; lo script della prova manuale non è versionato.
- **Soglie**: nessuna regola di ruff o di ty allentata; i file toccati restano sopra l'85 %.

## Test di caratterizzazione

Scritti e verdi sul codice di oggi, prima di modificarlo.

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `google_oauth._raise_for_google_error`, `google_login._NO_SESSION`, `keychain._MISSING_EXTRA` e `_NO_KEYCHAIN` | i cinque messaggi, per intero | `test_google_login.py::TestMessagesUnchanged`: uguaglianza esatta del messaggio per `invalid_grant` e `invalid_client` al rinnovo dal client, sessione assente, `keyring` assente, backend rifiutato (19-C21) |
| `google_login.login`, `status`, `logout`, `session_token_provider` e i loro risultati | firme e campi | `test_google_login.py::TestPublicSignaturesUnchanged`: `inspect.signature` e campi delle dataclass contro valori scritti nel test (19-C26) |
| `cli/auth.py` | opzioni di `auth login`, `auth status`, `auth logout` | `test_cli_auth.py::test_auth_options_unchanged`: nomi delle opzioni dei tre comandi contro un elenco scritto nel test (19-C19) |
| `google_login.login`, `keychain.session_entry`, `client_secret_entry` | servizio, nomi e contenuto delle voci dopo un login | `test_google_login.py::TestKeychainEntriesUnchanged`: dopo `login()` il backend in memoria ha, nel servizio `pynteracta`, la voce `google-session:<chiave>` con le sole chiavi `refresh_token`, `email`, `login_at` e la voce `google-client-secret:<id>`; nomi scritti per esteso nel test (19-C25) |
| `google_login` (login, rinnovo, logout) | eventi di log: nome e campi | `test_google_login.py::TestLogEventsUnchanged`: `google.login_ok`, `google.token_refreshed`, `google.session_removed` con i campi di oggi, senza confrontare il nome del logger |
| `pyproject.toml` | nomi dei pacchetti nelle dipendenze di base e negli extra | `test_tooling_config.py::test_dependency_names_unchanged` (19-C29) |
| `_Handler.do_GET`, `LoopbackReceiver.wait`, `build_auth_url`, `exchange_code`, `refresh_access_token`, `revoke`, `open_keychain` | esiti dell'ascolto, indirizzo di consenso, errori di Google, backend accettati | già fissati dai test dei criteri 10-C01, 10-C05…10-C10, 10-C20, 10-C21, 10-C29, 10-C36: nessun test nuovo |

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 19-C01 | `build_auth_url` con più scope: parametro `scope` uguale agli scope uniti da spazio, nell'ordine; senza `scopes`: `email`; gli altri parametri uguali a quelli del test 10-C01 | unitario |
| 19-C02 | elenco vuoto, scope vuoto, scope con spazio, stringa nuda al posto dell'elenco: `ConfigurationError` da `build_auth_url`, `sign_in` e `begin_manual_sign_in`; sonda su `webbrowser.open`, su `socket.socket` e `respx` senza chiamate | unitario |
| 19-C03 | `sign_in` con `FakeBrowser` e Google simulato: i cinque campi del risultato; `open_keychain` e `open_service_keychain` sostituiti da sonde che falliscono; `config.toml` assente prima e dopo; nessuna rotta Interacta chiamata | unitario |
| 19-C04 | userinfo `403` e userinfo senza email → `email is None`; token senza `scope` o `expires_in`, o con `expires_in` non intero → campi `None` | unitario |
| 19-C05 | `repr` di `GoogleSignIn`, `GoogleSession`, `GoogleTokens` e `ManualSignIn` senza i valori sentinella di token, email, verificatore e `state` | unitario |
| 19-C06 | `sign_in`: `access_denied`, `state` diverso, timeout, risposta senza refresh token → `AuthenticationError`; errore di rete al token endpoint → `TransportError` con una sola chiamata | unitario |
| 19-C07 | sessione salvata nel servizio `svc-a`: `read_session` la trova con `svc-a`, non con `svc-b` né con `pynteracta`; sessione di `pynteracta` non visibile da `svc-a` | unitario |
| 19-C08 | secret salvato in `svc-a` assente in `svc-b` e in `pynteracta`; `delete_client_secret` in `svc-a` lascia quello di `pynteracta`, e `logout(forget_client_secret=True)` lascia quello di `svc-a` | unitario |
| 19-C09 | `open_service_keychain("svc-a")` con backend `fail`, `null`, su file in chiaro e concatenazione con un backend non accettato: `ConfigurationError`; cartella temporanea senza file nuovi | unitario |
| 19-C10 | `open_service_keychain("")` senza importare `keyring` (sonda su `importlib.import_module`); `get`/`set`/`delete` e le funzioni di `google_session` con voce vuota: `ConfigurationError`, backend mai chiamato | unitario |
| 19-C11 | `session_status`: con sessione, senza, con voce illeggibile, con `keyring` assente e con backend rifiutato (motivo in `keychain`, altri campi `None`); `respx` senza chiamate; nessun segreto nei campi né nel `repr` | unitario |
| 19-C12 | `renew_session`: una chiamata al token endpoint, risultato con `scope` ed `expires_in`; con refresh token nuovo la voce lo contiene e conserva email e `login_at`; con lo stesso o senza, la voce non è riscritta | unitario |
| 19-C13 | `renew_session`: sessione assente, secret assente (nessuna chiamata); `invalid_grant` (voce intatta); `invalid_client`; errore di rete (una chiamata, voce intatta) | unitario |
| 19-C14 | `delete_session` toglie solo quella voce, senza rete; `revoke_session` chiama la revoca con il refresh token e poi elimina; revoca fallita: voce eliminata ed errore rilanciato; sessione assente: `False` senza rete | unitario |
| 19-C15 | `begin_manual_sign_in` → `read_redirect_url` → `complete_sign_in` con Google simulato: stessi campi di `sign_in`; sonda su `socket.socket.bind`/`listen` mai chiamata | unitario |
| 19-C16 | `read_redirect_url`, parametrizzato: `state` diverso, `state` assente, `error=access_denied`, altro errore, `code` assente, testo libero, solo il codice, schema `https`, host `localhost`, porta diversa, percorso diverso → `AuthenticationError`; `respx` senza chiamate | unitario |
| 19-C17 | per ogni caso di 19-C16: messaggio, `__cause__`, `__context__` e log catturati senza l'indirizzo, il codice e lo `state` sentinella | unitario |
| 19-C18 | `read_redirect_url` con spazi, tabulazioni e a capo intorno all'indirizzo valido: stesso codice | unitario |
| 19-C19 | test di caratterizzazione `test_auth_options_unchanged`, che deve restare verde a fine spec | unitario |
| 19-C20 | con `LoginHints` e suggerimenti del portachiavi di prova: i cinque messaggi contengono il suggerimento e nessuna delle quattro stringhe di `pynteracta`; senza suggerimenti nemmeno, e finiscono con il punto | unitario |
| 19-C21 | test di caratterizzazione `TestMessagesUnchanged`, verde a fine spec | unitario |
| 19-C22 | `google_transport(user_agent="dtm-example/0.0")`: le richieste a token, userinfo e revoca portano quello `User-Agent`; senza, quello predefinito; nessuna porta `Authorization` salvo userinfo con il token Google | unitario |
| 19-C23 | `TestNoSecretsLeak` di `test_google_session.py`: trasporto con audit, corpi e hook che registra tutto; flusso generico, login senza browser, rinnovo, revoca ed errori di Google; valori sentinella assenti da log, audit, hook ed eccezioni; eventi di audit con metodo, URL e stato e corpo `None` | unitario |
| 19-C24 | `capture_logs` su `sign_in`, `save_session`, `session_status`, `renew_session`, `delete_session`, `revoke_session`: l'email sentinella non compare | unitario |
| 19-C25 | voce scritta nel backend in memoria con servizio e nome per esteso, senza usare le funzioni del codice: `InteractaClient(profile_name=…)` rinnova e scambia, sonda sul browser mai chiamata; più `TestKeychainEntriesUnchanged` | unitario |
| 19-C26 | test di caratterizzazione `TestPublicSignaturesUnchanged`, verde a fine spec | unitario |
| 19-C27 | `test_public_login_api.py`: per ogni nome di `__all__` dei tre moduli, firma (`inspect.signature`), campi delle dataclass e metodi pubblici delle classi, confrontati con lo snapshot `syrupy`; ogni nome è importabile; l'insieme dei nomi coincide con i `members` della pagina `docs/api/google_session.md` | unitario |
| 19-C28 | sottoprocesso con `sys.modules['keyring'] = None`: importa `pynteracta`, `google_oauth`, `google_session`, `keychain`; `open_service_keychain("svc", install_hint="install example[extra].")` solleva `ConfigurationError` con quel testo | unitario |
| 19-C29 | test di caratterizzazione `test_dependency_names_unchanged`, verde a fine spec | unitario |
| 19-C30 | `test_docs_snippets.py::test_reusable_google_login_pages` (pagina di riferimento e voce di navigazione, sezione di `authentication.md` con l'avvertenza sulla revoca, riga in README e home, nessun numero di versione); il controllo degli snippet esistente copre gli esempi nuovi; `uv run mkdocs build --strict` | unitario e controllo di verifica |
| 19-C31 | esecuzione dei test marcati `10-C*`, `12-C*`, `13-C*`; alla verifica, lettura di `git diff main -- tests/` sui loro file: le sole modifiche ammesse sono `hints=` nelle due chiamate di `test_google_oauth.py` | unitario e manuale |
| Verifica manuale 1–3 | login di `pynteracta` invariato; flusso generico con uno scope in più e servizio proprio; login incollando l'indirizzo. Script di prova fuori dal repository | manuale |

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| `google_oauth` e `keychain` pubblici con `__all__`, più il modulo nuovo `google_session` | Un modulo di facciata che riesporta tutto | Scelta del maintainer (2026-12-09): nessun nome si sposta, nessun doppione da tenere allineato |
| Operazioni sulla sessione come funzioni che prendono un `Keychain` e il nome della voce | Una classe per la voce | Scelta del maintainer (2026-12-09): è lo stile del codice di oggi e il portachiavi in memoria dei test si riusa |
| `open_service_keychain(service, …)` nuova, `open_keychain()` invariata e non esportata | Parametri su `open_keychain` | Scelta del maintainer (2026-12-09): fixture, ponte e server MCP non si toccano; il servizio è obbligatorio per chi sta fuori |
| Porta dell'indirizzo di ritorno senza ascolto: casuale tra 49152 e 65535 con `secrets`, o indicata da chi chiama | Porta fissa | Scelta del maintainer (2026-12-09): improbabile che sia in uso sulla macchina della persona; un indirizzo di un altro login non coincide |
| Il servizio è un attributo di `Keychain`, con `pynteracta` come predefinito | Servizio passato a ogni `get`/`set`/`delete` | Le chiamate esistenti e `MemoryKeychain` non cambiano |
| `LoginHints` in `google_oauth`; `keychain` prende due stringhe semplici | `LoginHints` anche in `keychain`; un modulo a parte per i suggerimenti | `keychain` serve anche al ponte e non deve dipendere dal protocollo di Google |
| Messaggio = problema + `: ` + suggerimento, con il suggerimento che è una frase completa | Messaggi interi forniti da chi chiama; segnaposto da riempire | Chi chiama non può togliere il problema dal messaggio, e i testi di `pynteracta` si ricompongono identici |
| Suggerimenti predefiniti assenti nelle funzioni pubbliche; `pynteracta` passa i propri in modo esplicito | Predefiniti di `pynteracta` | 19-C20: senza suggerimenti nessun comando. Costo: `hints=` in due chiamate di test esistenti |
| `GoogleSessionTokenProvider` controlla sessione e secret con il proprio messaggio, poi delega a `renew_session` | Un parametro per il testo di "sessione assente"; una funzione privata condivisa | Il messaggio di `pynteracta` dice "for this profile" e non si ricompone dal generico; il costo sono due letture in più del portachiavi a rinnovo |
| `google_transport` restituisce `HttpTransport`, documentato come oggetto da passare e chiudere | Un `Protocol` dedicato; una classe involucro | Nessun tipo nuovo e nessuna modifica al trasporto; le funzioni di base usano già `request_external` e `notify_error` |
| `_outcome_from_query` e `_code_from_outcome` condivise da ascolto e indirizzo incollato | Una seconda implementazione in `read_redirect_url` | Un solo punto per il controllo di `state` (confronto a tempo costante), con gli stessi messaggi |
| Fotografia dell'interfaccia con `inspect.signature` e `syrupy` | Elenco scritto a mano nel test; `griffe` | `syrupy` è già in uso; le annotazioni sono stringhe (`from __future__ import annotations`), quindi la fotografia non dipende dalla versione di Python |
| 19-C29 come test sui nomi dei pacchetti, non sui vincoli di versione | Confronto dell'intero `pyproject.toml`; solo lettura del diff | Un aggiornamento di versione non deve rompere il test; una dipendenza nuova sì |
| Una stringa nuda passata come `scopes` è rifiutata | Trattarla come un solo scope | Una stringa è una sequenza di caratteri: accettarla manderebbe a Google uno scope per lettera |

## Rischi

- Gli eventi `google.token_refreshed` e `google.session_removed` partono da `google_session`: il
  nome del logger passa da `pynteracta.google_login` a `pynteracta.google_session`. Nome e campi
  dell'evento restano → fissati dal test `TestLogEventsUnchanged`; da dire in `PROGRESS.md`.
- Il messaggio ricomposto potrebbe differire da quello di oggi per un carattere → test di
  uguaglianza esatta scritti prima della modifica (19-C21).
- La rifattorizzazione di `login()` potrebbe cambiare l'ordine delle scritture o il ripristino
  → i test esistenti di 10-C09, 10-C11, 10-C30 e 10-C42 restano il riferimento e non si toccano.
- Il trasporto si apre prima del consenso: se il login è interrotto, la connessione va chiusa →
  `with`, e un test che controlla la chiusura dopo un timeout del consenso.
- Importazioni circolari tra `google_login`, `google_session`, `google_oauth` e `keychain` →
  dipendenze in un solo verso: `google_login` → `google_session` → `google_oauth`, `keychain`;
  il test di importazione senza `keyring` le esercita in un processo pulito.
- Lo snapshot delle firme cambia a ogni ritocco voluto dell'interfaccia → è lo scopo; il
  messaggio del test dice di aggiornare lo snapshot solo con una spec.
- `mkdocstrings` con elenchi espliciti di membri può divergere da `__all__` → il test di 19-C27
  confronta i due insiemi.
- Copertura dei file toccati sotto l'85 % per i rami d'errore nuovi → ogni ramo ha un caso nei
  test parametrizzati di 19-C02, 19-C10 e 19-C16.
