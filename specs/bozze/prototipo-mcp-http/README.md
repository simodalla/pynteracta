# Prototipo: server MCP su HTTP con login Google per persona

Codice usa e getta, fuori dal ciclo delle spec e fuori dal pacchetto. Serve a verificare quattro
punti prima di scrivere l'ADR sul server di rete (successore dell'ADR 0002 per la parte
"server remoto"). Gira solo su `localhost`.

## Cosa si verifica

| # | Domanda | Come |
|---|---|---|
| 1 | Il tenant accetta token Google emessi da un client OAuth "Web", diverso dal "Desktop"? | strumento `whoami_interacta` |
| 2 | `GoogleProvider` di fastmcp consegna allo strumento il token Google della persona? | strumento `whoami_google` |
| 3 | Claude Code completa il login contro il server? | `claude mcp add --transport http` |
| 4 | Claude Desktop raggiunge il server, direttamente o con un ponte? | connettore personalizzato |

## Dove stanno i dati

- **Client secret**: portachiavi di sistema, voce `google-client-secret:<client id>`, inserito
  senza eco. Mai in un file, mai come argomento.
- **Id del client**: variabile d'ambiente `PYNTERACTA_PROTO_GOOGLE_CLIENT_ID`.
- **Tenant**: profilo corrente di pynteracta (solo indirizzo, percorso e versione dell'API; le
  credenziali del profilo non sono usate).
- **Token** (Google, Interacta, quelli del proxy OAuth): solo in memoria. A ogni riavvio si
  rifà il login.

## Passi

1. **Console Google Cloud**, progetto dell'ente con l'app "Internal": creare un client OAuth di
   tipo **Applicazione web** con URI di reindirizzamento autorizzato
   `http://localhost:8765/auth/callback`.
2. Esportare l'id del client nel terminale:

   ```bash
   export PYNTERACTA_PROTO_GOOGLE_CLIENT_ID="<id>.apps.googleusercontent.com"
   ```

3. Salvare il client secret nel portachiavi (lo chiede senza eco):

   ```bash
   uv run python specs/bozze/prototipo-mcp-http/prototipo.py store-secret
   ```

4. Avviare il server (resta in primo piano, log su standard error):

   ```bash
   uv run python specs/bozze/prototipo-mcp-http/prototipo.py serve
   ```

5. **Claude Code** (punto 3), in un altro terminale:

   ```bash
   claude mcp add --transport http interacta-proto http://localhost:8765/mcp
   ```

   Poi, dentro Claude Code, `/mcp` → `interacta-proto` → autenticazione nel browser. Chiedere di
   chiamare `whoami_google` (punto 2) e `whoami_interacta` (punto 1).
6. **Claude Desktop** (punto 4): provare ad aggiungere `http://localhost:8765/mcp` come
   connettore personalizzato. Se il collegamento parte dai server di Anthropic, `localhost` non
   è raggiungibile e il tentativo fallisce: è l'informazione che serve.

7. **Claude Desktop con il ponte** (punto 4, alternativa): Desktop accetta solo connettori
   `https`, quindi si usa il comando `bridge`, un processo stdio locale che inoltra al server
   HTTP e fa il login nel browser. Con il server acceso, aggiungere a
   `~/Library/Application Support/Claude/claude_desktop_config.json`, dentro `mcpServers`:

   ```json
   "interacta-proto": {
     "command": "<repo>/.venv/bin/python",
     "args": ["<repo>/specs/bozze/prototipo-mcp-http/prototipo.py", "bridge"]
   }
   ```

   Riavviare Claude Desktop: si apre il browser per il login Google. Poi chiedere in una chat
   di chiamare `whoami_interacta`. Il ponte non usa né l'id del client né il portachiavi.

## Come leggere gli esiti

- `whoami_google` → `token_looks_like_google: true` e `audience_is_web_client: true`: lo
  strumento riceve il token Google della persona (punto 2 confermato).
- `whoami_interacta` → `ok: true` con l'utente: il tenant accetta il client "Web" (punto 1
  confermato). `AuthenticationError` con `401`: il tenant lo rifiuta, e il disegno cambia.

## Esiti

| # | Esito | Data |
|---|---|---|
| 1 | **Sì.** `whoami_interacta` risponde `ok: true` con l'utente Interacta della persona: il tenant accetta il token Google emesso dal client "Web" | 2026-11-29 |
| 2 | **Sì.** `whoami_google` risponde `token_looks_like_google: true` e `audience_is_web_client: true`, con gli scope `openid` ed `email`: lo strumento riceve il token Google della persona, non il JWT del proxy | 2026-11-29 |
| 3 | **Sì.** Claude Code aggiunge il server con `claude mcp add --transport http`, completa il login nel browser e chiama i due strumenti | 2026-11-29 |
| 4 | **Parziale.** Claude Desktop rifiuta l'indirizzo nel modulo "Aggiungi connettore personalizzato": "L'URL deve iniziare con https://". Un server `http://localhost` non si può aggiungere come connettore. Resta da capire se, con `https` su un nome interno, il collegamento parte dalla postazione o dai server di Anthropic; l'alternativa è un ponte stdio locale | 2026-11-29 |

Ponte, 2026-11-29: **funziona da Claude Desktop.** Il comando `bridge`, avviato da Desktop
come server stdio, registra il proprio client sul server, apre il browser per il login Google e
inoltra `whoami_interacta`, che risponde con l'utente Interacta della persona. Il punto 4 è
chiuso per questa strada; resta aperta solo la domanda sul connettore `https` diretto.

## Osservazioni dai log del server

Emerse dalla prova reale, da portare nell'ADR e nella spec del server di rete.

- **Il log di accesso di uvicorn registra l'authorization code di Google.** La riga di
  `GET /auth/callback` contiene per intero la query, con `code=…`, `state=…` e il dominio
  `hd=…`. Viola la regola non negoziabile sui segreti nei log (RNF-001): nel server vero il log
  di accesso va spento o sostituito con uno che non registra la query.
- **Con l'archivio in memoria ogni riavvio del server obbliga tutti a rifare il login.** Dopo
  il riavvio Claude Code ha presentato il refresh token di prima e ha ricevuto `invalid_grant`.
  Serve un archivio persistente e cifrato (decisione sulla custodia dei segreti).
- **Claude Desktop ha avviato il ponte due volte**, con due registrazioni e due login nel
  browser. Con i token del ponte in memoria ogni avvio chiede un login: nel prodotto vanno nel
  portachiavi della postazione.
- **I client si registrano in due modi**: il ponte con la registrazione dinamica
  (`POST /register`), Claude Code con un documento di metadati (`client_id` = URL
  `https://claude.ai/oauth/claude-code-client-metadata`). La lista dei client ammessi deve
  coprire entrambi.
- **fastmcp mostra una propria pagina di consenso** (`/consent`) prima del redirect a Google:
  un clic in più per la persona, configurabile con `require_authorization_consent`.
- Il token Interacta ottenuto dallo scambio dura un'ora, come già verificato per l'ADR 0002.

Da provare in un secondo giro: due account insieme (isolamento tra persone), una chiamata
dopo più di un'ora (rinnovo del token Google da parte del proxy e nuovo scambio con Interacta).

Prova senza credenziali, eseguita il 2026-11-29 con un portachiavi finto: il server si
costruisce, espone i due strumenti, risponde `401` con `WWW-Authenticate` a una richiesta senza
token e pubblica i metadati OAuth con gli scope `openid` ed `email`.

## Limiti del prototipo

- `localhost` e HTTP in chiaro: non prova il nome DNS interno, il certificato né il redirect
  su un dominio dell'ente.
- Una sola persona per volta in pratica: la separazione tra utenti (un client e una cache del
  token per `sub`) c'è, ma va provata con due account.
- Nessuno strumento reale di Interacta, nessuna scrittura.

## Pulizia

```bash
uv run python specs/bozze/prototipo-mcp-http/prototipo.py delete-secret
```

```bash
claude mcp remove interacta-proto
```

Togliere la voce `interacta-proto` da `claude_desktop_config.json`, se aggiunta. Eliminare poi il client OAuth "Web" dalla console Google, se non serve per il server vero.
