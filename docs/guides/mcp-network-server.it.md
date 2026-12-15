# Server MCP di rete { #network-mcp-server }

`pynteracta mcp serve --transport http` esegue lo stesso server MCP di quello
[locale](mcp-server.md), ma via HTTP, dentro la rete della tua organizzazione. I colleghi usano
Interacta da Claude **con i propri permessi** senza installare né configurare pynteracta e senza
mai ricevere il client secret OAuth: ogni persona accede con il proprio account Google attraverso
il server, e il server agisce con l'identità di quella persona.

Questa pagina è per chi gestisce il servizio. I colleghi leggono
[Collegarsi al server MCP di rete](mcp-bridge.md).

!!! warning "Non pensato per internet"
    Il server di rete è progettato per una rete interna, dietro TLS. Non è pensato per essere
    raggiungibile da internet (claude.ai sul web, app mobili).

!!! note "Una decisione dell'organizzazione"
    Attraverso il server, gli strumenti leggono dal tenant post, commenti, task, nomi ed email con
    i permessi di ciascuna persona, e quei dati raggiungono il client MCP della persona e il
    fornitore del modello che sta dietro, esattamente come con il server locale. Attivare il
    server di rete è una decisione dell'organizzazione su quel trattamento, non della singola
    persona.

!!! warning "Contenuto scritto da altri"
    I post e i commenti che il server restituisce possono contenere testo scritto per guidare il
    modello. Il rischio principale è che il modello invii altrove con un altro strumento ciò che ha
    letto e, con le scritture accese, che scriva perché un post glielo chiede. Condividi con i tuoi
    colleghi le impostazioni del client descritte in
    [Ridurre il rischio di istruzioni nascoste nel contenuto](mcp-server.md#reduce-the-risk-of-instructions-hidden-in-the-content).

---

## Cosa fa { #what-it-does }

- **Gli stessi strumenti del server locale**, con gli stessi argomenti, risultati ed errori: gli
  strumenti di lettura sempre, e i [gruppi di scrittura](#writes) che accendi per tutti.
- **Solo identità personale**: il server è un resource server OAuth e un proxy verso Google per il
  client OAuth "Web" dell'organizzazione (scope `openid` ed `email`). Un profilo con un service
  account viene rifiutato all'avvio.
- **Nessuna allowlist di persone**: chiunque abbia un account del Google Workspace
  dell'organizzazione può accedere (l'app OAuth è "Internal"); ciò che vede lo decidono i suoi
  permessi su Interacta.
- **Una sessione per persona**, in memoria: un client Interacta e una cache del token per
  persona. Il token di una persona non serve mai la richiesta di un'altra. Le chiamate di una
  persona vanno una alla volta, quelle di persone diverse in parallelo.

## Installazione { #install }

Il server di rete e il [ponte](mcp-bridge.md) fanno parte dello stesso extra `mcp` del server
locale:

```bash
uv pip install "pynteracta[mcp]"
```

Linux è il sistema consigliato per il servizio: su Windows i controlli dei permessi sui file dei
segreti e sulla cartella di stato non vengono applicati (il server lo segnala con un avviso).

## Prima di iniziare { #before-you-start }

### 1. Un nome host e TLS { #1-a-host-name-and-tls }

Google accetta il redirect OAuth solo su `https` e su un nome con un dominio pubblico. Dai al
server un nome sotto un dominio di tua proprietà (per esempio `mcp.example.org`), risolto dal tuo
DNS interno all'indirizzo del server, e un certificato per quel nome.

TLS può essere terminato:

- **dal server stesso**, con `--tls-cert-file` (la catena completa: certificato e intermedi) e
  `--tls-key-file`. I client allora si collegano direttamente al server, che quindi deve
  ascoltare sull'interfaccia di rete (`--host 0.0.0.0`, o l'indirizzo interno) invece che sul
  predefinito `127.0.0.1`. Un utente non privilegiato non può ascoltare sulla porta `443`: usa
  un'altra porta (per esempio `--port 8443`, da mettere nell'URL pubblico e nel redirect URI)
  oppure concedi la capability nella unit del servizio
  (`AmbientCapabilities=CAP_NET_BIND_SERVICE`); oppure
- **da un reverse proxy** davanti al server (nginx, Caddy, Traefik…), con il server in ascolto in
  HTTP semplice su `127.0.0.1`. Il proxy deve inoltrare l'header `Host` originale: il server
  accetta solo richieste per l'host del suo URL pubblico.

L'**URL pubblico** è l'indirizzo che usano i client e Google, per esempio
`https://mcp.example.org`. Un URL pubblico in semplice `http://` è accettato solo su `localhost` e
`127.0.0.1`, per le prove.

### 2. Il client OAuth "Web" { #2-the-oauth-web-client }

Nella console Google Cloud dell'organizzazione, crea un client OAuth di tipo **Web application**
(non "Desktop", che usa l'accesso locale), in un'app di tipo **Internal**. Redirect URI
autorizzato:

```text
https://mcp.example.org/auth/callback
```

Annota il client id; il client secret va in un file (passo successivo).

### 3. Segreti, solo in file { #3-secrets-in-files-only }

Il server legge tre segreti, **solo da file** leggibili soltanto dall'utente del servizio
(modo `600`): non c'è opzione, variabile d'ambiente o chiave di `config.toml` che accetti il
valore di un segreto.

| Segreto | Impostazione | Note |
|---|---|---|
| Client secret del client "Web" | `client_secret_file` | Come lo mostra la console |
| Chiave del server | `server_key_file` | Almeno 32 byte casuali |
| Chiave privata TLS | `tls_key_file` | Solo con TLS nel server |

Crea la chiave del server con strumenti standard:

```bash
openssl rand -out /etc/pynteracta/server.key 32
chmod 600 /etc/pynteracta/server.key
```

La **chiave del server** è l'unico materiale da cui il server deriva, con etichette distinte, la
chiave di cifratura del suo stato, la chiave di firma dei token che emette ai client e la chiave
dell'identificativo opaco della persona nei log. Non viene mai derivata dal client secret:
cambiare il client secret lascia lo stato leggibile.

### 4. La cartella di stato { #4-the-state-directory }

Il server conserva lo stato del proxy OAuth (registrazioni dei client, refresh token Google delle
persone, token emessi ai client, scelte di consenso) in file sotto la **cartella di stato**,
cifrati con una chiave derivata dalla chiave del server. Predefinita: `mcp-server` nella cartella
dei dati utente di pynteracta. La cartella deve avere modo `700`; se manca, il server la crea
così.

Grazie a questo stato le persone continuano a lavorare attraverso riavvii e aggiornamenti del
server senza dover accedere di nuovo.

## Impostazioni { #settings }

Ogni impostazione si può dare come opzione di `mcp serve`, come variabile d'ambiente
`PYNTERACTA_MCP_<NAME>`, o come chiave della tabella `[mcp_server]` di `config.toml`, con
precedenza opzione > variabile > file > predefinito.

| Impostazione | Opzione | Predefinito |
|---|---|---|
| `profile` | `--profile` | il profilo corrente |
| `host` | `--host` | `127.0.0.1` |
| `port` | `--port` | `8765` |
| `public_url` | `--public-url` | obbligatoria |
| `web_client_id` | `--web-client-id` | obbligatoria |
| `client_secret_file` | `--client-secret-file` | obbligatoria |
| `server_key_file` | `--server-key-file` | obbligatoria |
| `state_dir` | `--state-dir` | `mcp-server` nella cartella dei dati utente |
| `tls_cert_file`, `tls_key_file` | `--tls-cert-file`, `--tls-key-file` | nessuno: HTTP semplice |
| `session_idle_timeout` | `--session-idle-timeout` | `3600` secondi |
| `max_sessions` | `--max-sessions` | `200` |
| `rate_limit` | `--rate-limit` | `60` chiamate di strumenti per persona al minuto |
| `client_registration_ttl` | `--client-registration-ttl` | `2592000` secondi (30 giorni); al massimo `315360000` (10 anni) |
| `enable_writes` | `--enable-writes` | nessuno: sola lettura |
| `write_communities` | `--write-communities` | nessuna |
| `max_writes` | `--max-writes` | `20` scritture per persona, task compresi |
| `dry_run_writes` | `--dry-run-writes` | `false` |

Dal profilo il server prende solo l'indirizzo del tenant, il base path, la versione dell'API e il
timeout; le credenziali del profilo non vengono usate.

```toml
[profiles.tenant]
base_url = "https://interacta.example.it"
auth_method = "google_oauth2"

[mcp_server]
profile = "tenant"
public_url = "https://mcp.example.org"
web_client_id = "000000000000-example.apps.googleusercontent.com"
client_secret_file = "/etc/pynteracta/client_secret"
server_key_file = "/etc/pynteracta/server.key"
state_dir = "/var/lib/pynteracta/mcp-server"
```

Una chiave sconosciuta in `[mcp_server]` ferma il server all'avvio; gli altri comandi della CLI
ignorano la tabella.

## Scritture { #writes }

Senza impostazioni di scrittura il server di rete è in sola lettura. I gruppi di scrittura,
l'allowlist delle community, il tetto alle scritture e la modalità dry run funzionano
come sul [server locale](mcp-server.md#writes); qui li decide chi gestisce il servizio e valgono
per tutti quelli che accedono, ognuno dei quali scrive con i propri permessi su Interacta. Si
danno come le altre impostazioni:

| Impostazione | Variabile | In `[mcp_server]` |
|---|---|---|
| `enable_writes` | `PYNTERACTA_MCP_ENABLE_WRITES=comments,posts` | `enable_writes = ["comments", "posts"]` |
| `write_communities` | `PYNTERACTA_MCP_WRITE_COMMUNITIES=12,13` | `write_communities = [12, 13]` |
| `max_writes` | `PYNTERACTA_MCP_MAX_WRITES=10` | `max_writes = 10` |
| `dry_run_writes` | `PYNTERACTA_MCP_DRY_RUN_WRITES=true` (solo `true` o `false`) | `dry_run_writes = true` |

È accettato anche `--enable-task-writes`, che equivale a `tasks`. `comments`, `posts` e
`workflow` richiedono `write_communities`: senza, il server non si avvia.

Il tetto alle scritture copre tutti i gruppi accesi, task compresi, con un solo contatore. Si
conta **per persona**, in memoria: riparte dopo
`session_idle_timeout` senza alcuna chiamata di strumenti da parte di quella persona, quindi un
modello che continua a chiamare resta bloccato finché la persona non fa una pausa. Non lo
azzerano la chiusura della sessione di una persona per fare spazio ad altre, la riconnessione di
un client o un nuovo accesso del ponte; lo azzera il riavvio del server.

Prima di accendere le scritture per tutti, leggi gli avvisi del server locale sul
[contenuto scritto da altri](mcp-server.md#what-you-should-know-before-enabling-it) e su
[chi riceve una notifica](mcp-server.md#who-is-notified), e parti con `dry_run_writes` su una
community.

### Controlli all'avvio { #startup-checks }

Il server rifiuta di avviarsi, con codice di uscita `2` e il motivo sullo standard error, prima di
aprire la porta, quando:

- il profilo usa un service account;
- un gruppo di scrittura è sconosciuto, un id di community o il tetto alle scritture non è un
  numero intero di almeno 1, `dry_run_writes` non è un booleano, oppure `comments`, `posts` o
  `workflow` sono accesi senza `write_communities`;
- il profilo attiva `audit_log_bodies` o `audit_log_raw` (registrerebbero i dati delle persone o
  token non redacted);
- l'URL pubblico non è `https` fuori da `localhost` / `127.0.0.1`;
- manca un'impostazione obbligatoria;
- un file di segreto manca, è vuoto, non è leggibile dall'utente del servizio o è leggibile da
  altri, oppure la chiave del server è più corta di 32 byte;
- il certificato TLS manca o non è leggibile;
- un'impostazione numerica non è un numero, è un booleano, è una frazione dove serve un numero
  intero (porta, sessioni, rate limit), non è finita (`nan`, `inf`) o è fuori
  intervallo;
- la cartella di stato è leggibile da altri;
- è indicato solo uno tra certificato e chiave TLS.

I messaggi nominano il file o l'impostazione, mai il contenuto di un segreto. L'avvio del server
non fa richieste di rete e non apre mai il browser.

## Eseguirlo come servizio { #run-it-as-a-service }

Un esempio di unit systemd, con i segreti consegnati come credenziali di systemd:

```ini
[Unit]
Description=pynteracta network MCP server
After=network-online.target

[Service]
User=pynteracta
LoadCredential=client_secret:/etc/pynteracta/client_secret
LoadCredential=server.key:/etc/pynteracta/server.key
ExecStart=/opt/pynteracta/bin/pynteracta mcp serve --transport http \
    --client-secret-file ${CREDENTIALS_DIRECTORY}/client_secret \
    --server-key-file ${CREDENTIALS_DIRECTORY}/server.key
StateDirectory=pynteracta
StateDirectoryMode=0700
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Le altre impostazioni vengono dalla tabella `[mcp_server]` del `config.toml` dell'utente del
servizio (con `state_dir = "/var/lib/pynteracta/mcp-server"`).

## Sessioni e limiti { #sessions-and-limits }

- La sessione di una persona (client Interacta e cache del token, in memoria) viene chiusa dopo
  `--session-idle-timeout` secondi senza chiamate; oltre `--max-sessions` sessioni viene chiusa
  quella usata meno di recente. Chiudere una sessione non fa uscire la persona: alla chiamata
  successiva il token Google viene scambiato di nuovo con Interacta. Una sessione in uso non viene
  mai chiusa.
- Oltre `--rate-limit` chiamate di strumenti al minuto, la chiamata di una persona restituisce un
  errore `rate_limited` che dice di aspettare; le altre persone non ne risentono. Il server non
  ripete mai le chiamate.
- Il server verifica con Google il token Google di ogni persona e ricorda una verifica riuscita
  per 5 minuti (mai oltre la scadenza del token), così la maggior parte delle richieste non
  raggiunge Google. Una persona che revoca l'accesso dell'app dal proprio account Google viene
  esclusa entro 5 minuti.
- Quando Google non risponde in tempo alla verifica, non è raggiungibile o risponde con un errore
  del server, la richiesta riceve `503` con `Retry-After: 30` e un messaggio che dice di
  riprovare, non `401`: il client non chiede alla persona di accedere di nuovo. Un token che
  Google rifiuta riceve comunque `401`.
- Lo stesso vale quando un client rinnova i propri token (`POST /token`) e Google non risponde:
  la risposta è `503` con `Retry-After: 30` e l'errore OAuth `temporarily_unavailable`, e il
  refresh token del client resta valido per un nuovo tentativo. Il ponte conserva i propri token
  e riprova alla chiamata successiva; un client che accede di nuovo dopo qualsiasi rinnovo fallito
  non può essere aiutato dal server.
- Le chiamate a Google (accesso, rinnovo e verifica del token) rispettano il proxy HTTP
  dell'ambiente del servizio (`HTTPS_PROXY`), se il server raggiunge internet attraverso un
  proxy.

## Log { #logs }

- L'access log di uvicorn è spento: registrerebbe la query di `/auth/callback`, che porta
  l'authorization code e lo `state`. Al suo posto il server scrive una riga per richiesta sullo
  standard error, `mcp.http.request`, con metodo, percorso **senza query**, stato, durata e, per
  una richiesta autenticata, l'**identificativo opaco** della persona.
- L'identificativo opaco sono i primi 12 caratteri di un HMAC-SHA256 del `sub` Google della
  persona, con la chiave del server: stabile tra un riavvio e l'altro con la stessa chiave, non
  reversibile senza di essa. Le persone non compaiono mai nei log con nome, email o `sub`.
- Bearer token, token Google, authorization code, `state`, refresh token, client secret e chiave
  del server non raggiungono mai alcun log. I messaggi di FastMCP, dell'SDK MCP e di uvicorn sono
  tenuti a `WARNING` o superiore, senza traceback, con gli argomenti sostituiti da `***` e
  redacted.
- Ogni scrittura di uno strumento lascia una riga `mcp.write` a livello `INFO`, come sul
  [server locale](mcp-server.md#keep-a-trace-the-write-trace): strumento, gruppo, esito e gli id
  di Interacta coinvolti, mai contenuti. Qui la riga porta anche `person`, lo stesso
  identificativo opaco della riga `mcp.http.request` di quella richiesta, così le scritture di una
  persona si possono seguire senza sapere chi è.
- `GET /health` risponde `200` con `{"status": "ok"}` e nient'altro, senza autenticazione; non fa
  richieste a Google né a Interacta. Usalo per il monitoraggio e per il reverse proxy.

## Registrazioni dei client e pulizia dello stato { #client-registrations-and-state-cleanup }

- Un client MCP si registra presso il server prima del primo accesso; la registrazione non
  richiede autenticazione. Una registrazione dura `client_registration_ttl` secondi (30 giorni
  per impostazione predefinita) dall'ultima volta in cui quel client ha ottenuto dei token: ogni
  scambio di codice e ogni rinnovo dei token sposta in avanti la scadenza. Una registrazione che
  non riceve token per tutto quel tempo non è più valida.
- Tieni `client_registration_ttl` ben al di sopra della durata degli access token (circa un'ora):
  con un valore più basso la registrazione di un client in uso scade tra due rinnovi dei token e
  la persona deve accedere di nuovo ogni volta. Sotto le due ore il server si avvia con l'avviso
  `mcp.client_registration_ttl_short`; oltre i dieci anni (`315360000`) rifiuta di avviarsi, con
  codice di uscita `2`.
- Un client la cui registrazione è scaduta si registra di nuovo e la persona accede di nuovo dal
  browser, una volta. Il [ponte](mcp-bridge.md#claude-desktop-use-the-bridge) lo fa da solo.
- All'avvio, e poi ogni ora mentre è in esecuzione, il server elimina dalla cartella di stato i
  file delle voci scadute (registrazioni, transazioni di accesso, codici, token). Una voce non
  scaduta non viene mai toccata. Il primo passaggio gira in background: il server risponde mentre
  è ancora in corso, per quanto grande sia la cartella. Un errore della pulizia non ferma il
  server: lascia l'avviso `mcp.state_cleanup_failed` con il tipo dell'errore.
- Dopo un aggiornamento da una versione senza la scadenza, le registrazioni già salvate ricevono
  la durata configurata al primo avvio (`mcp.state_registrations_expiring`, con il loro numero):
  i client che le usano non si accorgono di nulla, quelle abbandonate spariscono alla scadenza. Le
  voci che la chiave del server non riesce a leggere restano come sono
  (`mcp.state_registrations_unreadable`).

## Riavvii e rotazione delle chiavi { #restarts-and-key-rotation }

- **Riavvio o aggiornamento** con la stessa chiave del server e la stessa cartella di stato:
  nessuno deve accedere di nuovo. All'arresto il server chiude le connessioni ancora aperte,
  compresi gli stream di lunga durata dei client MCP, entro 5 secondi; i client si ricollegano da
  soli quando il server torna disponibile.
- **Nuovo client secret** (stessa chiave del server): lo stato resta leggibile; nessuno deve
  accedere di nuovo.
- **Nuova chiave del server**: lo stato esistente diventa illeggibile. Il server si avvia
  comunque e tutti accedono di nuovo dal proprio client alla chiamata successiva. Usala per far
  uscire tutti.
- **Eliminare la cartella di stato** ha lo stesso effetto.
- Una persona può revocare l'accesso del server dal proprio account Google; il rinnovo successivo
  fallisce e la persona accede di nuovo.

## Errori visti dalle persone { #errors-seen-by-people }

Gli errori degli strumenti hanno lo stesso formato e le stesse categorie del server locale (vedi
[Errori](mcp-server.md#errors)), con tre differenze:

- `authentication` (token Google rifiutato, rinnovo fallito, scambio rifiutato dal tenant, per
  esempio un account Google non collegato a un utente di Interacta) chiede di accedere di nuovo
  **dal client MCP**, non di eseguire `pynteracta auth login`;
- `rate_limited` compare quando una persona supera `--rate-limit`;
- `write_limit_reached` dice che il tetto riparte dopo una pausa senza chiamate, non dopo un
  riavvio.

## Da Python { #from-python }

```python
from pynteracta.mcp_server import serve

# Blocca finché il processo non viene fermato. Le impostazioni non indicate qui vengono
# dalle variabili PYNTERACTA_MCP_*, dalla tabella [mcp_server] e dai valori predefiniti.
serve(
    "tenant",
    transport="http",
    http={
        "public_url": "https://mcp.example.org",
        "web_client_id": "000000000000-example.apps.googleusercontent.com",
        "client_secret_file": "/etc/pynteracta/client_secret",
        "server_key_file": "/etc/pynteracta/server.key",
    },
)
```
