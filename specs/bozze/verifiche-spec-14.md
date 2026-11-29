# Verifiche sul campo della spec 14

Le quattro prove della sezione "Verifica manuale" della
[spec 14](../14-mcp-rete/spec.md) e del task T20 di [tasks.md](../14-mcp-rete/tasks.md). Le prove
1, 2 e 3 sono **bloccanti**: senza esito positivo la spec non si chiude. La prova 4 è
**informativa**: decide il testo della guida
[Connecting to the network MCP server](../../docs/guides/mcp-bridge.md) (T21).

Stato: procedura scritta il 2026-11-29, **da eseguire**. Gli esiti vanno nelle schede in fondo.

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
   riconoscono, altrimenti da una CA pubblica con verifica DNS).
4. Decidere dove si termina TLS: nel server (`--tls-cert-file`, `--tls-key-file`) oppure in un
   reverse proxy davanti, che inoltra l'header `Host`. Annotare la scelta.

### 0.2 Client OAuth "Web"

1. Nella console Google del progetto dell'ente (lo stesso della verifica dell'ADR 0002, app di
   tipo **Interno**), in "Google Auth Platform" → "Client" premere "Crea client", tipo
   **Applicazione web**.
2. In "URI di reindirizzamento autorizzati" aggiungere
   `https://mcp.<dominio-dell-ente>/auth/callback`. Per la prova preliminare su localhost (0.5)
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

### 0.4 Configurazione

Nel `config.toml` dell'utente del servizio, un profilo del tenant e la tabella del server:

```toml
[profiles.tenant]
base_url = "https://<tenant>"
auth_method = "google_oauth2"

[mcp_server]
profile = "tenant"
public_url = "https://mcp.<dominio-dell-ente>"
web_client_id = "<id-del-client-web>.apps.googleusercontent.com"
client_secret_file = "/etc/pynteracta/client_secret"
server_key_file = "/etc/pynteracta/server.key"
state_dir = "/var/lib/pynteracta/mcp-server"
```

Con TLS nel server aggiungere `tls_cert_file` e `tls_key_file` (anche la chiave TLS con
permessi `600`); dietro un reverse proxy lasciare `host = "127.0.0.1"` (predefinito).

Avvio, dal branch `m38_mcp_rete` installato con `uv sync --extra mcp`:

```bash
pynteracta mcp serve --transport http
```

oppure con l'unità systemd della guida. Controllare dalla postazione:

```bash
curl -s https://mcp.<dominio-dell-ente>/health
```

Deve rispondere `{"status":"ok"}`.

### 0.5 Prova preliminare su localhost (facoltativa)

Prima di usare il nome DNS, si può provare tutto su una postazione con
`public_url = "http://localhost:8765"` e `claude mcp add --transport http interacta-locale
http://localhost:8765/mcp`. Serve a separare i problemi del server da quelli di DNS e
certificato. L'esito non conta per la chiusura.

### 0.6 Dove guardare i log

Su systemd: `journalctl -u <nome-unità> -f`. Ogni richiesta produce una riga `mcp.http.request`
con metodo, percorso, stato, durata e, se autenticata, `person=<id opaco>`.

---

## 1. Rinnovo dopo la scadenza dell'ora (bloccante)

Verifica che, quando il token Google della persona scade (dopo circa un'ora), il proxy lo
rinnova e il server rifà lo scambio con Interacta, senza che la persona rifaccia il login.

1. Su una postazione con Claude Code:

   ```bash
   claude mcp add --transport http interacta https://mcp.<dominio-dell-ente>/mcp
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
     | grep -o 'person=[0-9a-f]\{12\}' | sort | uniq -c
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
         "args": ["mcp", "bridge", "--url", "https://mcp.<dominio-dell-ente>/mcp"]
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
  su Windows) c'è una voce del servizio `pynteracta` di nome
  `mcp-bridge:https://mcp.<dominio-dell-ente>/mcp`; nessun file con token nelle cartelle di
  pynteracta.

Facoltativo: `pynteracta mcp bridge --logout --url https://mcp.<dominio-dell-ente>/mcp` toglie
la voce; alla domanda successiva il ponte riapre il browser.

## 4. Connettore `https` diretto di Claude Desktop (informativa)

Dice se Claude Desktop si collega al server dalla postazione (allora il ponte è solo comodo) o
dai server di Anthropic (allora un nome interno non è raggiungibile e il ponte è necessario).

1. In Claude Desktop, "Impostazioni" → "Connettori" → "Aggiungi connettore personalizzato",
   URL `https://mcp.<dominio-dell-ente>/mcp`.
2. Provare a collegarsi e a chiedere "Chi sono su Interacta?".
3. Guardare nel log del server se arrivano richieste e da quale indirizzo (se il reverse proxy
   lo registra).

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

- Data:
- Nome del server:
- TLS: nel server / reverse proxy (quale):
- Prova preliminare su localhost (0.5): fatta / non fatta; esito:
- Osservazioni (differenze rispetto alla guida):

### Prova 1 – Rinnovo dopo l'ora (bloccante)

- Data e orari (login, seconda chiamata):
- Esito:
- Righe di log osservate (solo metodo, percorso, stato, `person`):
- Osservazioni:

### Prova 2 – Due persone, una ordinaria (bloccante)

- Data:
- Esito:
- Identificativi opachi distinti nel log:
- Occorrenze di dati personali nel log (atteso 0):
- Osservazioni:

### Prova 3 – Nome DNS con certificato, Claude Code e Desktop (bloccante)

- Data:
- Esito Claude Code:
- Esito Claude Desktop con il ponte (aperture del browser):
- Dopo il riavvio del server:
- Dopo il riavvio di Claude Desktop:
- Voce del portachiavi presente:
- Osservazioni:

### Prova 4 – Connettore diretto di Claude Desktop (informativa)

- Data:
- Esito: funziona / non funziona
- Conseguenza per la guida:
- Osservazioni:
