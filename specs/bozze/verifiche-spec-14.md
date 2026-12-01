# Verifiche sul campo della spec 14

Le quattro prove della sezione "Verifica manuale" della
[spec 14](../14-mcp-rete/spec.md) e del task T20 di [tasks.md](../14-mcp-rete/tasks.md). Le prove
1, 2 e 3 sono **bloccanti**: senza esito positivo la spec non si chiude. La prova 4 è
**informativa**: decide il testo della guida
[Connecting to the network MCP server](../../docs/guides/mcp-bridge.md) (T21).

Stato: procedura scritta il 2026-11-29, **eseguita il 2026-12-01**: prove 1, 2 e 3 riuscite (la 3
dopo i task T22, T23 e T24), prova 4 informativa: il ponte è necessario. Gli esiti sono in fondo.
Decisione del 2026-12-01: per le prove **TLS è terminato nel server**, senza reverse proxy; il
server ascolta sull'interfaccia di rete della macchina, porta `8443`.

I token, i codici e i segreti che possono comparire a terminale, nel browser o nei log sono
credenziali vere: non vanno incollati in chat, in issue né in file del repository. In questo
documento vanno riportati solo gli esiti, gli orari e gli identificativi opachi delle persone
(le 12 cifre esadecimali del campo `person` dei log), mai email, nomi, `sub` o token.

I comandi sono per Linux (il server) e per il Terminale di macOS (le postazioni); su Windows si
usano Git Bash o WSL.

---

## 0. Preparazione

Serve una volta sola, prima delle prove. I passi seguono la guida
[Network MCP server](../../docs/guides/mcp-network-server.md): se qualcosa qui non torna con la
guida, si annota nelle osservazioni, perché va corretta una delle due.

### 0.1 Nome, DNS e certificato

1. Scegliere il nome del server sotto un dominio pubblico dell'ente, per esempio
   `mcp.<dominio-dell-ente>`. Annotare il nome scelto (non è un segreto).
2. Fare risolvere quel nome dal DNS interno all'indirizzo della macchina del server. Dalla
   postazione: `dig +short mcp.<dominio-dell-ente>` restituisce l'indirizzo interno.
3. Ottenere un certificato valido per quel nome (dalla CA dell'ente se le postazioni la
   riconoscono, altrimenti da una CA pubblica con verifica DNS). Serve il file con la **catena
   completa** (certificato più intermedi, di solito `fullchain.pem`) e la chiave privata.
4. TLS è terminato nel server (`tls_cert_file`, `tls_key_file`). Il server ascolta sulla porta
   `8443`: un utente non privilegiato non può aprire la `443`. Se serve la `443`, nell'unità
   systemd si aggiunge `AmbientCapabilities=CAP_NET_BIND_SERVICE` e si toglie `:8443` da tutti
   gli indirizzi qui sotto.
5. Aprire la porta `8443` della macchina verso la rete delle postazioni (firewall locale e di
   rete). Dalla postazione: `nc -vz mcp.<dominio-dell-ente> 8443` riesce quando il server è
   avviato.

### 0.2 Client OAuth "Web"

1. Nella console Google del progetto dell'ente (lo stesso della verifica dell'ADR 0002, app di
   tipo **Interno**), in "Google Auth Platform" → "Client" premere "Crea client", tipo
   **Applicazione web**.
2. In "URI di reindirizzamento autorizzati" aggiungere
   `https://mcp.<dominio-dell-ente>:8443/auth/callback` (con la porta: Google confronta l'URI
   per intero). Per la prova preliminare su localhost (0.5)
   aggiungere anche `http://localhost:8765/auth/callback`.
3. Creare, annotare l'ID client e copiare subito il client secret in un gestore di password.

### 0.3 Segreti del server

Sulla macchina del server, come utente del servizio:

```bash
sudo install -d -m 700 -o pynteracta /etc/pynteracta
sudo -u pynteracta sh -c 'umask 077; openssl rand -out /etc/pynteracta/server.key 32'
sudo -u pynteracta sh -c 'umask 077; cat > /etc/pynteracta/client_secret'
```

L'ultimo comando legge il client secret dallo standard input: incollarlo, premere Invio e poi
Ctrl-D. Controllare i permessi:

```bash
sudo ls -l /etc/pynteracta
```

I due file devono avere `-rw-------`.

Certificato e chiave TLS, nella stessa cartella (la chiave riservata all'utente del servizio,
il certificato può restare leggibile):

```bash
sudo install -m 644 -o pynteracta fullchain.pem /etc/pynteracta/tls-cert.pem
sudo install -m 600 -o pynteracta privkey.pem /etc/pynteracta/tls-key.pem
```

### 0.4 Configurazione

Nel `config.toml` dell'utente del servizio, un profilo del tenant e la tabella del server:

```toml
[profiles.tenant]
base_url = "https://<tenant>"
auth_method = "google_oauth2"

[mcp_server]
profile = "tenant"
host = "0.0.0.0"
port = 8443
public_url = "https://mcp.<dominio-dell-ente>:8443"
web_client_id = "<id-del-client-web>.apps.googleusercontent.com"
client_secret_file = "/etc/pynteracta/client_secret"
server_key_file = "/etc/pynteracta/server.key"
tls_cert_file = "/etc/pynteracta/tls-cert.pem"
tls_key_file = "/etc/pynteracta/tls-key.pem"
state_dir = "/var/lib/pynteracta/mcp-server"
```

`host = "0.0.0.0"` serve perché senza reverse proxy le postazioni si collegano direttamente al
server: con il valore predefinito `127.0.0.1` il server sarebbe raggiungibile solo dalla macchina
stessa. Al posto di `0.0.0.0` si può mettere l'indirizzo dell'interfaccia di rete interna.

Avvio, dal branch `m38_mcp_rete` installato con `uv sync --extra mcp`:

```bash
pynteracta mcp serve --transport http
```

oppure con l'unità systemd della guida. Controllare dalla postazione:

```bash
curl -s https://mcp.<dominio-dell-ente>:8443/health
```

Deve rispondere `{"status":"ok"}`, senza errori di certificato (senza `-k`): se `curl`
segnala il certificato, manca un intermedio nel file della catena o la postazione non riconosce
la CA.

### 0.5 Prova preliminare su localhost (facoltativa)

Prima di usare il nome DNS, si può provare tutto su una postazione con
`public_url = "http://localhost:8765"` e `claude mcp add --transport http interacta-locale
http://localhost:8765/mcp`. Serve a separare i problemi del server da quelli di DNS e
certificato. L'esito non conta per la chiusura.

### 0.6 Dove guardare i log

Su systemd: `journalctl -u <nome-unità> -f` (con il playbook l'unità è `pynteracta-mcp`). Ogni
richiesta produce una riga JSON con `"event": "mcp.http.request"`: metodo, percorso, stato,
durata e, se autenticata, `"person": "<id opaco>"`. Lo standard error non è un terminale, quindi
le righe sono in JSON, non nella forma `chiave=valore`.

Attenzione all'ora: il server è in UTC, un'ora indietro rispetto all'ora italiana. `--since`
accetta l'ora locale del server, quindi le 15:37 italiane sono `--since "14:37"`. Per una vista
compatta delle richieste (senza `/health`):

```bash
journalctl -u pynteracta-mcp --since "<ora UTC>" -o cat | grep mcp.http.request \
  | grep -v '"/health"' | python3 -c 'import sys, json
for l in sys.stdin:
    d = json.loads(l[l.index("{"):])
    print(d["timestamp"][11:19], d["method"], d["path"], d["status"], d.get("person", "-"))'
```

---

## 1. Rinnovo dopo la scadenza dell'ora (bloccante)

Verifica che, quando il token Google della persona scade (dopo circa un'ora), il proxy lo
rinnova e il server rifà lo scambio con Interacta, senza che la persona rifaccia il login.

1. Su una postazione con Claude Code:

   ```bash
   claude mcp add --transport http interacta https://mcp.<dominio-dell-ente>:8443/mcp
   ```

2. Aprire Claude Code, completare il login nel browser (pagina di consenso del server, poi
   l'account Google dell'ente) e chiedere: "Chi sono su Interacta?" (`get_current_identity`).
   Annotare l'orario.
3. Lasciare Claude Code aperto senza chiamate per **più di 65 minuti**.
4. Chiedere di nuovo "Chi sono su Interacta?", poi "Quali community posso leggere?"
   (`list_communities`).

Atteso:

- le due chiamate del passo 4 riescono e il browser **non** si apre;
- nel log, intorno al passo 4: `POST /token` con stato `200` (rinnovo del client presso il
  server), poi `POST /mcp` con stato `200` e lo stesso `person` del passo 2;
- nessuna riga `GET /authorize` dopo il passo 2.

## 2. Due persone insieme, una con utenza ordinaria (bloccante)

Verifica che ciascuno veda solo i propri dati e che i log non contengano dati personali.

Servono due persone con account dell'ente collegati a utenti Interacta: **A** (per esempio chi
gestisce il server) e **B**, un utente **ordinario**, che non vede tutte le community di A.

1. A e B configurano Claude Code come nella prova 1, ciascuno sulla propria postazione, e fanno
   il login.
2. Più o meno nello stesso momento, ciascuno chiede "Chi sono su Interacta?" e "Quali community
   posso leggere?".
3. Sul server, contare le persone distinte e cercare dati personali nel log della prova:

   ```bash
   journalctl -u <nome-unità> --since "<orario di inizio>" \
     | grep -o '"person": "[0-9a-f]\{12\}"' | sort | uniq -c
   journalctl -u <nome-unità> --since "<orario di inizio>" \
     | grep -ciE '@<dominio-dell-ente>|<cognome di A>|<cognome di B>'
   ```

Atteso:

- A vede il proprio utente e le proprie community; B vede il proprio utente e solo le community
  che può leggere (l'elenco di B è diverso da quello di A);
- il primo comando mostra **due** identificativi opachi;
- il secondo comando restituisce **0**.

## 3. Nome DNS interno con certificato, Claude Code e Claude Desktop (bloccante)

Verifica che Google accetti il redirect sul nome dell'ente, che il login si completi da tutti e
due i client e che un riavvio del server non costringa a rifarlo.

1. Claude Code: la prova 1 vale già per questo passo se è stata fatta con il nome DNS;
   altrimenti ripeterne i passi 1 e 2.
2. Claude Desktop, su una postazione con pynteracta installato
   (`uv tool install "pynteracta[mcp]"` dal branch, o il pacchetto di prova): aggiungere a
   `claude_desktop_config.json`

   ```json
   {
     "mcpServers": {
       "interacta": {
         "command": "pynteracta",
         "args": ["mcp", "bridge", "--url", "https://mcp.<dominio-dell-ente>:8443/mcp"]
       }
     }
   }
   ```

   riavviare Claude Desktop, completare il login nel browser e chiedere "Chi sono su
   Interacta?". Annotare quante volte si è aperto il browser (atteso: **una**, anche se Claude
   Desktop avvia il ponte due volte).
3. Riavviare il server (`systemctl restart <nome-unità>`).
4. Senza fare altro, chiedere di nuovo "Chi sono su Interacta?" da Claude Code e da Claude
   Desktop.
5. Chiudere e riaprire Claude Desktop e ripetere la domanda.

Atteso:

- il login si completa in tutti e due i client (Google non rifiuta il redirect);
- dopo il riavvio del server (passo 4) e dopo quello di Claude Desktop (passo 5) le chiamate
  riescono **senza** aprire il browser;
- sulla postazione Desktop, nel portachiavi (Accesso Portachiavi su macOS, Gestione credenziali
  su Windows) ci sono le voci del servizio `pynteracta` di nome
  `mcp-bridge:https://mcp.<dominio-dell-ente>:8443/mcp` (l'indice) e la stessa con `#1`, `#2`…
  (le parti, dopo il task T22); nessun file con token nelle cartelle di pynteracta.

Facoltativo: `pynteracta mcp bridge --logout --url https://mcp.<dominio-dell-ente>:8443/mcp` toglie
la voce; alla domanda successiva il ponte riapre il browser.

## 4. Connettore `https` diretto di Claude Desktop (informativa)

Dice se Claude Desktop si collega al server dalla postazione (allora il ponte è solo comodo) o
dai server di Anthropic (allora un nome interno non è raggiungibile e il ponte è necessario).

1. In Claude Desktop, "Impostazioni" → "Connettori" → "Aggiungi connettore personalizzato",
   URL `https://mcp.<dominio-dell-ente>:8443/mcp`.
2. Provare a collegarsi e a chiedere "Chi sono su Interacta?".
3. Guardare nel log del server se arrivano richieste (`mcp.http.request`). Il log di accesso
   non registra l'indirizzo del chiamante: se serve saperlo, sulla macchina del server
   `sudo ss -tn state established '( sport = :8443 )'` mostra da dove arrivano le connessioni.

Atteso, uno dei due:

- **funziona**, e le richieste arrivano dalla rete interna: il ponte è comodo ma non
  necessario; la guida presenta il connettore diretto come prima scelta;
- **non funziona** (errore di collegamento, nessuna richiesta nel log): il collegamento parte da
  fuori, il ponte è necessario; la guida resta com'è.

---

## Esiti

Da compilare. Per ogni prova: data, chi l'ha eseguita, esito (riuscita / non riuscita /
parziale) e osservazioni, senza segreti né dati personali.

### Preparazione

- Data: 2026-12-01
- Nome del server: `mcp-interacta.unionerenolavinosamoggia.bo.it`
- TLS: nel server, porta (8443 o 443): 8443 (`/health` risponde dalla postazione)
- Prova preliminare su localhost (0.5): fatta / non fatta; esito:
- Osservazioni (differenze rispetto alla guida):

### Prova 1 – Rinnovo dopo l'ora (bloccante)

- Data e orari (login, seconda chiamata): 2026-12-01; login e prima chiamata (passi 1 e 2)
  alle 14:31; seconda chiamata (passo 4) alle 15:50
- Esito: riuscita; il browser non si è aperto (confermato dal maintainer). Login di A (persona
  `0ccdf91c057c`) e passi 1–2 alle 14:31 da Claude Code sul Mac; domanda "Quali community posso
  leggere?" alle 15:50 dalla stessa sessione, 79 minuti dopo il login, con il token di un'ora già
  scaduto. Un primo tentativo delle 15:38 era passato da un'altra sessione, entrata come B alle
  14:57 con il token ancora valido, e non vale per questa prova. Ore italiane; nel journal sono
  un'ora indietro.
- Righe di log osservate (solo metodo, percorso, stato, `person`), journal letto sul server
  alle 15:51:
  - 15:50:27 `GET /.well-known/oauth-authorization-server` 200;
  - 15:50:28 `POST /token` 200 (rinnovo del client presso il server);
  - 15:50:28–15:50:29 `POST /mcp` 200 `0ccdf91c057c` (quattro richieste: nuovo collegamento);
  - 15:50:48 `POST /mcp` 200 `0ccdf91c057c` (la chiamata dello strumento);
  - nessun `GET /authorize` dopo le 14:31 per A.
- Osservazioni:

### Prova 2 – Due persone, una ordinaria (bloccante)

- Data: 2026-12-01
- Esito: riuscita.
  - A (persona `0ccdf91c057c`): login e domande alle 14:31 da Claude Code sul Mac.
  - B, utente ordinario con l'account di prova dell'ente (persona `67d0a75ac23d`): login alle
    14:57 da Claude Code su Windows; poi Claude Desktop su Windows alle 15:13.
  - L'elenco delle community di B è diverso da quello di A (confermato dal maintainer); le
    chiamate di tutti e due sono nel log del server di rete (14:31 per A, 14:57–15:01 per B).
- Identificativi opachi distinti nel log: 2 (`0ccdf91c057c`, `67d0a75ac23d`), journal di oggi
  letto sul server alle 15:47
- Occorrenze di dati personali nel log (atteso 0): 0 (email, domini dell'ente, cognomi,
  `demo`); 0 anche per bearer, token Google, JWT, `code=` e `state=`, su 141 righe
- Osservazioni:

### Prova 3 – Nome DNS con certificato, Claude Code e Desktop (bloccante)

- Data: 2026-12-01
- Esito complessivo: riuscita (dopo i task T22, T23 e T24)
- Esito Claude Code: riuscito, A su Mac e B su Windows, con il nome DNS e il certificato
- Esito Claude Desktop con il ponte (aperture del browser): postazione Windows, wheel dal
  commit `b3cf98c`; il browser si è aperto **due** volte (atteso una): non riuscito. Causa
  probabile: la voce del portachiavi misurata dopo un login simulato è di 2659 caratteri (5318
  byte in UTF-16), oltre i 2560 byte che Gestione credenziali accetta per voce; il test della
  spec la stimava con token finti più corti. Confermato sulla postazione: la voce
  `mcp-bridge:…` ha 1080 caratteri e contiene solo `mcp-oauth-client-info`, senza token; nel
  log di Claude Desktop ogni ponte scrive `OAuth flow error` dopo il login (scrittura dei token
  rifiutata), poi funziona con i token tenuti in memoria. La domanda "Chi sono su Interacta?"
  ha avuto risposta corretta. Limite verificato con `keyring` sulla postazione: 1200 caratteri
  scritti, 1300 rifiutati (`WinError 1783`, "The stub received bad data"), coerente con 2560
  byte in UTF-16 (1280 caratteri). Da correggere prima della chiusura
- Claude Desktop con il ponte dopo T22 (16:24, wheel con la correzione, `--logout` prima): il
  browser si è aperto **due** volte al primo avvio (atteso una). Nel log del server: alle 16:24:12
  una sola `POST /register`, login completato alle 16:24:57, poi chiamate 200; alle 16:25:20 un
  `POST /mcp 401` senza token (durata 10 s), `GET /authorize` e pagina di consenso mai
  confermata; dalle 16:26 chiamate 200 senza nuovo login. Causa, dal log del ponte e da quello
  del server:
  - T22 funziona: nessun `OAuth flow error`; un terzo ponte, alle 16:26:23, ha ripreso i token
    dal portachiavi senza login;
  - il secondo ponte (16:25:10, avviato da Claude Desktop per le sessioni "Cowork and Code",
    che poi segnala `Request timed out`) ha mandato il token, ma il server ha impiegato 10 s e
    ha risposto 401: è il timeout di 10 s di `GoogleTokenVerifier` di fastmcp, che verifica il
    token presso Google (tokeninfo e userinfo) a **ogni** richiesta, senza cache, e tratta un
    errore di rete come token non valido. Al 401 il client rifà il login e apre il browser;
  - stesso caso alle 15:00:32 (Claude Code di B, `POST /mcp 401` in 10 039 ms, poi 200);
  - due casi su circa 230 richieste verificate oggi; dal server Google risponde di solito in
    0,1–0,3 s (IPv6 non instradato, ma fallisce subito e non spiega i 10 s).
  Da correggere sul server: cache della verifica e un errore di rete verso Google che non
  diventi 401
- Dopo il riavvio del server: riavvio con `systemctl restart pynteracta-mcp` alle 16:00:34;
  il server non si è fermato con SIGTERM e systemd l'ha ucciso con SIGKILL dopo 90 secondi
  (`State 'stop-sigterm' timed out`), poi è ripartito alle 16:02:04, `/health` ok. Dopo il
  riavvio, journal letto alle 16:09: le due persone (`0ccdf91c057c` e `67d0a75ac23d`) sono
  servite già alle 16:02:10 (i client si ricollegano da soli), poi alle 16:06 e, dopo la
  chiusura e la riapertura dei due client, alle 16:07; solo `POST /mcp` 200, nessun 401, nessun
  `GET /authorize`, `POST /register` o `POST /token`, nessun avviso né errore. Riuscito per
  Claude Code: A su Mac, B su Windows.
- Dopo T22–T24 (17:00): installata sul server la wheel `0.17.1+m38.9891d1d` (commit
  `9891d1d`). Il primo riavvio, che fermava ancora il processo vecchio, ha richiesto 90 s
  (SIGKILL); il secondo, con il codice nuovo e uno stream di un client aperto, 5,2 s, con
  `Deactivated successfully` e `/health` ok. uvicorn segnala la chiusura forzata dello stream
  con due righe `ERROR` (`timeout graceful shutdown exceeded`), senza dettagli. Il client di A
  si è ricollegato da solo 4 s dopo; con la verifica ricordata le richieste `POST /mcp`
  scendono da 250–400 ms a 12–62 ms
- Claude Desktop con il ponte, wheel `0.17.1+m38.9891d1d` sulla postazione Windows (17:39):
  browser aperto **una** volta, come atteso. Nel log del server: alle 17:39:24 un `401` senza
  token, una `POST /register`, un solo flusso di login completato alle 17:40:15–16; alle
  17:40:26 il secondo ponte avviato da Claude Desktop usa i token salvati (`POST /mcp` 200,
  nessun `401` né `GET /authorize`); la chiamata dello strumento alle 17:40:32–33 riesce.
  Nel log del ponte nessun `OAuth flow error`. Riuscito
- Dopo il riavvio di Claude Desktop: chiuso e riaperto alle 17:45, browser non aperto
  (confermato dal maintainer). Nel log del server, dalle 17:41 alle 17:48: solo `POST /mcp` 200
  di `67d0a75ac23d` (nuovo collegamento alle 17:45:08, poi le chiamate), nessun `401`,
  `GET /authorize`, `POST /register` o `POST /token`, nessun avviso né errore. Riuscito
- Voce del portachiavi presente: sì, provato dalla riapertura senza login con i token letti dal
  portachiavi; nessun file con token, perché il ponte non ne scrive (T15). Letto con `keyring`
  sulla postazione (solo indice e lunghezze, nessun token): indice di formato 2 con 4 parti, di
  1000, 1000, 1000 e 103 caratteri (3103 in tutto, più dei circa 2660 del login simulato), tutte
  sotto il limite di 1280
- Osservazioni:

### Prova 4 – Connettore diretto di Claude Desktop (informativa)

- Data: 2026-12-01, verso le 17:55
- Esito: non funziona. Claude Desktop su Windows, "Aggiungi connettore personalizzato" con
  l'URL del server: "Impossibile raggiungere questo indirizzo", "Nessun server ha risposto a
  questo URL"; ricerca delle impostazioni di accesso e verifica del provider saltate.
- Conseguenza per la guida: il collegamento del connettore parte da fuori, dove il nome interno
  non è raggiungibile; il ponte è necessario per Claude Desktop e la guida
  [Connecting to the network MCP server](../../docs/guides/mcp-bridge.md) resta com'è.
- Osservazioni: nel log del server, negli ultimi 20 minuti, nessuna richiesta senza persona dopo
  il login del ponte delle 17:39–17:40; le uniche connessioni aperte sulla porta 8443 vengono da
  un indirizzo della rete interna. Anche se il server fosse raggiungibile, la registrazione con
  il redirect di claude.ai sarebbe rifiutata: il server accetta solo redirect su loopback
  (14-C25).
