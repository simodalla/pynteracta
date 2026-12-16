# Comandi MCP { #mcp-commands }

Il server MCP, in locale su stdio o come server di rete, e il ponte verso il server di rete. Vedi
le guide: [Server MCP locale](../../guides/mcp-server.md) (strumenti, configurazione del client,
scritture dei task), [Server MCP di rete](../../guides/mcp-network-server.md) (gestione del servizio) e
[Collegarsi al server MCP di rete](../../guides/mcp-bridge.md) (Claude Code e Claude Desktop).

## Esempi { #examples }

Il server lo avvia il client MCP (Claude Desktop, Claude Code), non si lancia a mano: queste sono
le righe di comando da mettere nella sua configurazione.

### Far leggere Interacta a un assistente { #let-an-assistant-read-interacta }

Senza altre opzioni il server legge soltanto, con la tua identità:

```bash
pynteracta mcp serve --profile work
```

### Fargli commentare e creare task in una community { #let-it-comment-and-create-tasks-in-one-community }

```bash
pynteracta mcp serve --profile work --enable-writes tasks,comments --write-communities 79
```

Aggiungi `--dry-run-writes` per provare prima: ogni scrittura mostra la richiesta che invierebbe e
non invia niente.

### Usare il server di rete dell'organizzazione da Claude Desktop { #use-your-organizations-network-server-from-claude-desktop }

```bash
pynteracta mcp bridge --url https://mcp.example.org/mcp
```

## `mcp serve` { #mcp-serve }

```bash
pynteracta mcp serve
pynteracta mcp serve --profile work
pynteracta mcp serve --profile work --enable-task-writes
pynteracta mcp serve --profile work --enable-writes comments,posts --write-communities 12 --dry-run-writes
pynteracta --log-level DEBUG --audit-log-file ~/pynteracta-mcp-audit.log mcp serve
```

Avvia un server MCP su stdio, che agisce con l'identità del profilo. È fatto per essere avviato da
un client MCP (Claude Desktop, Claude Code), non per l'uso interattivo: legge il protocollo dallo
standard input e resta attivo finché il client non lo chiude.

| Opzione | Descrizione |
|---|---|
| `--profile TEXT` | Profilo da usare (predefinito: il profilo corrente; funziona anche il `--profile` globale). |
| `--enable-task-writes` | Espone anche `create_task`, `edit_task` e `delete_task`: equivale a `--enable-writes tasks`. |
| `--enable-writes TEXT` | Gruppi di scrittura da esporre: `tasks`, `comments`, `posts`, `workflow`; separati da virgola o ripetuti. Senza questa opzione (e senza `--enable-task-writes`) il server è di sola lettura. |
| `--write-communities TEXT` | Id delle community in cui le scritture sono consentite; separati da virgola o ripetuti. Obbligatoria con `comments`, `posts` e `workflow`; quando c'è vale anche per i task. |
| `--max-writes TEXT` | Tetto alle scritture di tutti i gruppi accesi, task compresi (predefinito `20`): per processo su stdio, per persona in rete. |
| `--dry-run-writes` | Ogni strumento di scrittura restituisce metodo, percorso e body che invierebbe, e non invia niente. |

