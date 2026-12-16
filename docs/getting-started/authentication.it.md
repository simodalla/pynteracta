# Autenticazione { #authentication }

`pynteracta` supporta due metodi di autenticazione; entrambi producono un access token di
Interacta, inviato come `Authorization: Bearer <token>`:

- **Service account** (predefinito): firma una JWT assertion con una chiave RSA e la scambia.
- **Google OAuth2**: ti fa accedere con il tuo account Google dal browser (la sessione resta nel
  portachiavi di sistema), oppure scambia un access token Google che hai già.

Il metodo si sceglie con il campo `auth_method` del profilo
(`"service_account"` | `"google_oauth2"`); vedi [Configurazione](configuration.md).

## File della chiave del service account { #service-account-key-file }

Chiedi all'amministratore del tuo tenant Interacta il JSON con la chiave del service account. Lo
schema canonico è documentato nella [guida ufficiale all'autenticazione del produttore](https://injenia.atlassian.net/wiki/spaces/IEAD/pages/3624075265/Autenticazione):

| Campo | Tipo | Descrizione |
|---|---|---|
| `type` | `string` | Deve essere `"service_account"` |
| `private_key_id` | `number` | Id numerico della chiave di firma |
| `private_key` | `string` | Chiave privata RSA in formato PEM PKCS8 |
| `client_id` | `number` | Identificativo numerico del service account |

```json
{
  "type": "service_account",
  "private_key_id": 42,
  "private_key": "-----BEGIN PRIVATE KEY-----\n...\n-----END PRIVATE KEY-----\n",
  "client_id": 1001
}
```

Caricare la chiave nel codice:

```python
from pathlib import Path

from pynteracta.auth import load_service_account_key

key = load_service_account_key(Path("sa.json"))
```

Per i test di integrazione, metti la chiave in `tests/integration/.secrets/sa.json` (ignorato da
git). Le variabili d'ambiente richieste sono in `tests/integration/.env.example`.

## JWT assertion { #jwt-assertion }

`TokenManager` costruisce una JWT assertion firmata da scambiare con un access token.

### Header JOSE { #jose-header }

| Claim | Valore |
|---|---|
| `alg` | `RS512` |
| `kid` | `private_key_id` (numero JSON) |

### Payload { #payload }

| Claim | Valore |
|---|---|
| `jti` | UUID4 esadecimale (unico per ogni assertion) |
| `aud` | `"injenia/portal-authenticator"` (costante) |
| `iss` | `client_id` (numero JSON) |
| `iat` | Epoch UTC corrente (secondi) |
| `exp` | `iat + 300` (limite del produttore: 600 s) |

L'assertion è firmata con la chiave privata usando **RS512**.

## Ciclo di vita del token { #token-lifecycle }

`TokenManager` gestisce l'intero ciclo di vita del JWT in modo trasparente:

1. Costruisce una JWT assertion RS512 firmata a partire dalla chiave del service account.
2. `POST /core/auth/create-access-token-by-service-account` con body
   `{"jwtAssertion": "<assertion>"}` per scambiarla con un access token.
3. Mette in cache l'access token (su file o in memoria).
4. Nelle richieste successive restituisce il token in cache. Lo rinnova da solo quando
   `now + 60 s ≥ exp` (margine di 60 secondi).
5. Con un HTTP 401 invalida il token in cache e solleva `AuthenticationError`; la chiamata
   **successiva** ottiene un token nuovo (la richiesta fallita non viene ripetuta in automatico).
   Quando il server segnala un token scaduto con `WWW-Authenticate: INVALID_AUTH_TOKEN`,
   l'invalidazione è registrata nel log come `auth.token_invalidated_by_server`.

## Google OAuth2 { #google-oauth2 }

Con il metodo Google ti autentichi come **te stesso**: il tuo account Google deve essere già
**collegato a un utente Interacta** (chiedi all'amministratore del tenant di associarlo).
Interacta rilascia il proprio access token in cambio di un access token Google che porta lo
**scope `email`** (un token con il solo `profile` è stato visto rifiutare con `401`,
`BAD_CREDENTIALS`).

Ci sono due modi per fornire l'access token Google:

- **Accesso dal browser** (consigliato): `pynteracta auth login --google` esegue una volta
  l'accesso con Google, salva la sessione nel portachiavi di sistema e da quel momento la CLI e
  la libreria rinnovano da sole l'access token Google.
- **Token statico**: ottieni da te un access token Google e lo passi a ogni sessione
  (`--google-token`, `PYNTERACTA_GOOGLE_OAUTH2_TOKEN`, `google_token` o
  `google_token_provider`).

In entrambi i casi la libreria lo scambia con Interacta:

```
POST {base_url}/portal/api/core/auth/create-access-token-by-google-oauth2-access-token-credentials
content-type: application/json

{"googleOAuth2Token": "<Google access token>"}
```

L'access token di Interacta restituito è messo in cache e rinnovato esattamente come nel flusso
del service account, e inviato come `Authorization: Bearer <token>`.

### Attraverso il server MCP di rete { #through-the-network-mcp-server }

Quando la tua organizzazione gestisce il [server MCP di rete](../guides/mcp-network-server.md), non
accedi affatto con pynteracta: il tuo client MCP (Claude Code direttamente, Claude Desktop
attraverso `pynteracta mcp bridge`) ti fa accedere attraverso il server, con il client OAuth
"Web" dell'organizzazione e il tuo account Google, e il server scambia il tuo token Google con
Interacta a ogni tua richiesta. Vedi [Collegarsi al server MCP di rete](../guides/mcp-bridge.md).

### Accesso dal browser { #sign-in-from-the-browser }

**Requisiti**

- L'extra `google`, che porta il supporto al portachiavi di sistema:
  ```bash
  pip install "pynteracta[google]"
  ```
- Un portachiavi di sistema: il Portachiavi di macOS o la Gestione credenziali di Windows
  (supportati); su Linux funzionano anche il Secret Service (GNOME Keyring) o KWallet. Senza un
  portachiavi, o con un backend che conserva i segreti in un file in chiaro, l'accesso è
  rifiutato e resta disponibile il token statico.
- Un **client OAuth di tipo "Desktop app"** creato dalla tua organizzazione (vedi sotto). Il suo
  id va nel profilo (`google_client_id`); il suo client secret è chiesto una volta e conservato
  nel portachiavi di sistema. Nessun client OAuth è distribuito con `pynteracta`.

**Primo accesso**

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-id 000000000000-example.apps.googleusercontent.com
```

Il comando controlla il client id, l'extra e il portachiavi di sistema prima di qualunque
chiamata di rete, poi:

1. chiede il client secret con un prompt nascosto, se il portachiavi non lo ha ancora
   (`--client-secret-stdin` invece lo legge dalla prima riga dello standard input, per gli
   script);
2. apre nel browser la pagina di consenso di Google (scope `email`, PKCE) e attende fino a 300
   secondi (`--login-timeout`) la risposta su un indirizzo `127.0.0.1`; se il browser non si
   apre l'URL viene stampato, e `--no-browser` lo stampa senza aprire nulla;
3. scambia il token Google con Interacta e stampa `✓ Authenticated as: <name>`;
4. solo allora salva: nel profilo `auth_method = "google_oauth2"`, i dati di connessione e
   `google_client_id`; nel portachiavi di sistema la sessione (refresh token, email
   dell'account Google, data dell'accesso) e il client secret.

**Usare il file JSON del client**

La console di Google Cloud permette di scaricare il client OAuth come file JSON
(`client_secret_<id>.json`). Passalo con `--google-client-file` al posto di
`--google-client-id` e del prompt:

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-file ~/Downloads/client_secret_000000000000-example.apps.googleusercontent.com.json
```

Il client id va nel profilo e il client secret nel portachiavi di sistema, come sopra, e solo se
l'accesso riesce; il segreto del file sostituisce quello eventualmente salvato. Il percorso non
viene salvato e `pynteracta` non modifica il file: **cancellalo dopo l'accesso**, perché contiene
il segreto in chiaro. Sono accettati solo i client "Desktop app" (un file con una sezione `web` è
rifiutato con exit code `2`); il file non si può combinare con `--client-secret-stdin` né con un
`--google-client-id` diverso. Da Python: `google_login.login("prod", client_file=path)`.

Se un passo qualunque fallisce (consenso negato, timeout, client secret sbagliato, account non
collegato a un utente Interacta) non viene salvato nulla. Senza `--profile` si usa il profilo
corrente di `config.toml`, lo stesso che leggono gli altri comandi. Un nuovo accesso sostituisce
la sessione precedente del profilo e scarta il token di Interacta in cache.

**Dopo l'accesso**

Ogni comando, e `InteractaClient(profile_name=...)` da Python, usa la sessione salvata: quando il
token di Interacta manca o sta per scadere, la libreria chiede a Google un nuovo access token con
il refresh token e ripete lo scambio, senza aprire il browser.

- La sessione appartiene a un profilo **e** a un tenant: non viene mai usata verso un altro host,
  nemmeno se l'indirizzo del profilo viene cambiato o sostituito con `--base-url`.
- Il client secret appartiene al client OAuth: i profili che usano lo stesso `google_client_id`
  (produzione e certificazione, per esempio) lo condividono e lo chiedono una volta sola.
- Precedenza: un `google_token` / `google_token_provider` esplicito vince su
  `PYNTERACTA_GOOGLE_OAUTH2_TOKEN`, che vince sulla sessione salvata. Un client costruito con il
  solo `base_url` non legge mai il portachiavi di sistema.

Quando la sessione non si può usare, la libreria non riapre mai il browser da sola: solleva
`AuthenticationError` (exit code `3` nella CLI) chiedendo di eseguire di nuovo
`pynteracta auth login --google` (nessuna sessione, oppure Google ha risposto `invalid_grant`
perché la sessione è stata revocata o è scaduta), o di accedere di nuovo con
`--replace-client-secret` (Google ha risposto `invalid_client`, per esempio perché il client
secret è stato cambiato). Un errore di rete o un timeout verso Google solleva `TransportError`
(exit code `7`) e lascia la sessione al suo posto.

**Stato, uscita e revoca**

```bash
pynteracta auth status            # profilo, tenant, metodo, sessione, account: niente rete, niente segreti
pynteracta auth status --check    # accede anche e mostra l'identità (exit 3 se fallisce)
pynteracta auth logout            # rimuove il token in cache e la sessione salvata (offline)
pynteracta auth logout --forget-client-secret   # rimuove anche il client secret
pynteracta auth logout --revoke   # prima revoca la sessione presso Google, poi la rimuove
```

!!! warning "La revoca vale per account e client"
    `--revoke` ritira il consenso dato al client OAuth: chiude anche le sessioni dello stesso
    account Google con lo stesso client su altri profili e su altre macchine. Un semplice
    `auth logout` rimuove solo la sessione locale.

**Da Python**

```python
from pynteracta import google_login
from pynteracta.client import InteractaClient

result = google_login.login(
    "prod",
    client_secret="GOCSPX-example-not-a-secret",  # omettilo per usare quello del portachiavi
    on_auth_url=print,  # chiamata quando il browser non si può aprire
)
print(result.user_name)

with InteractaClient(profile_name="prod") as client:  # usa la sessione salvata
    me = client.users.me()

print(google_login.status("prod").google_session)
google_login.logout("prod")
```

Nessuna di queste funzioni scrive sullo standard output. Le loro righe di log passano da
`structlog` e seguono la configurazione del tuo programma: se `structlog` non è configurato
finiscono sullo standard output, quindi configura il logging prima della prima chiamata, per
esempio con `pynteracta.logging.setup_default_logging()`, che scrive sullo standard error (vedi
[Logging](../usage/logging.md)). Vedi il [riferimento dell'API](../api/google_login.md).

**Creare il client OAuth (una volta per organizzazione)**

Nella console di Google Cloud della tua organizzazione Workspace:

1. crea (o scegli) un progetto e configura la schermata di consenso OAuth come **Internal**,
   così possono accedere solo gli account del tuo dominio; l'unico scope necessario è `email`;
2. crea un ID client OAuth di tipo **Desktop app**;
3. distribuisci il client id (non è un segreto) e il client secret alle persone che accedono,
   oppure il file JSON scaricato per `--google-client-file`; il segreto si inserisce una volta e
   resta nel portachiavi di sistema di ciascuno.

**Segreti**

Refresh token e client secret stanno solo nel portachiavi di sistema, mai in `config.toml`, in un
file, sulla riga di comando o nei log. Le chiamate agli endpoint di Google (token, userinfo,
revoca) compaiono nell'audit log e raggiungono gli hook con metodo, URL e stato, ma mai con i
loro body, nemmeno con `audit_log_bodies` e `audit_log_raw`. L'email dell'account Google è
mostrata solo da `auth status` e mai registrata nei log.

### Token statico { #static-token }

```python
from pynteracta.client import InteractaClient

# Token statico:
client = InteractaClient(
    base_url="https://interacta.example.it",
    google_token="ya29.<your-google-access-token>",
)

# Oppure fornisci una funzione che restituisce un token Google fresco quando serve (per esempio
# la tua logica di rinnovo). Si può impostare uno solo tra google_token e google_token_provider.
client = InteractaClient(
    base_url="https://interacta.example.it",
    google_token_provider=lambda: get_google_access_token(),
)
```

```bash
# Prima serve un URL base risolvibile (profilo, PYNTERACTA_BASE_URL o l'opzione globale --base-url).
# Token dalla variabile d'ambiente (mai scritto su disco):
export PYNTERACTA_GOOGLE_OAUTH2_TOKEN="ya29.<your-google-access-token>"
pynteracta --base-url https://interacta.example.it auth login --google --profile myprofile

# Oppure passalo in modo esplicito:
pynteracta --base-url https://interacta.example.it auth login --google-token "ya29.<...>"
```

Con un token statico `auth login --google` salva nel profilo solo `auth_method = "google_oauth2"`
e non tocca il portachiavi di sistema; l'**access token Google non viene mai scritto in
`config.toml`**. Forniscilo a ogni sessione con `PYNTERACTA_GOOGLE_OAUTH2_TOKEN` o
`--google-token`. Le opzioni dell'accesso dal browser (`--google-client-id`,
`--google-client-file`, `--client-secret-stdin`, `--replace-client-secret`, `--no-browser`,
`--login-timeout`) non si possono combinare con un token statico.

Il token può essere generato da qualunque meccanismo standard di Google OAuth2, purché includa lo
scope `email` e appartenga a un'identità Google collegata a Interacta: il
[Google OAuth2 Playground](https://developers.google.com/oauthplayground) (seleziona lo scope
`email` e copia l'access token), `gcloud auth print-access-token` con credenziali che portano lo
scope `email`, o un tuo client OAuth. Gli access token Google durano circa un'ora; quando il
token di Interacta ricavato da un token statico scade, `pynteracta` scambia di nuovo lo stesso
token Google, quindi devi fornirne uno fresco (per esempio con `google_token_provider`).

### Usare il login Google da un altro pacchetto { #using-the-google-login-from-another-package }

Un altro pacchetto Python può riusare questo accesso per autenticare una persona della tua
organizzazione presso un servizio Google diverso da Interacta (BigQuery, per esempio). Dipende da
`pynteracta[google]` e usa solo i nomi elencati nel [riferimento dell'API](../api/google_session.md),
che sono un'interfaccia pubblica e stabile. Il client OAuth resta il client "Desktop app"
dell'organizzazione: `pynteracta` non ne distribuisce mai uno.

Cosa decide il pacchetto chiamante:

- **Gli scope.** Il consenso chiede esattamente gli `scopes` che passi, in quell'ordine, e
  nient'altro; senza, solo `email`. Aggiungi tu `email` se vuoi l'email dell'account: con scope
  che non permettono di leggerla l'accesso riesce comunque, con un account sconosciuto. Il
  risultato riporta gli scope concessi da Google, scritti come li scrive Google: se bastano lo
  verifichi tu.
- **Dove sta la sessione.** L'accesso non salva nulla. Il salvataggio è un passo separato, così
  puoi prima convalidare l'account con il tuo servizio e salvare solo se riesce. Nel
  portachiavi di sistema scegli tu il nome del servizio e il nome della voce; le voci di un
  servizio non sono visibili da un altro, `pynteracta` compreso. Il nome della voce compare nei
  log, quindi tienine fuori i dati personali.
- **Le indicazioni nei messaggi di errore.** Passa un `LoginHints` con le tue istruzioni (come
  accedere di nuovo, come sostituire il client secret, cosa installare, cosa usare senza un
  portachiavi): i messaggi le riportano. Senza indicazioni un messaggio descrive il problema e
  non cita nessun comando e nessun pacchetto.
- **Dove vanno le righe di log.** Le funzioni non scrivono mai sullo standard output, ma le loro
  righe di log passano da `structlog` e seguono la configurazione del tuo programma: se
  `structlog` non è configurato finiscono sullo standard output, mescolate al tuo output.
  Configura il logging prima della prima chiamata, con la tua configurazione di `structlog` o con
  `pynteracta.logging.setup_default_logging()`, che scrive sullo standard error (vedi
  [Logging](../usage/logging.md)).

**Accesso dal browser, poi salvataggio**

```python
from pynteracta import google_oauth, google_session, keychain
from pynteracta.logging import setup_default_logging

setup_default_logging()  # righe di log sullo standard error, non sullo standard output

CLIENT_ID = "000000000000-example.apps.googleusercontent.com"
CLIENT_SECRET = "GOCSPX-example-not-a-secret"
SCOPES = ["email", "https://www.googleapis.com/auth/bigquery.readonly"]
HINTS = google_oauth.LoginHints(
    login="run `example-tool login` again.",
    replace_secret="run `example-tool login --new-secret` with the current client secret.",
    install_keyring='install "example-tool[keychain]".',
    no_keychain="set EXAMPLE_TOOL_TOKEN instead.",
)

kc = keychain.open_service_keychain(
    "example-tool", install_hint=HINTS.install_keyring, unavailable_hint=HINTS.no_keychain
)

with google_oauth.google_transport(user_agent="example-tool") as transport:
    signed = google_session.sign_in(
        transport,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        scopes=SCOPES,
        on_auth_url=print,  # chiamata quando il browser non si può aprire
        hints=HINTS,
    )
    # Qui convalida l'account con il tuo servizio: non è ancora stato salvato nulla.
    google_session.save_session(kc, "session:default", signed)
    google_session.save_client_secret(kc, CLIENT_ID, CLIENT_SECRET)

    # Più tardi, senza browser: una richiesta a Google, mai ripetuta.
    tokens = google_session.renew_session(
        transport, kc, "session:default", client_id=CLIENT_ID, hints=HINTS
    )

print(google_session.session_status("example-tool", "session:default", hints=HINTS))
```

`session_status` legge la voce senza rete e senza segreti; `renew_session` restituisce l'access
token con gli scope concessi e la sua durata, e salva il refresh token se Google lo ha
sostituito.

**Accesso su una macchina senza browser**

Su un server la persona dà il consenso dal browser di un'altra macchina e incolla l'indirizzo a
cui Google ha mandato quel browser. Su quell'indirizzo non è in ascolto nulla, quindi il browser
mostra un errore di connessione: è previsto, la barra degli indirizzi contiene ciò che serve.

```python
from pynteracta import google_oauth, google_session

CLIENT_ID = "000000000000-example.apps.googleusercontent.com"
CLIENT_SECRET = "GOCSPX-example-not-a-secret"

manual = google_session.begin_manual_sign_in(client_id=CLIENT_ID, scopes=["email"])
print(manual.auth_url)  # la persona lo apre in un browser su un'altra macchina
pasted = input("Paste the address the browser was sent to: ")

code = google_oauth.read_redirect_url(
    pasted, redirect_uri=manual.redirect_uri, state=manual.pkce.state
)
with google_oauth.google_transport(user_agent="example-tool") as transport:
    signed = google_session.complete_sign_in(
        transport,
        code=code,
        verifier=manual.pkce.verifier,
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        redirect_uri=manual.redirect_uri,
    )
```

`read_redirect_url` non fa richieste ed esegue gli stessi controlli del flusso dal browser:
l'indirizzo deve essere quello atteso, lo `state` deve essere quello di questo accesso, Google
non deve segnalare un errore e il codice deve esserci; altrimenti solleva `AuthenticationError`
con il motivo. L'indirizzo incollato porta l'authorization code: trattalo come un segreto, e non
registrarlo nei log né ristamparlo. `pynteracta` non lo riporta mai in un errore.

**Rimuovere o revocare**

`delete_session` rimuove la tua voce, offline, e lascia al suo posto il client secret.
`revoke_session` chiede prima a Google di revocare, poi rimuove comunque la voce e risolleva
l'errore di una revoca non riuscita.

!!! warning "La revoca raggiunge anche le altre sessioni"
    `revoke_session` ritira il consenso dato al client OAuth, quindi chiude anche le sessioni
    dello stesso account Google conservate da altri pacchetti (`pynteracta` compreso) e su altre
    macchine con lo stesso client; a queste viene chiesto di accedere di nuovo al rinnovo
    successivo. Per rimuovere solo la tua sessione usa `delete_session`.

**Conservare la sessione altrove**

`pynteracta` conserva le sessioni solo nel portachiavi di sistema: un portachiavi assente, o uno
che tiene le voci in un file in chiaro, è rifiutato per ogni servizio, senza ripieghi. Un
pacchetto che ha bisogno di un altro posto (un file con permessi stretti su un server, per
esempio) prende il refresh token dal risultato dell'accesso, lo conserva secondo le proprie
regole e rinnova con `google_oauth.refresh_access_token`, che accetta refresh token, client id e
client secret come valori semplici.

**Segreti e log**

Le stesse garanzie dell'accesso di `pynteracta`, qualunque cosa scelga il chiamante per hook e
audit: le chiamate a Google compaiono in log, audit log e hook con metodo, URL e stato e mai con
i loro body; refresh token, authorization code, verificatore PKCE, client secret, access token e
l'indirizzo incollato non compaiono mai in log, audit log, hook o messaggi delle eccezioni;
l'email dell'account non viene mai registrata nei log.

## Cache del token { #token-cache }

### Cache su file (predefinita) { #file-cache-default }

- Posizione: `{token_cache_dir}/{key}.token.json`, dove `{key}` è
  `<sha256(api_base)[:16]>-<identity>`; l'identità è il `client_id` del service account nel
  flusso del service account, e il nome del profilo nel flusso Google OAuth2.
- **La chiave è legata al tenant.** I valori di `client_id` sono piccoli interi assegnati dal
  produttore e un tenant di certificazione è spesso un clone della produzione, quindi due profili
  che puntano a host diversi possono avere legittimamente lo stesso id. Includere nella chiave
  l'hash della base dell'API tiene distinti i loro file di cache, così un bearer token di
  produzione non viene mai riusato verso un host di staging. Ogni file di cache registra anche
  l'`api_base` per cui è stato scritto e viene ignorato se caricato per una base diversa.

!!! note "Aggiornamento alla v0.9.3"
    La chiave della cache è cambiata nella v0.9.3, quindi i file di cache scritti dalle versioni
    precedenti non corrispondono più e ogni profilo si autentica di nuovo **una volta** al primo
    uso. Non c'è nulla da ripulire: i file vecchi semplicemente non vengono più letti (cancellali
    se vuoi recuperare lo spazio). I file scritti dalla v0.9.2 e precedenti non hanno `api_base`
    e quel controllo li accetta ancora, quindi anche tornare a una versione precedente funziona.
- Cartella predefinita: `~/.config/pynteracta/tokens/` (Linux/macOS, XDG; rispetta
  `XDG_CONFIG_HOME`). Windows: `%LOCALAPPDATA%\pynteracta\pynteracta\tokens\`.
- Permessi del file: `0o600`; della cartella: `0o700`.

#### POSIX (Linux/macOS) { #posix-linuxmacos }

La libreria impone `0o600` sul file di cache e `0o700` sulla cartella. Se in lettura il modo del
file è diverso da `0o600` (per esempio leggibile da tutti), la libreria solleva un errore e si
rifiuta di caricare il token in cache.

#### Windows { #windows }

I modi POSIX (`os.chmod`) non valgono su Windows. La libreria emette un avviso una tantum (evento
`token_cache.windows_permissions` sul logger `pynteracta.auth`) che raccomanda la cache in
memoria a chi ha bisogno di una protezione forte dei dati a riposo.

### Cache in memoria { #memory-cache }

I token restano solo dentro il processo in esecuzione, senza scritture su disco. Il tipo di cache
si sceglie sul `Profile` (`token_cache = "memory"` in `config.toml`,
`PYNTERACTA_TOKEN_CACHE=memory`, o l'opzione della CLI `--token-cache memory`); il costruttore di
`InteractaClient` non ha un argomento `token_cache`.

```python
from pathlib import Path

from pynteracta.client import InteractaClient
from pynteracta.config import Profile

profile = Profile(
    base_url="https://interacta.example.it",
    service_account_key=Path("sa.json"),
    token_cache="memory",
)
client = InteractaClient(profile=profile)
```

Senza un profilo, un client costruito con `base_url=` + `credentials=` usa sempre la cache in
memoria.

## Header Authorization { #authorization-header }

L'header `Authorization` è inviato come `Bearer <token>` (`auth_scheme="Bearer"` predefinito su
`HttpTransport`). Corrisponde allo schema di autenticazione documentato dal produttore.
