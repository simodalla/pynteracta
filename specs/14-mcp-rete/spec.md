# 14 – Server MCP di rete in sola lettura, con il ponte locale

Stato: approvata
Branch: `m38_mcp_rete`
Requisiti del PRD: RF-028, RF-029, RNF-013b, RNF-014; toccati RF-027 (due trasporti), RF-027b,
RF-027d, RF-027e, RF-026g, RNF-001, RNF-004, RNF-012; §1, §2 (attori "Client MCP o agente LLM"
e "Gestore del server MCP di rete"), §5 (righe "Client MCP" e "Google OAuth2, client Web"), §6 e
§7, già allineati da ADR 0003 e riconfermati dal maintainer il 2026-11-29
Dipende da: [ADR 0003](../adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md)
(decisioni 1-5), [ADR 0004](../adr/0004-trasporto-di-rete-nell-extra-mcp.md) (trasporto di
rete nell'extra `mcp`); [spec 10](../10-google-login/spec.md) (chiusa): `InteractaClient`
senza profilo con `google_token_provider` scambia il token Google con Interacta e tiene una
cache del token in memoria sua soltanto; portachiavi di sistema con allowlist dei backend;
[spec 11](../11-mcp-server/spec.md) (chiusa): server MCP su stdio con 12 strumenti di lettura,
riduzione dei risultati, traduzione degli errori, controlli sugli input
Precisata il 2026-12-01 dopo le prove sul campo (task T23 e T24): verifica presso Google
ricordata per 5 minuti, `503` quando Google non risponde, arresto entro 5 secondi (14-C42,
14-C43, 14-C44)
Precisata il 2026-12-01 dopo la revisione del codice (task T25 e T26): due ponti vivi e
rinnovo dei token, proxy dell'ambiente nella verifica, Google che non risponde al rinnovo
(14-C45, 14-C46, 14-C47); task T27: le chiamate in attesa di una persona non occupano i thread
del server (14-C48); task T28: cinque correzioni minori della revisione (14-C49…14-C53)
Precisata il 2026-12-01 dopo la revisione di sicurezza delle spec 11, 12 e 13 (task T29 e T30):
esito sconosciuto per una risposta illeggibile a una scrittura MCP (14-C54), messaggio
veritiero di `auth logout` quando il portachiavi non si legge (14-C55). Sono correzioni di
comportamenti delle spec 10, 11 e 13, fatte qui per scelta del maintainer

## Scopo

I colleghi dell'ente usano Interacta da Claude con i propri permessi senza installare e
configurare pynteracta né ricevere il client secret OAuth: un server MCP gira nella rete interna,
ognuno fa il login con il proprio account Google e il server agisce con l'identità di quella
persona. Chi usa Claude Code si collega direttamente; chi usa Claude Desktop passa da un ponte
locale. Il server su stdio di oggi resta com'è. Il primo rilascio in rete è di sola lettura.

## Comportamento attuale

- `pynteracta mcp serve` avvia il server solo su stdio, con l'identità di un profilo locale
  (Google OAuth2 personale, o service account con un avviso). La funzione pubblica
  `pynteracta.mcp_server.serve()` fa lo stesso. Non esistono un trasporto di rete né un ponte.
- Il server ha un solo client Interacta, costruito alla prima chiamata, e un solo lock: tutte le
  chiamate passano una alla volta da quel client.
- Lo strumento `get_current_identity` restituisce, oltre all'utente, il tipo di identità, il
  nome del profilo locale, il tenant, l'abilitazione delle scritture e gli avvisi; la sua
  descrizione nomina "the local profile name". Le istruzioni del server dicono che agisce con
  l'identità del profilo locale.
- Gli errori di autenticazione invitano a eseguire `pynteracta auth login --google` in un
  terminale.
- Il server forza nel proprio processo banner, controllo degli aggiornamenti, telemetria e
  logging di fastmcp spenti; i logger di fastmcp e dell'SDK MCP sono portati almeno a `WARNING`,
  su standard error e senza tracce delle eccezioni.
- Il prototipo del 2026-11-29 (`specs/bozze/prototipo-mcp-http/`, fuori dal pacchetto) ha
  mostrato che: il tenant accetta i token di un client OAuth "Web"; il provider Google di
  fastmcp consegna allo strumento il token Google della persona; Claude Code si collega in HTTP;
  Claude Desktop accetta solo connettori `https` e funziona con un ponte stdio; il log di accesso
  di uvicorn registra la query di `/auth/callback` con l'authorization code; con lo stato del
  proxy OAuth in memoria ogni riavvio obbliga tutti a rifare il login; Claude Desktop avvia il
  ponte due volte, e con i token in memoria i login sono due; il ponte si registra con la
  registrazione dinamica, Claude Code con un documento di metadati.

## Comportamento

### Avvio del server di rete

`pynteracta mcp serve --transport http` avvia lo stesso server su HTTP. `--transport stdio`, il
valore predefinito, lascia il comportamento della spec 11 invariato. Server di rete e ponte
stanno nell'extra `pynteracta[mcp]` (ADR 0004): senza, il comando esce con codice `2` e nomina
l'extra, come oggi.

Le impostazioni del server di rete non segrete sono:

| Impostazione | Opzione | Predefinito |
|---|---|---|
| profilo del tenant | `--profile` | il profilo corrente |
| indirizzo di ascolto | `--host` | `127.0.0.1` |
| porta | `--port` | `8765` |
| URL pubblico del server, con cui lo raggiungono client e Google | `--public-url` | nessuno: obbligatorio |
| id del client OAuth "Web" dell'ente | `--web-client-id` | nessuno: obbligatorio |
| file del client secret del client "Web" | `--client-secret-file` | nessuno: obbligatorio |
| file della chiave del server | `--server-key-file` | nessuno: obbligatorio |
| cartella dello stato (archivio cifrato) | `--state-dir` | `mcp-server` nella cartella dati utente di pynteracta |
| certificato e chiave TLS | `--tls-cert-file`, `--tls-key-file` | nessuno: HTTP in chiaro, per un reverse proxy davanti |
| inattività dopo cui si chiude la sessione di una persona | `--session-idle-timeout` | 3600 s |
| numero massimo di sessioni in memoria | `--max-sessions` | 200 |
| chiamate agli strumenti per persona al minuto | `--rate-limit` | 60 |

Ogni impostazione si dà con l'opzione, con la variabile d'ambiente `PYNTERACTA_MCP_<NOME>` (per
esempio `PYNTERACTA_MCP_PUBLIC_URL`) o con la chiave omonima nella tabella `[mcp_server]` di
`config.toml` (per esempio `public_url`, `profile`), con precedenza opzione > variabile > file >
predefinito. Le opzioni e le chiavi dei file segreti accettano solo un percorso: non esiste
un'opzione, una variabile o una chiave che accetti il valore del client secret, della chiave del
server o della chiave TLS. Le opzioni di rete con `--transport stdio` sono un errore d'uso.

Dal profilo il server di rete prende solo indirizzo, percorso e versione dell'API del tenant e
il timeout. Le credenziali del profilo non sono usate.

L'avvio rifiuta, con codice `2` e il motivo sullo standard error, prima di aprire la porta:

- un profilo con service account: in rete l'identità è solo personale (ADR 0003);
- `--enable-task-writes`: in rete le scritture arrivano con la spec 16;
- `audit_log_bodies` o `audit_log_raw` attivi nel profilo: il primo registra i body con i dati
  delle persone, il secondo toglie la redazione dei token (RNF-014);
- un URL pubblico che non è `https`, salvo `localhost` e `127.0.0.1` per le prove;
- un'impostazione obbligatoria mancante;
- un file segreto (client secret, chiave del server, chiave TLS) mancante, vuoto, illeggibile
  dall'utente del servizio o, su POSIX, con permessi più larghi di `0o600`; una chiave del
  server più corta di 32 byte; un certificato TLS mancante o illeggibile;
- un valore numerico non valido: non un numero, un booleano, un decimale dove serve un intero,
  un valore non finito (`nan`, `inf`) o fuori intervallo;
- una cartella dello stato con permessi più larghi di `0o700` su POSIX (se manca, il server la
  crea con `0o700`);
- un certificato TLS senza chiave o una chiave senza certificato;
- una chiave `[mcp_server]` sconosciuta, compresa una che provi a dare un segreto per valore.

I messaggi nominano il file o l'impostazione, mai il contenuto di un segreto. Su Windows il
controllo dei permessi non si applica e il server lo dice in un avviso.

L'avvio non fa richieste di rete e non apre il browser; banner, telemetria e controllo degli
aggiornamenti di fastmcp restano spenti come su stdio.

All'arresto (segnale di terminazione) il server chiude entro 5 secondi le connessioni ancora
aperte, comprese quelle di streaming che i client MCP tengono aperte a lungo, e termina.

### Login e identità per richiesta

- Il server fa da resource server OAuth e da proxy verso Google con il client "Web" dell'ente,
  con gli scope `openid` ed `email`. Una richiesta MCP senza bearer token valido riceve `401`
  con l'indicazione di dove fare il login; nessuno strumento viene eseguito.
- Possono registrarsi solo client con redirect su loopback (`http://localhost:<porta>` e
  `http://127.0.0.1:<porta>`): il ponte, con la registrazione dinamica, e Claude Code, con il
  proprio documento di metadati. Un redirect diverso è rifiutato.
- Prima del redirect a Google il server mostra la propria pagina di consenso, la prima volta
  per ogni client; poi la scelta è ricordata.
- Nessun filtro d'accesso oltre al vincolo dell'app "Internal" del Workspace: entra chi ha un
  account dell'ente, e ciò che vede lo decidono i suoi permessi su Interacta.
- A ogni chiamata di uno strumento il server prende il token Google della persona dalla
  richiesta e usa la **sessione di quella persona**: un client Interacta e una cache del token
  in memoria, propri. Il token Interacta di una persona non serve mai la richiesta di un'altra.
  Se la persona presenta un token Google nuovo (rinnovato dal proxy), la sessione lo usa per lo
  scambio successivo con Interacta, senza nuovo login.
- Le chiamate di una persona passano una alla volta; quelle di persone diverse procedono in
  parallelo, fuori dal ciclo degli eventi, così una chiamata lenta non ferma le altre persone
  né `/health`. Il client verso Interacta resta sincrono (RNF-004). Le chiamate di una persona
  che aspettano il proprio turno non occupano i thread del server: molte chiamate in coda di una
  persona non fermano quelle delle altre.
- Una sessione senza chiamate per `--session-idle-timeout` secondi è chiusa, con il suo
  client. Oltre `--max-sessions` è chiusa la sessione usata meno di recente. Chiudere una
  sessione non toglie il login: alla chiamata successiva il server rifà lo scambio con
  Interacta. Un errore nella chiusura del client di una sessione tolta non tocca la chiamata in
  corso né le altre sessioni: resta un avviso nel log.
- Oltre `--rate-limit` chiamate al minuto di una persona lo strumento risponde con un errore
  `rate_limited` che dice di attendere; le altre persone non sono toccate. Il server non ritenta.
- Il server verifica il token Google della richiesta presso Google e ricorda una verifica
  riuscita per al più 5 minuti, mai oltre la scadenza del token: nelle richieste di quel periodo
  non contatta Google. Un accesso revocato dalla persona su Google smette di funzionare entro
  quel tempo.
- Se durante una verifica Google non risponde in tempo, non è raggiungibile o risponde con un
  errore del server (`5xx`), la richiesta riceve `503` con `Retry-After`, non `401`: il token
  non è stato rifiutato e il client non deve rifare il login. Il server non ritenta. Un token
  che Google rifiuta resta `401` (14-C16, 14-C20). Vale anche per un timeout durante la lettura
  della risposta di Google.
- La verifica presso Google rispetta i proxy HTTP dati dall'ambiente del servizio
  (`HTTPS_PROXY`), come lo scambio del codice e il rinnovo.
- Se Google non risponde quando un client rinnova i propri token (`POST /token`), la risposta è
  `503` con `Retry-After` e l'errore `temporarily_unavailable`, e il refresh token del client
  resta valido per un nuovo tentativo. Il ponte lo rispetta; un client che a un rinnovo fallito
  rifà comunque il login (Claude Code) non si può correggere dal server.

### Strumenti in rete

- Gli stessi 12 strumenti di lettura, con gli stessi argomenti, la stessa riduzione dei
  risultati e la stessa traduzione degli errori. L'elenco degli strumenti in rete coincide con
  quello su stdio senza `--enable-task-writes`. Nessuno strumento di scrittura.
- La descrizione di `get_current_identity` è riscritta una volta, uguale nei due modi: dice che
  il nome del profilo compare solo nel server locale e che nel server di rete l'identità è
  personale e arriva dal login sul server. È l'unica differenza dell'elenco su stdio rispetto
  alla spec 11.
- In rete `get_current_identity` restituisce l'utente Interacta della persona, il tipo
  `google_oauth2`, l'origine `server_login`, il tenant, le scritture spente e nessun avviso;
  non restituisce il nome di un profilo. Su stdio il risultato non cambia.
- Le istruzioni del server in rete dicono che agisce con l'identità della persona che ha fatto
  il login e mantengono l'avvertenza sul contenuto di terzi.
- Errori di autenticazione in rete (token Google rifiutato, rinnovo fallito, scambio rifiutato
  dal tenant, per esempio perché l'account Google non è collegato a un utente Interacta): stessa
  categoria `authentication`, con l'indicazione di rifare il login dal client MCP; il messaggio
  non nomina `pynteracta auth login`. Il server non apre mai il browser e resta attivo.

### Stato, segreti e log del server

- Lo stato del proxy OAuth (registrazioni dei client, refresh token Google delle persone, token
  emessi ai client) sta in un archivio su file nella cartella dello stato, cifrato. Dopo un
  riavvio con la stessa chiave del server le persone continuano senza nuovo login.
- La **chiave del server** è l'unico materiale da cui il server deriva, con etichette distinte,
  la chiave di cifratura dell'archivio, la chiave di firma dei token che emette ai client e la
  chiave dell'identificativo opaco delle persone. Non è derivata dal client secret: cambiare il
  client secret lascia l'archivio leggibile. Cambiare la chiave rende illeggibile l'archivio:
  il server parte lo stesso e chi si collega rifà il login.
- Il log di accesso di uvicorn è spento. Al suo posto, una riga per richiesta sullo standard
  error: metodo, percorso **senza query**, stato, durata e, quando c'è, l'identificativo opaco
  della persona.
- Le persone compaiono nei log applicativi solo con l'identificativo opaco: i primi caratteri
  di un HMAC-SHA256 del `sub` di Google con la chiave del server; stabile tra riavvii con la
  stessa chiave. Mai nome, email o `sub`.
- Bearer token MCP, token Google, authorization code, `state`, refresh token e client secret non
  compaiono in alcun log, neppure nei messaggi di errore del proxy OAuth di fastmcp, che restano
  sullo standard error a livello almeno `WARNING`, senza tracce e redatti. Nei messaggi di
  fastmcp, dell'SDK MCP e di uvicorn i testi passati come argomenti diventano `***` e i numeri
  restano; un messaggio che non si riesce a formattare compare comunque, senza argomenti.
- `GET /health`, senza autenticazione, risponde `200` con `{"status": "ok"}` e nient'altro;
  non fa richieste a Google né a Interacta.

### Ponte

- `pynteracta mcp bridge --url URL` è un processo stdio che inoltra al server di rete tutto ciò
  che il client MCP chiede: il client vede gli stessi strumenti del server. Lo standard output
  porta solo messaggi del protocollo; log e diagnostica vanno sullo standard error.
- Al primo collegamento, senza token salvati, il ponte apre il browser della persona per il
  login (consenso del server e account Google) e aspetta al più `--login-timeout` secondi
  (predefinito 300). I token che il server gli emette, con la registrazione del client, vanno
  nel portachiavi della postazione in una voce legata all'URL del server. Ai riavvii successivi
  il ponte li riusa e, quando scadono, li rinnova senza browser; se il rinnovo è rifiutato
  (per esempio dopo un cambio della chiave del server) apre di nuovo il browser.
- Due ponti della stessa persona verso lo stesso server avviati insieme fanno un solo login: il
  secondo aspetta che il primo abbia finito e usa i token salvati.
- Il server ruota il refresh token a ogni rinnovo, e Claude Desktop tiene vivi più ponti: quando
  il proprio token è scaduto, un ponte rilegge i token dal portachiavi prima di rinnovare, e
  rinnova uno alla volta con gli altri ponti. Così usa i token rinnovati da un altro ponte e non
  apre il browser.
- Se al rinnovo il server risponde con un errore `5xx` (per esempio perché Google non gli
  risponde), il ponte tiene i token, non apre il browser e restituisce un errore leggibile che
  dice di riprovare.
- Portachiavi non disponibile, o con un backend che conserva in chiaro su file: il ponte esce
  con codice `2` e lo dice sullo standard error, prima di parlare il protocollo; non scrive
  token su file.
- Server irraggiungibile, login annullato o scaduto: la richiesta del client riceve un errore
  leggibile che dice cosa è successo; nessun token è salvato da un login non completato. Lo
  stesso quando un altro ponte tiene il lock oltre `--login-timeout`.
- `pynteracta mcp bridge --logout --url URL` elimina dal portachiavi i token del ponte per quel
  server, senza rete; se non c'è nulla da eliminare lo dice in una nota. Esce con `0`. Non
  revoca il login presso il server né presso Google.
- Il ponte è l'unico componente MCP che apre il browser; il server, su stdio o in rete, non lo
  apre mai.

### Libreria

- `pynteracta.mcp_server.serve()` accetta il trasporto e le impostazioni del server di rete,
  con stdio come predefinito e lo stesso comportamento della spec 11 senza argomenti nuovi.
- Una funzione pubblica avvia il ponte e una elimina i suoi token, con gli stessi argomenti del
  comando.

### Documentazione

- La guida al server MCP si divide in tre pagine:
  - uso locale, quella che c'è già;
  - server di rete, per chi lo gestisce: client OAuth "Web" e URI di reindirizzamento, nome
    host con dominio pubblico nel DNS interno, TLS nel server o reverse proxy, file dei segreti
    e chiave del server, cartella dello stato, log, riavvii e cambio della chiave, sessioni e
    limiti;
  - ponte e collegamento diretto, per i colleghi: Claude Code e Claude Desktop.
- La guida dice che il server non è pensato per internet e che abilitarlo è una scelta
  dell'ente sul trattamento dei dati.
- Si aggiornano anche:
  - `docs/cli.md`, con le opzioni nuove di `mcp serve` e `mcp bridge`;
  - `docs/authentication.md`, per il login tramite il server;
  - la pagina API del server;
  - `docs/index.md` e `README.md`, senza numeri di versione;
  - il `CLAUDE.md`: mappa dei moduli, "Stack" e introduzione;
  - la riga ⏳ M38 in `ROADMAP.md`.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 14-C01 | Avviato senza `--transport` e con `--transport stdio`, il server su stdio supera senza modifiche i test della spec 11, e il suo elenco degli strumenti coincide con lo snapshot della spec 11 salvo la descrizione di `get_current_identity`. | RF-027, RF-028 |
| 14-C02 | Con `--transport http` e impostazioni valide, l'elenco degli strumenti ottenuto da un client MCP in HTTP coincide con lo snapshot di quello su stdio senza `--enable-task-writes`: 12 strumenti di lettura, stessi nomi, descrizioni, schemi e annotazioni. | RF-028 |
| 14-C03 | Senza la libreria MCP installata, `mcp serve --transport http`, `mcp bridge` e `mcp bridge --logout` escono con codice `2` e il messaggio sullo standard error nomina `pynteracta[mcp]`. | RF-028, RF-029, RF-026g |
| 14-C04 | Con una qualunque opzione di rete (`--host`, `--port`, `--public-url`, `--web-client-id`, `--client-secret-file`, `--server-key-file`, `--state-dir`, `--tls-cert-file`, `--tls-key-file`, `--session-idle-timeout`, `--max-sessions`, `--rate-limit`) e `--transport stdio`, il comando esce con codice `2` senza avviare il server. | RF-028 |
| 14-C05 | Con `--transport http` e un profilo con service account, il comando esce con codice `2`, il messaggio spiega che il server di rete agisce solo con l'identità personale di chi fa il login, e nessuna porta viene aperta. | RF-028 |
| 14-C06 | Con `--transport http` e `--enable-task-writes`, il comando esce con codice `2` e il messaggio dice che in rete il server è di sola lettura. | RF-028, RF-031 |
| 14-C07 | Con `--transport http` e `audit_log_bodies` oppure `audit_log_raw` attivi nel profilo, il comando esce con codice `2` e il messaggio nomina l'impostazione. | RNF-014 |
| 14-C08 | Con un URL pubblico `http://` su un nome diverso da `localhost` e `127.0.0.1`, il comando esce con codice `2`; con `http://localhost:<porta>` e `https://<nome>` l'avvio prosegue. | RF-028 |
| 14-C09 | Con `--public-url`, `--web-client-id`, `--client-secret-file` o `--server-key-file` assenti da opzione, variabile e file, il comando esce con codice `2` e nomina l'impostazione mancante. | RF-028 |
| 14-C10 | Su POSIX, con il file del client secret, della chiave del server o della chiave TLS mancante, vuoto o con permessi più larghi di `0o600`, il comando esce con codice `2`, il messaggio nomina il file, e lo standard error non contiene il contenuto del file (valore finto noto). Con una chiave del server più corta di 32 byte, esce con codice `2`. | RNF-014 |
| 14-C11 | Su POSIX, con una cartella dello stato con permessi più larghi di `0o700` il comando esce con codice `2`; con una cartella assente il server la crea con `0o700`. | RNF-014 |
| 14-C12 | Con solo `--tls-cert-file` o solo `--tls-key-file` il comando esce con codice `2`; con entrambi (certificato e chiave di prova) il server risponde in HTTPS e `GET /health` restituisce `200`. | RF-028 |
| 14-C13 | La stessa impostazione data come chiave di `[mcp_server]`, come variabile `PYNTERACTA_MCP_*` e come opzione assume il valore dell'opzione; senza opzione quello della variabile; senza variabile quello del file; senza nulla il predefinito della tabella in "Comportamento". | RF-028 |
| 14-C14 | Una chiave sconosciuta in `[mcp_server]`, comprese `client_secret` e `server_key`, fa uscire il comando con codice `2` nominando la chiave e senza mostrarne il valore; nessuna opzione né variabile `PYNTERACTA_MCP_*` accetta il valore di un segreto. | RNF-014 |
| 14-C15 | Dall'avvio fino alla prima richiesta di un client il server non fa alcuna richiesta HTTP verso Google o Interacta (nessuna rotta simulata viene chiamata) e non invoca il browser. | RF-028, RNF-013b |
| 14-C16 | Una richiesta MCP senza bearer token, o con un bearer non valido, riceve `401` con l'header `WWW-Authenticate`; nessuno strumento viene eseguito e nessuna richiesta parte verso Interacta. I metadati OAuth pubblicati dichiarano gli scope `openid` ed `email`. | RF-028 |
| 14-C17 | Con due persone A e B simulate (token Google e `sub` diversi, Interacta che risponde a ciascuna con il proprio utente), chiamate alternate e contemporanee a `get_current_identity` restituiscono a ciascuna il proprio utente, e ogni richiesta verso Interacta per conto di A porta il token Interacta ottenuto dallo scambio del token Google di A, mai quello di B. | RF-028 |
| 14-C18 | Mentre una chiamata di A è ferma su una risposta lenta di Interacta, una chiamata di B si completa e `GET /health` risponde; una seconda chiamata di A parte verso Interacta solo dopo la fine della prima. | RF-028, RNF-004 |
| 14-C19 | Quando il token Interacta di una persona è scaduto e la richiesta porta un token Google nuovo per lo stesso `sub`, lo scambio successivo con Interacta usa il token Google nuovo e la chiamata riesce, senza nuovo login. | RF-028 |
| 14-C20 | Quando lo scambio con Interacta risponde `401` o `403`, compreso il token Google rifiutato da Interacta allo scambio, lo strumento restituisce un errore `authentication` il cui testo invita a rifare il login dal client MCP e non contiene `pynteracta auth login`; una chiamata successiva riceve ancora una risposta dal server. Un token rifiutato da Google alla verifica non arriva allo strumento: la richiesta riceve `401`, come in 14-C16. | RF-028, RF-027d |
| 14-C21 | Una sessione senza chiamate per più di `--session-idle-timeout` secondi viene chiusa con il suo client; la chiamata successiva della stessa persona rifà lo scambio con Interacta e riesce. Con `--max-sessions 2` e tre persone, all'arrivo della terza è chiusa la sessione usata meno di recente. | RF-028 |
| 14-C22 | Con `--rate-limit 2`, la terza chiamata di A nello stesso minuto restituisce un errore `rate_limited` che dice di attendere e non fa richieste verso Interacta; nello stesso minuto una chiamata di B riesce. | RF-028, RF-027d |
| 14-C23 | In rete `get_current_identity` restituisce l'utente della persona, `identity_type` `google_oauth2`, l'origine `server_login`, il tenant, le scritture spente e nessun avviso, e non contiene il nome di un profilo; su stdio il risultato coincide con quello della spec 11. | RF-028, RF-027b |
| 14-C24 | Per ciascuno dei 12 strumenti di lettura, con le stesse risposte simulate di Interacta, il risultato in rete coincide con quello su stdio (escluso `get_current_identity`, coperto da 14-C23), e un errore di Interacta (`404`, `403`, timeout) produce in rete la stessa categoria e lo stesso testo che su stdio. | RF-028, RF-027b, RF-027d |
| 14-C25 | La registrazione dinamica di un client con redirect `http://localhost:<porta>/...` o `http://127.0.0.1:<porta>/...` è accettata; con un redirect su un altro host, o `https` verso un host esterno, è rifiutata. Un client che si presenta con il documento di metadati di Claude Code (servito da una rotta simulata) è accettato. | RF-028 |
| 14-C26 | Alla prima autorizzazione di un client la risposta è la pagina di consenso del server; dopo il consenso, una seconda autorizzazione dello stesso client nello stesso browser va direttamente al redirect verso Google. | RF-028 |
| 14-C27 | Dopo un login simulato completo, nessun file della cartella dello stato contiene in chiaro il refresh token Google, l'access token Google, il client secret o i token emessi al client (valori finti noti cercati nei byte). | RNF-014 |
| 14-C28 | Dopo un login simulato e un riavvio del server con la stessa chiave, il client rinnova i propri token con il refresh token avuto prima del riavvio e chiama uno strumento senza nuovo login. Con una chiave del server diversa il server parte, il rinnovo è rifiutato e la persona deve rifare il login; nessun errore non gestito. | RNF-014, RF-028 |
| 14-C29 | Con la stessa chiave del server e un client secret diverso, l'archivio scritto prima resta leggibile; la chiave di cifratura, quella di firma e quella dell'identificativo opaco derivate dalla stessa chiave del server sono diverse tra loro. | RNF-014 |
| 14-C30 | Una richiesta `GET /auth/callback?code=<codice finto>&state=<stato finto>` produce sullo standard error una riga di accesso con metodo, percorso senza query, stato e durata, e nessun log (accesso, applicativo, fastmcp, uvicorn) contiene il codice né lo stato. | RNF-014, RNF-001 |
| 14-C31 | In un flusso simulato completo (registrazione, login, chiamate riuscite e fallite, errore del proxy OAuth), l'insieme dei log catturati non contiene i bearer token MCP, i token Google, il refresh token, il client secret, la chiave del server, né email, nome o `sub` delle persone simulate. | RNF-014, RNF-001 |
| 14-C32 | Le righe di log che riguardano una persona portano l'identificativo opaco; lo stesso `sub` produce lo stesso identificativo dopo un riavvio con la stessa chiave e uno diverso con un'altra chiave; due `sub` diversi producono identificativi diversi. | RNF-014 |
| 14-C33 | `GET /health` senza autenticazione risponde `200` con il corpo esatto `{"status": "ok"}` e non chiama alcuna rotta simulata di Google o Interacta. | RF-028 |
| 14-C34 | Il ponte avviato come sottoprocesso, dopo `initialize`, `tools/list` e una chiamata inoltrata a un server simulato, scrive sullo standard output solo messaggi JSON-RPC validi, e le righe di log compaiono sullo standard error; l'elenco degli strumenti coincide con quello del server. | RF-029, RNF-013b |
| 14-C35 | Al primo avvio senza token salvati il ponte invoca il browser una volta con l'indirizzo di autorizzazione del server e, a login completato, salva i token nella voce del portachiavi legata all'URL del server; un secondo avvio con quei token non invoca il browser e chiama gli strumenti. | RF-029, RNF-012 |
| 14-C36 | Due ponti avviati insieme verso lo stesso URL, senza token salvati, invocano il browser una sola volta in tutto e completano entrambi la chiamata di uno strumento. | RF-029 |
| 14-C37 | Con il portachiavi assente o con un backend in chiaro su file, il ponte esce con codice `2`, lo standard error lo dice, lo standard output è vuoto e nessun file con token viene creato. | RF-029, RNF-012 |
| 14-C38 | Con l'URL di un server irraggiungibile, la richiesta del client riceve un errore che dice che il server non risponde; con il login annullato (errore nel redirect) o non completato entro `--login-timeout`, un errore che lo dice; in questi casi nessun token viene salvato e lo standard output porta solo messaggi del protocollo. | RF-029 |
| 14-C39 | `mcp bridge --logout --url URL` elimina la voce del portachiavi di quell'URL, senza richieste di rete, ed esce con `0`; senza voce salvata esce con `0` e una nota che non c'era nulla da eliminare. | RF-029 |
| 14-C40 | Né il server su stdio né quello di rete invocano il browser in alcun percorso coperto dai test (login, errori di autenticazione, rinnovo): la funzione che apre il browser, sostituita da una sonda, non è mai chiamata. | RNF-013b |
| 14-C41 | `pynteracta.mcp_server.serve()` chiamata senza argomenti nuovi si comporta come nella spec 11 (stdio); le funzioni pubbliche del ponte e del suo logout hanno gli stessi effetti dei comandi in 14-C35 e 14-C39. | RF-027e, RF-029 |
| 14-C42 | Dopo una verifica riuscita, altre richieste MCP con lo stesso token Google entro 5 minuti non chiamano né `tokeninfo` né `userinfo` di Google simulato; passati 5 minuti (orologio simulato), o alla scadenza del token se viene prima, la richiesta successiva verifica di nuovo. | RF-028 |
| 14-C43 | Con Google simulato che alla verifica va in timeout (anche durante la lettura della risposta), chiude la connessione o risponde `503`, una richiesta MCP con un token mai verificato riceve `503` con l'header `Retry-After`, non `401`; nessuno strumento viene eseguito, il corpo e i log non contengono il token. Con `tokeninfo` che risponde `400` la stessa richiesta riceve `401`. Il ponte che riceve `503` restituisce al client un errore leggibile e non invoca il browser. | RF-028, RF-029, RNF-014 |
| 14-C44 | Con uvicorn vero su `127.0.0.1` e una richiesta di streaming aperta che non finisce mai, al segnale di arresto il server termina entro 5 secondi, più un margine di tolleranza del test. | RF-028 |
| 14-C45 | Con due ponti vivi verso lo stesso URL e gli stessi token salvati, dopo la scadenza dell'access token il primo ponte rinnova e il secondo, alla sua chiamata successiva, usa i token salvati dal primo: il browser non viene invocato una seconda volta e tutte e due le chiamate riescono. | RF-029 |
| 14-C46 | Con `HTTPS_PROXY` nell'ambiente, il client HTTP con cui il server verifica i token presso Google instrada le richieste verso `oauth2.googleapis.com` attraverso quel proxy. | RF-028 |
| 14-C48 | Con il pool di thread del server ridotto a 2 e tre chiamate di A in coda dietro una sua chiamata ferma su una risposta lenta di Interacta, una chiamata di B si completa prima che quella di A sia sbloccata; alla fine tutte le chiamate di A riescono, una alla volta. | RF-028 |
| 14-C49 | Con un certificato TLS mancante, o con il client secret, la chiave del server o la chiave TLS illeggibili dall'utente del servizio, l'avvio è rifiutato con `ConfigurationError` che nomina l'impostazione e il file, senza il contenuto. | RF-028 |
| 14-C50 | Un messaggio di fastmcp, dell'SDK MCP o di uvicorn con argomenti numerici (`%d`) e testuali (`%s`) compare sullo standard error con i numeri e con `***` al posto dei testi; un messaggio che non si formatta compare senza argomenti; in nessun caso compare un errore del logging. | RNF-014 |
| 14-C51 | Con il lock del ponte tenuto da un altro processo oltre `--login-timeout`, la richiesta del client riceve un errore che dice che un altro ponte sta facendo il login. | RF-029 |
| 14-C52 | Quando la chiusura del client di una sessione tolta solleva un'eccezione, la chiamata in corso riesce, la sua sessione torna "non in uso" e si chiude più tardi per inattività come le altre; il log ha un avviso senza dettagli. | RF-028 |
| 14-C53 | Le impostazioni numeriche rifiutano con codice `2` un booleano, un decimale non intero per porta, tetto delle sessioni e limite di frequenza, e `nan` o `inf` per l'inattività; un decimale intero (`8765.0`) è accettato. | RF-028 |
| 14-C54 | Su stdio con `--enable-task-writes`, quando Interacta risponde `2xx` a `create_task`, `edit_task` o `delete_task` con un corpo che non è JSON o non è un oggetto, lo strumento restituisce l'errore `unknown_outcome` che dice di non ripetere senza controllare, e la richiesta di scrittura è partita una sola volta; un errore inatteso prima della richiesta di scrittura resta l'errore generico mascherato. | RF-027c, RNF-009 |
| 14-C55 | `pynteracta auth logout` su un profilo Google, quando il portachiavi si apre ma la lettura o l'eliminazione della sessione falliscono, non stampa "Google session removed"; dice che la sessione non è stata rimossa ed esce con un codice d'errore; con la sola revoca fallita il messaggio resta quello di 10-C29. | RF-026, RNF-012 |
| 14-C47 | Con Google simulato che al rinnovo va in timeout, chiude la connessione o risponde `503`, `POST /token` con il grant `refresh_token` riceve `503` con `Retry-After` e l'errore `temporarily_unavailable`, senza token nel corpo né nei log; tornato Google, lo stesso refresh token ottiene `200`. Il ponte che al rinnovo riceve un `5xx` non invoca il browser, conserva i token e restituisce un errore leggibile; tornato Google, la chiamata successiva riesce senza browser. | RF-028, RF-029 |

## Casi limite

- Profilo inesistente o configurazione non valida con `--transport http` → codice `2`, come su
  stdio (14-C09, comportamento della spec 11).
- Porta già occupata → il server esce con un errore leggibile sullo standard error, senza
  segreti; non si automatizza oltre il messaggio (comportamento di uvicorn).
- `--public-url` con una barra finale o un percorso → normalizzato come gli altri URL della
  libreria; il redirect di Google è `<URL pubblico>/auth/callback` (14-C08).
- Token Google scaduto durante una sessione → il client MCP riceve `401` e rinnova con il proxy;
  la chiamata successiva porta un token nuovo (14-C16, 14-C19).
- Account Google dell'ente non collegato a un utente Interacta → errore `authentication` alla
  prima chiamata (14-C20).
- Persona che revoca dall'account Google l'accesso dell'app → il rinnovo presso Google fallisce,
  il client deve rifare il login (14-C20, verifica manuale); il token già verificato funziona
  ancora per al più 5 minuti (14-C42).
- Google lento o irraggiungibile durante una verifica → `503` con `Retry-After`, nessun nuovo
  login (14-C43). Visto sul campo: due timeout di 10 s su circa 230 richieste, che con il `401`
  di fastmcp facevano riaprire il browser.
- Riavvio o aggiornamento del servizio con client collegati → il server si ferma entro 5 secondi
  invece di aspettare la chiusura degli stream (14-C44).
- Più ponti vivi della stessa persona (Claude Desktop ne avvia due o tre) alla scadenza del
  token → uno rinnova, gli altri rileggono i token dal portachiavi; nessun nuovo login (14-C45).
- Server dietro un proxy HTTP in uscita → la verifica presso Google passa dal proxy (14-C46).
- Google che non risponde al rinnovo → `503`, refresh token ancora valido; il ponte riprova alla
  chiamata successiva senza browser (14-C47).
- Un agente che manda molte chiamate insieme mentre Interacta è lenta → le sue chiamate aspettano
  in coda senza occupare thread; le altre persone continuano a essere servite (14-C48).
- Stessa persona da due client (Claude Code e ponte) → la stessa sessione per `sub`, chiamate una
  alla volta (14-C18).
- Tetto delle sessioni raggiunto mentre una chiamata è in corso → la sessione in uso non è chiusa
  durante la chiamata (14-C21).
- Chiave del server cambiata → archivio illeggibile, login da rifare, nessun crash (14-C28).
- Archivio corrotto o scritto da un'altra versione → trattato come illeggibile, come una chiave
  diversa (14-C28).
- Ponte con un URL diverso (altro server, o lo stesso con un'altra scrittura) → voce del
  portachiavi distinta, nuovo login (14-C35).
- Rinnovo dei token del ponte rifiutato dal server → il ponte apre di nuovo il browser (14-C35).
- Ponte avviato da Claude Desktop due volte → un login (14-C36).
- Richiesta con query su un percorso qualunque (non solo `/auth/callback`) → la query non entra
  nel log di accesso (14-C30).
- Windows come sistema del server → il controllo dei permessi non si applica, avviso sullo
  standard error; la guida raccomanda Linux.

## Dati personali e segreti

- **Passano dal server di rete**: il token Google di ogni persona (dalla richiesta), il token
  Interacta ottenuto dallo scambio, i dati che gli strumenti leggono dal tenant con i permessi
  di quella persona (contenuti di post, commenti e task, nomi ed email). Arrivano al client MCP
  della persona e da lì al fornitore del modello, come su stdio (PRD §6); in rete abilitare il
  server è una scelta dell'ente, non della singola persona.
- **In memoria**: per ogni persona, il client Interacta con la cache del token, fino alla
  chiusura della sessione (inattività, tetto, riavvio).
- **Su disco, cifrato con una chiave derivata dalla chiave del server**: registrazioni dei
  client, refresh token Google delle persone, token emessi ai client, scelte di consenso.
  Restano fino alla scadenza decisa da Google o dal proxy, o finché il gestore non cancella la
  cartella dello stato o cambia la chiave (tutti rifanno il login). La persona può revocare
  l'accesso dell'app dal proprio account Google.
- **Segreti del server**: client secret del client "Web", chiave del server, chiave TLS, solo in
  file riservati all'utente del servizio, mai in `config.toml`, mai in un argomento di riga di
  comando, mai in una variabile d'ambiente, mai nei log. L'id del client "Web" non è un segreto
  e può stare in `config.toml`.
- **Sulla postazione (ponte)**: registrazione del client e token emessi dal server, nel
  portachiavi di sistema, fino a `--logout`; mai su file.
- **Mai nei log**: bearer token MCP, token Google e Interacta, authorization code, `state`,
  refresh token, client secret, chiave del server, query delle richieste, nome, email o `sub`
  delle persone. Le persone compaiono con l'identificativo opaco. Nessun audit log con i body e
  nessun audit log senza redazione in rete.
- **Minimizzazione**: scope Google `openid` ed `email`, il minimo per lo scambio con Interacta;
  nessuna lista di persone ammesse sul server; `/health` non dice nulla oltre a `ok`.

## Requisiti nuovi

Id provvisori; entrano nel PRD con il task di chiusura, come sottorequisiti dei requisiti
ombrello decisi da ADR 0003.

- RF-028a. Avvio: `pynteracta mcp serve --transport http`, stdio predefinito; impostazioni con
  precedenza opzione > `PYNTERACTA_MCP_*` > tabella `[mcp_server]` > predefinito; segreti solo
  da file riservati; rifiuti all'avvio con codice `2` (service account, scritture, audit con i
  body o senza redazione, URL pubblico non `https` fuori da loopback, impostazioni o file
  mancanti, permessi larghi, TLS incompleto, chiavi sconosciute); avvio senza rete e senza
  browser; all'arresto le connessioni ancora aperte si chiudono entro 5 secondi.
- RF-028b. TLS terminato dal server con certificato e chiave, oppure da un reverse proxy davanti.
- RF-028c. Login: proxy OAuth verso Google con il client "Web", scope `openid` ed `email`;
  registrazione solo di client con redirect su loopback e del documento di metadati di Claude
  Code; pagina di consenso alla prima autorizzazione di ogni client, poi ricordata; nessun
  filtro d'accesso oltre all'app "Internal". La verifica del token presso Google è ricordata
  per al più 5 minuti, mai oltre la scadenza del token; se Google non risponde alla verifica la
  richiesta riceve `503` con `Retry-After`, non `401`; lo stesso al rinnovo (`POST /token`), con
  l'errore `temporarily_unavailable`. La verifica rispetta i proxy dell'ambiente.
- RF-028d. Sessioni per persona in memoria (client Interacta e cache del token), chiamate una
  alla volta per persona e in parallelo tra persone fuori dal ciclo degli eventi, con le
  chiamate in attesa che non occupano thread; chiusura per inattività (predefinito 1 h) e oltre
  un tetto (predefinito 200, la meno recente).
- RF-028e. Limite di frequenza per persona sulle chiamate agli strumenti (predefinito 60 al
  minuto), con errore `rate_limited`.
- RF-028f. Strumenti in rete: i 12 di lettura, identici a stdio; `get_current_identity` con
  l'origine `server_login` e senza nome di profilo; errori di autenticazione con l'invito a
  rifare il login dal client.
- RF-028g. `GET /health` senza autenticazione, risposta `{"status": "ok"}` e nient'altro.
- RF-029a. Ponte: `pynteracta mcp bridge --url URL [--login-timeout]`, token nel portachiavi in
  voci legate all'URL del server, divise in parti di al più 1000 caratteri con un indice (entro
  il limite di Gestione credenziali di Windows), un solo login per più ponti avviati insieme,
  token riletti dal portachiavi e rinnovo uno alla volta tra i ponti vivi, nuovo login nel
  browser se il rinnovo è rifiutato; `--logout` elimina indice e parti senza rete.
- RF-029b. Errori del ponte: portachiavi assente o in chiaro → codice `2` prima del protocollo;
  server irraggiungibile, login annullato o scaduto → errore leggibile dal client, nessun token
  salvato.
- RNF-014a. Archivio dello stato del server cifrato su file, in una cartella `0o700`; una sola
  chiave del server (almeno 32 byte, file `0o600`), da cui si derivano con etichette distinte la
  cifratura dell'archivio, la firma dei token emessi e l'identificativo opaco; mai derivata dal
  client secret.
- RNF-014b. Log del server di rete: log di accesso di uvicorn spento, sostituito da una riga
  per richiesta con metodo, percorso senza query, stato, durata e identificativo opaco; persone
  indicate con i primi caratteri di un HMAC-SHA256 del `sub` di Google.

Precisazioni di requisiti esistenti, con il task di chiusura:

- RF-027: il server ha due trasporti; la descrizione del server realizzato dalla spec 11 vale
  per stdio.
- RF-027b: descrizione di `get_current_identity` comune ai due modi.
- RF-027d: categoria `rate_limited`; i suggerimenti degli errori di autenticazione dipendono dal
  trasporto.
- RF-027e: `serve()` accetta il trasporto e le impostazioni del server di rete; funzioni
  pubbliche del ponte.
- RNF-001: realizzata l'estensione ad ADR 0003 (bearer token MCP, query del log di accesso).
- RNF-012: il ponte conserva i propri token nel portachiavi (realizzato).
- RNF-013b: realizzato.
- PRD §1, §5 e §7: il server di rete e il ponte non sono più "da realizzare".

## Fuori ambito

- Scritture in rete: spec 16 (RF-031).
- Ricerca di utenti e gruppi: spec 15 (RF-030).
- Server raggiungibile da internet, per claude.ai e mobile (PRD §7).
- Estensione di Claude Desktop che impacchetta il ponte.
- Risorse e prompt MCP.
- Logout lato server per una persona, o revoca dei suoi token da parte del gestore: la persona
  revoca dal proprio account Google, il gestore può cancellare tutto lo stato.
- Lista di email o gruppi ammessi sul server.
- Endpoint di stato con dettagli (versione, sessioni, metriche).
- Un comando che genera la chiave del server: la guida mostra come crearla con strumenti
  standard.
- Un extra distinto per il server di rete (ADR 0004).

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Stato del proxy OAuth in un archivio cifrato su file | Sola memoria; tutte e due a scelta | Con la sola memoria ogni riavvio o aggiornamento obbliga tutti a rifare il login (prova del prototipo). Una sola modalità da testare |
| Client secret, chiave del server e chiave TLS solo da file riservati (`0o600`), con il percorso in opzione, variabile o `config.toml` | Valore in variabili d'ambiente; file o variabile | Le variabili d'ambiente si leggono dal processo e finiscono in dump e unità di servizio; i file riservati sono la forma delle credenziali di systemd e dei secret dei container |
| Una sola chiave del server da cui si derivano cifratura, firma e identificativo opaco; mai derivata dal client secret | Chiave derivata dal client secret (predefinito di fastmcp); chiavi separate per ogni uso | Cambiare il client secret non deve rendere illeggibile l'archivio, e il client secret non deve proteggere da solo i refresh token. Una chiave sola, con derivazioni distinte, è un solo file da custodire |
| Trasporto di rete e ponte nell'extra `mcp` | Extra alias `mcp-http`; extra `mcp` ridotto | ADR 0004: con fastmcp 4.2.x un extra distinto non aggiungerebbe pacchetti |
| Impostazioni con opzioni, variabili `PYNTERACTA_MCP_*` e tabella `[mcp_server]` di `config.toml` | Solo opzioni e variabili; campi `mcp_*` nel profilo | Scelta del maintainer: la tabella distingue il servizio dalla CLI e nomina il profilo del tenant |
| TLS nel server con certificato e chiave, oppure reverse proxy davanti | Solo reverse proxy; solo TLS nel server | Scelta del maintainer: il server può stare da solo in una rete piccola o dietro l'infrastruttura esistente |
| URL pubblico obbligatoriamente `https`, salvo `localhost` e `127.0.0.1` | Nessun controllo | Google accetta il redirect solo su `https` fuori da loopback; meglio un rifiuto all'avvio che un login che fallisce |
| Registrazione solo con redirect su loopback, più il documento di metadati di Claude Code; consenso ricordato | Loopback senza consenso; consenso a ogni login | Il consenso difende da un client registrato da altri che porta una persona ad autorizzarlo; ricordarlo toglie l'attrito dopo la prima volta |
| Nessun filtro d'accesso oltre all'app "Internal" | Lista di email; dominio email | I permessi li decide Interacta; una lista di email sarebbe un dato personale in più sul server |
| Sessioni chiuse per inattività (1 h) e oltre un tetto (200), configurabili | Solo inattività; mai chiuse | Memoria limitata e nessun token Interacta tenuto per chi non usa più il server; il login resta nell'archivio |
| Limite di frequenza per persona (60 al minuto), configurabile | Nessun limite; limite globale | Ferma un agente in loop senza rallentare le altre persone |
| Log di accesso proprio, senza query | Log di accesso spento | Chi gestisce il servizio vede chi usa il server e gli errori `401` senza authorization code e `state` |
| Identificativo opaco: HMAC-SHA256 del `sub` con una chiave del server, troncato | Id casuale per sessione; `sub` in chiaro | Stabile tra riavvii per indagare un problema di una persona, non reversibile senza la chiave |
| `GET /health` minimo | Con versione e sessioni; nessun endpoint | Serve al monitoraggio e al reverse proxy senza dire nulla a chi è nella rete interna |
| `mcp serve --transport stdio\|http` | Comando separato `mcp serve-http` | Un solo punto d'ingresso, come la funzione di libreria |
| Descrizione di `get_current_identity` riscritta una volta, uguale nei due modi | Descrizioni diverse per modo | L'elenco degli strumenti deve coincidere tra stdio e rete; le istruzioni del server, che non fanno parte dell'elenco, cambiano per modo |
| In rete rifiutati anche `audit_log_raw` oltre a `audit_log_bodies` | Rifiutare solo `audit_log_bodies`, come dice l'ADR | `audit_log_raw` toglie la redazione e metterebbe nei log i token delle persone, che RNF-014 vieta |
| Ponte: token nel portachiavi per URL, lock tra processi, `--logout` | Lock senza logout; nessun lock | Claude Desktop avvia il ponte due volte (prototipo); chi cambia account deve poter dimenticare i token |
| Verifiche sul campo bloccanti: rinnovo dopo un'ora, due persone, nome DNS interno con certificato; informativa: connettore `https` diretto di Desktop | Tutte bloccanti; solo le prime due | Le prime tre dicono se il server funziona nel suo ambiente vero; la quarta decide solo cosa dice la guida |
| Verifica presso Google ricordata 5 minuti per token, mai oltre la scadenza (2026-12-01) | Nessuna cache, come nella prima versione; durata configurabile | Sul campo ogni richiesta passava da Google (250–400 ms) e un timeout raro faceva rifare il login. 5 minuti tolgono quasi tutte le verifiche e lasciano breve la finestra di un accesso revocato; un'impostazione in più non serve finché nessuno la chiede |
| Google irraggiungibile alla verifica → `503` con `Retry-After` (2026-12-01) | `401`, come fa fastmcp; ritentare la verifica | Un `401` dice al client che il token non vale e lo porta a rifare il login nel browser; un `503` dice di riprovare. Ritentare allungherebbe ogni attesa oltre i 10 s del timeout |
| Il ponte rilegge i token dal portachiavi e rinnova sotto il lock del ponte (2026-12-01) | Token solo in memoria per processo, come fa l'SDK; un solo ponte per postazione | Il server ruota il refresh token (uso singolo): con due ponti vivi il secondo rinnoverebbe con un token già consumato e riaprirebbe il browser ogni ora. Quanti ponti avviare lo decide Claude Desktop |
| Google che non risponde al rinnovo → `503` `temporarily_unavailable`, senza ritentare (2026-12-01) | `500`, com'era; un nuovo tentativo del server verso Google | Il `503` dice al client di riprovare e non consuma il refresh token; il ponte, che è nostro, lo rispetta. Un nuovo tentativo del server resta escluso come per la verifica |
| Coda per persona prima del pool di thread (2026-12-01) | Solo il lock della sessione, preso dentro il thread; un pool più grande | Con il solo lock ogni chiamata in attesa teneva un thread: 40 chiamate di una persona, sotto il limite di 60 al minuto, esaurivano il pool e fermavano tutti. Un pool più grande sposta soltanto la soglia |
| Risposta illeggibile a una scrittura MCP → `unknown_outcome` (2026-12-01) | Errore generico mascherato, com'era | La scrittura può essere già applicata: l'errore generico non dice di controllare, e il modello potrebbe ripeterla creando un doppione (RNF-009) |
| `auth logout` distingue il guasto del portachiavi dalla revoca fallita (2026-12-01) | Un solo ramo di errore, com'era | Il ramo della revoca fallita dichiarava rimossa una sessione che il portachiavi non aveva né letto né eliminato |
| Arresto entro 5 secondi (2026-12-01) | Attesa senza limite, come uvicorn; `TimeoutStopSec` nell'unità systemd | Sul campo lo stop aspettava gli stream dei client e systemd uccideva il processo dopo 90 s. Il limite sta nel server, così vale anche fuori da systemd |

## Verifica manuale

Non si automatizzano: servono il tenant, Google, un nome DNS e client MCP reali. Gli esiti vanno
in `specs/bozze/verifiche-spec-14.md`; le prime tre sono condizione per chiudere la spec.

1. **Rinnovo dopo la scadenza dell'ora** (bloccante): con Claude Code collegato al server, una
   chiamata dopo più di un'ora dal login riesce senza nuovo login; il proxy ha rinnovato il
   token Google e il server ha rifatto lo scambio con Interacta.
2. **Due persone insieme, una delle quali utente ordinario** (bloccante): ognuna vede con
   `get_current_identity` il proprio utente e con `list_communities` le proprie community; il
   log del server mostra due identificativi opachi e nessuna email.
3. **Nome DNS interno con certificato** (bloccante): server raggiungibile con un nome a dominio
   pubblico risolto dal DNS interno, in `https` (TLS nel server o reverse proxy); Google accetta
   il redirect e il login si completa da Claude Code e dal ponte in Claude Desktop. Dopo un
   riavvio del server nessuno rifà il login.
4. **Connettore `https` diretto di Claude Desktop verso il nome interno** (informativa): dice se
   il collegamento parte dalla postazione o dai server di Anthropic, quindi se il ponte è
   necessario o solo comodo. L'esito decide il testo della guida.

## Domande aperte

Nessuna.