Su stdio le opzioni di scrittura sono l'unico modo per accendere le scritture: non c'è una
variabile d'ambiente né un'impostazione del profilo per farlo. Un gruppo sconosciuto, un id di
community o un tetto che non sia un numero intero di almeno 1, oppure `comments`, `posts` o
`workflow` senza `--write-communities`, terminano con codice `2` e indicano l'opzione. Vedi
[Scritture](../../guides/mcp-server.md#writes) nella guida.

- Serve l'extra `mcp`: senza, il comando termina con codice `2` e indica `pynteracta[mcp]`.
- Un profilo sconosciuto o una configurazione non valida terminano con codice `2` prima che parta
  il protocollo.
- L'avvio del server non fa richieste di rete e non apre mai il browser: accedi prima con
  `auth login --google`.
- Lo standard output porta solo il protocollo; i log vanno sullo standard error, a ogni
  `--log-level`.
- Con un profilo con service account il server parte e avvisa sullo standard error che agisce con
  un'identità tecnica.

### Server di rete: `--transport http` { #network-server-transport-http }

```bash
pynteracta mcp serve --transport http \
  --public-url https://mcp.example.org \
  --web-client-id 000000000000-example.apps.googleusercontent.com \
  --client-secret-file /etc/pynteracta/client_secret \
  --server-key-file /etc/pynteracta/server.key
```

Avvia lo stesso server via HTTP, che agisce con l'identità personale di chi accede attraverso di
esso con il proprio account Google. Le opzioni di scrittura qui sopra funzionano anche qui, anche
come `PYNTERACTA_MCP_ENABLE_WRITES`, `PYNTERACTA_MCP_WRITE_COMMUNITIES`,
`PYNTERACTA_MCP_MAX_WRITES`, `PYNTERACTA_MCP_DRY_RUN_WRITES` o come chiavi di `[mcp_server]`, e il
tetto alle scritture vale per persona. Ogni impostazione può venire anche da una variabile
`PYNTERACTA_MCP_<NAME>` o dalla tabella `[mcp_server]` di `config.toml` (precedenza: opzione >
variabile > file > predefinito); i segreti si danno solo come file.

| Opzione | Descrizione |
|---|---|
| `--transport [stdio\|http]` | `stdio` (predefinito) o `http`. Le opzioni qui sotto richiedono `http`: con `stdio` terminano con codice `2`. |
| `--host TEXT` | Indirizzo su cui restare in ascolto (predefinito `127.0.0.1`). |
| `--port INTEGER` | Porta su cui restare in ascolto (predefinita `8765`). |
| `--public-url TEXT` | URL pubblico `https` del server, come lo raggiungono i client e Google (obbligatorio). |
| `--web-client-id TEXT` | Id del client OAuth "Web" di Google dell'organizzazione (obbligatorio). |
| `--client-secret-file PATH` | File con il client secret del client "Web", permessi `600` (obbligatorio). |
| `--server-key-file PATH` | File con la chiave del server, almeno 32 byte, permessi `600` (obbligatorio). |
| `--state-dir PATH` | Cartella dello stato cifrato del server, permessi `700` (predefinita `mcp-server` nella cartella dei dati dell'utente). |
| `--tls-cert-file PATH`, `--tls-key-file PATH` | Certificato e chiave TLS; senza, il server parla HTTP in chiaro dietro un reverse proxy. |
| `--session-idle-timeout FLOAT` | Secondi senza chiamate dopo i quali la sessione di una persona viene chiusa (predefinito `3600`). |
| `--max-sessions INTEGER` | Sessioni tenute in memoria (predefinito `200`). |
| `--rate-limit INTEGER` | Chiamate agli strumenti per persona al minuto (predefinito `60`). |
| `--client-registration-ttl INTEGER` | Secondi di durata della registrazione di un client MCP dopo il suo ultimo token (predefinito `2592000`, 30 giorni; al massimo `315360000`, 10 anni). |

- Rifiutati all'avvio con codice `2`, prima di aprire la porta: un profilo con service account,
  impostazioni di scrittura non valide, `audit_log_bodies` o `audit_log_raw` nel profilo, un URL
  pubblico non `https` fuori da `localhost`/`127.0.0.1`, impostazioni mancanti, file dei segreti
  mancanti, vuoti o leggibili da altri, una chiave del server più corta di 32 byte, una cartella
  dello stato leggibile da altri, una coppia TLS incompleta, una chiave sconosciuta in
  `[mcp_server]`.
- Vedi la guida [Server MCP di rete](../../guides/mcp-network-server.md).

## `mcp bridge` { #mcp-bridge }

```bash
pynteracta mcp bridge --url https://mcp.example.org/mcp
pynteracta mcp bridge --url https://mcp.example.org/mcp --login-timeout 120
pynteracta mcp bridge --logout --url https://mcp.example.org/mcp
```

Un processo locale su stdio che inoltra tutto a un server MCP di rete, per i client che avviano
solo processi locali (Claude Desktop). Lo avvia il client MCP.

| Opzione | Descrizione |
|---|---|
| `--url TEXT` | URL del server MCP di rete (obbligatorio). |
| `--login-timeout FLOAT` | Secondi di attesa per l'accesso nel browser (predefinito `300`). |
| `--logout` | Toglie dal portachiavi di sistema i token del ponte per quel server, senza rete, e termina con `0` (una nota dice quando non c'era niente da togliere). |

- Al primo collegamento apre il browser per l'accesso; i suoi token restano nel portachiavi di
  sistema, in voci legate all'URL. Due ponti avviati insieme accedono una sola volta.
- Senza un portachiavi di sistema (o con un backend su file in chiaro) termina con codice `2`
  prima di parlare il protocollo; non scrive mai token su un file.
- Lo standard output porta solo il protocollo; i log vanno sullo standard error.
- Serve l'extra `mcp`: senza, il comando termina con codice `2` e indica `pynteracta[mcp]`.
- Vedi [Collegarsi al server MCP di rete](../../guides/mcp-bridge.md).
