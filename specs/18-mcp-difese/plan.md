# Piano 18 – Difese del server MCP: task nel tetto, traccia delle scritture, pulizia dello stato

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Tre interventi indipendenti sul server MCP, nell'ordine in cui toccano meno codice comune.

1. **Task nel tetto.** Il gruppo `tasks` smette di essere un'eccezione nella politica delle
   scritture: resta solo la distinzione "richiede l'allowlist", che vale per gli altri tre
   gruppi. Gli strumenti dei task controllano il tetto prima di rileggere, come già fanno
   quelli dei post.
2. **Traccia delle scritture.** `WritePhase`, che ogni strumento di scrittura crea già, porta
   anche strumento, gruppo e id noti. `ServerContext.session()`, da cui ogni strumento passa,
   scrive la riga all'uscita: è l'unico punto che vede sia l'esito riuscito sia l'errore già
   classificato.
3. **Pulizia dello stato.** Il provider OAuth riceve la durata delle registrazioni, che
   fastmcp 4.2.7 sa già applicare e rinnovare. Un modulo nuovo dà la scadenza alle
   registrazioni già salvate e cancella le voci scadute, all'avvio e ogni ora, da un task
   avviato nel `lifespan` del server.

Il ponte non dovrebbe cambiare: dimentica già una registrazione che il server non riconosce.
Un test di caratterizzazione lo dimostra prima di toccare il server (vedi Rischi).

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/mcp_server/writes.py` | modificato | `WriteGroup.budgeted` sostituita da `needs_allowlist`; `WritePolicy.budgeted` vera con qualunque gruppo acceso; docstring |
| `src/pynteracta/mcp_server/server.py` | modificato | `require_budget()` e `send_write()` contano ogni gruppo; `write_identity()` dà un numero con qualunque gruppo; `session()` scrive la riga della traccia; `send_write()` segna la prova e gli id creati; `key_value` tra i logger di terze parti |
| `src/pynteracta/mcp_server/tools_write.py` | modificato | `require_budget()` all'inizio dei tre strumenti; frase `LIMIT` (spostata qui da `tools_posts.py`) nelle descrizioni; `WritePhase` con strumento, gruppo e id |
| `src/pynteracta/mcp_server/tools_posts.py` | modificato | importa `LIMIT`; `WritePhase` con strumento, gruppo e id per i cinque strumenti di scrittura |
| `src/pynteracta/mcp_server/errors.py` | modificato | `WritePhase` con `tool`, `group`, `ids`, `dry_run` e `note()` |
| `src/pynteracta/mcp_server/trace.py` | nuovo | `write_outcome()` (esito da fase ed errore) e `log_write()` (la riga, con i soli campi ammessi); non importa fastmcp |
| `src/pynteracta/mcp_server/sources.py` | modificato | `ClientSource.trace_person()`: `None` su stdio, identificativo opaco in rete (`PersonSessions` riceve la funzione) |
| `src/pynteracta/mcp_server/state_cleanup.py` | nuovo | `StateCleaner`: scadenza alle registrazioni senza scadenza, `cull()` dell'archivio, ciclo orario; non importa fastmcp |
| `src/pynteracta/mcp_server/http_server.py` | modificato | durata passata al provider; `_state_store()` restituisce anche l'archivio su file; `lifespan` che avvia e ferma la pulizia; funzione dell'id opaco a `PersonSessions` |
| `src/pynteracta/mcp_server/http_settings.py` | modificato | impostazione `client_registration_ttl` (intero ≥ 1, predefinito `2592000`) |
| `src/pynteracta/mcp_server/__init__.py` | modificato | argomento `client_registration_ttl` di `serve()`; docstring di `max_writes` |
| `src/pynteracta/cli/mcp.py` | modificato | opzione `--client-registration-ttl`; help di `--max-writes` |
| `tests/unit/test_mcp_writes.py`, `test_mcp_write_groups.py`, `test_mcp_server_write.py`, `test_mcp_server_posts.py`, `test_mcp_server_read.py` | modificati | tetto sui task; i test di 15-C15 e 15-C11 che fissano l'esclusione dei task cambiano con ADR 0008 |
| `tests/unit/test_mcp_write_trace.py` | nuovo | traccia su stdio e funzioni di `trace.py` |
| `tests/unit/test_mcp_http_writes.py`, `test_mcp_http_logs.py` | modificati | tetto per persona sui task; traccia in rete, id opaco, assenza di contenuti |
| `tests/unit/test_mcp_http_state.py` | nuovo | scadenza delle registrazioni, pulizia, registrazioni già salvate |
| `tests/unit/test_mcp_http_startup.py`, `test_cli_mcp.py` | modificati | impostazione nuova e sua precedenza |
| `tests/unit/test_mcp_bridge.py` | modificato | ponte con registrazione non più valida |
| `tests/unit/test_mcp_fastmcp_contract.py` | modificato | contratti nuovi su fastmcp e py-key-value (vedi Rischi) |
| snapshot `syrupy` dell'elenco degli strumenti | rigenerati | descrizioni dei task con la frase sul limite |
| `docs/guides/mcp-server.md`, `docs/guides/mcp-network-server.md`, `docs/cli.md`, `docs/logging.md` | modificati | tetto esteso ai task, traccia e suoi campi, scadenza delle registrazioni |
| `CLAUDE.md` | modificato | tabella dei moduli: `trace.py`, `state_cleanup.py`, tetto senza eccezione dei task |
| `specs/prd.md`, `ROADMAP.md`, `PROGRESS.md` | modificati alla chiusura | RNF-014c, RNF-014d, RF-028a, RF-031b; riga M42; sezione M42 |

## Modello dati e migrazioni

Nessun modello nuovo. Cambia lo stato su disco del server di rete:

- le registrazioni dei client (`mcp-oauth-proxy-clients`) scritte d'ora in poi hanno una
  scadenza, rinnovata da fastmcp a ogni scambio o rinnovo di token;
- **migrazione all'avvio**: ogni registrazione senza scadenza che il server decifra con la
  propria chiave è riscritta con la scadenza `ora + client_registration_ttl`. Si ripete a
  ogni avvio ed è idempotente: dopo la prima volta non trova più voci senza scadenza. Le voci
  che non si decifrano non sono toccate;
- nessun passo manuale per chi gestisce il server, nessun cambio di formato dei file.

## Flussi

```
Scrittura di uno strumento (tutti i gruppi)
  write = WritePhase(tool=..., group=...)
  with ctx.session(write) as client:
      validazione argomenti            → ArgumentError: nessuna riga
      ctx.require_budget(group)        → WriteLimitReachedError: riga write_limit_reached
      rilettura, write.note(post_id, community_id, task_id)
      ctx.check_community(...)         → WriteNotAllowedError: riga write_not_allowed
      ctx.send_write(...)
          prova  → write.dry_run = True, nessun invio, tetto intatto
          invio  → budget.consume(); write.begin(); send(); write.note(id creati)
  uscita di session():
      senza errore, dry_run            → riga dry_run
      senza errore, request partita    → riga ok
      errore, request partita          → riga conflict | unknown_outcome | error (+ categoria)
      errore prima dell'invio diverso dai due rifiuti → nessuna riga
  la riga: strumento, gruppo, esito, id noti, persona (solo in rete)

Avvio del server di rete (lifespan)
  1. registrazioni senza scadenza e decifrabili → riscritte con la scadenza
  2. cull() dell'archivio su file
  3. task in background: ogni 3600 s cull(); un errore → avviso con il tipo, il ciclo continua
  arresto → il task è annullato

Registrazione scaduta
  client con client_id scaduto → il server non lo trova → client sconosciuto
  ponte → dimentica registrazione e token, si registra, apre il browser per il login
```

## Interfaccia

- Opzione `--client-registration-ttl SECONDS` di `pynteracta mcp serve --transport http`,
  con help in inglese; su stdio non ha effetto, come le altre opzioni di rete.
- Help di `--max-writes`: non dice più che vale solo per `comments`, `posts` e `workflow`.
- Descrizioni di `create_task`, `edit_task` e `delete_task`: aggiungono la frase `LIMIT`,
  identica a quella degli altri strumenti di scrittura.
- Nessuno strumento nuovo, nessun campo nuovo nei risultati. `writes_remaining` passa da
  `null` a un numero con i soli task accesi.
- Riga di log `mcp.write` al livello `INFO`, logger `pynteracta.mcp_server.trace`, con i campi
  `tool`, `group`, `outcome`, `community_id`, `post_id`, `task_id`, `comment_id` (solo quelli
  noti), `category` (solo per `outcome: error`) e `person` (solo in rete).

## Configurazione

| Impostazione | Opzione | Variabile | `[mcp_server]` | Predefinito |
|---|---|---|---|---|
| durata delle registrazioni dei client, in secondi | `--client-registration-ttl` | `PYNTERACTA_MCP_CLIENT_REGISTRATION_TTL` | `client_registration_ttl` | `2592000` (30 giorni) |

Precedenza e validazione come le altre impostazioni numeriche (`_number`, intero ≥ 1). Va
aggiunta alla tabella delle impostazioni di `docs/guides/mcp-network-server.md`. L'intervallo
della pulizia (un'ora) non è configurabile.

## Sicurezza e dati personali

- **Dati personali fuori dai log.** `log_write()` accetta solo i campi elencati in
  "Interfaccia": gli id passano da un elenco chiuso di nomi, così un campo nuovo non entra
  per sbaglio. Nessun argomento degli strumenti è passato alla riga. Gli id di utenti e
  gruppi non hanno un nome ammesso. Il test 18-C13 cerca valori riconoscibili in tutti i log.
- **Persone con identificativo opaco.** In rete la persona è `ServerKeys.opaque_id(sub)`, la
  stessa funzione della riga di accesso; il `sub` non lascia `PersonSessions`.
- **Token e segreti mai nei log.** La traccia non vede richieste né risposte. La pulizia
  registra solo il tipo di un errore e il numero di voci, mai percorsi con chiavi o contenuti.
- **Logger di terze parti.** `cull()` di py-key-value registra un avviso con percorso e
  traccia per un file che non legge: `key_value` entra in `THIRD_PARTY_LOGGERS`, così passa
  dal gestore che toglie tracce e argomenti.
- **Canale stdio.** La traccia usa structlog, già portato sullo standard error da `serve()`.
- **Nessuna operazione ripetuta.** Il tetto conta le scritture partite e non introduce
  ritentativi; la pulizia non tocca Interacta.
- **Le difese stanno sul server.** Il tetto sui task non dipende dal client (ADR 0003,
  ADR 0008).
- **Segreti del server di rete.** La migrazione decifra le registrazioni in memoria con la
  chiave già derivata e le riscrive attraverso lo stesso archivio cifrato: niente in chiaro
  su disco.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `bridge_client.LockedClient.__aenter__` | con una registrazione che il server non riconosce più, il ponte la dimentica e rifà il login una volta; oggi non ha un test | `test_mcp_bridge.py`: server in processo, registrazione cancellata dallo stato, il ponte completa il login con il browser simulato |
| `http_server._state_store` | una registrazione scritta senza scadenza si rilegge dopo un riavvio con la stessa chiave | `test_mcp_http_state.py`: registra, ricostruisce il server sulla stessa cartella, il client è riconosciuto |
| `ServerContext.session` | gli errori prima dell'invio e dopo l'invio danno le categorie di oggi | già coperto da `test_mcp_server_errors.py` e `test_mcp_server_write.py`: nessun test nuovo |
| `writes.WritePolicy` | l'allowlist è richiesta per `comments`, `posts`, `workflow` e non per i soli `tasks` | già coperto da `test_mcp_writes.py` (15-C05…15-C07): devono restare verdi senza modifiche |

I test che fissano l'esclusione dei task dal tetto (`test_mcp_write_groups.py`, 15-C15 e
15-C11) non sono caratterizzazione da conservare: descrivono il comportamento che ADR 0008
supera, e cambiano nello stesso task che cambia il codice.

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 18-C01 | stdio, soli task, `max_writes=2`: creazione riuscita, modifica con `409`, terza chiamata `write_limit_reached` e nessuna richiesta in più sulle rotte simulate | unitario |
| 18-C02 | stdio, `tasks` e `comments`, `max_writes=2`: un task, un commento, poi rifiuto di un terzo strumento | unitario |
| 18-C03 | `get_current_identity` con i soli task: `writes_remaining` uguale a `max_writes`, poi `max_writes - 1` | unitario |
| 18-C04 | argomenti non validi, post fuori allowlist e prova sui task: `writes_remaining` invariato | unitario |
| 18-C05 | rete, `max_writes=1`, persone A e B: A esaurisce e riceve il rifiuto, la scrittura di B parte | unitario (server in processo) |
| 18-C06 | snapshot dell'elenco degli strumenti; la frase `LIMIT` compare nelle tre descrizioni dei task | unitario |
| 18-C07 | per ciascuno degli otto strumenti di scrittura, una riga `mcp.write` con `outcome: ok`, strumento, gruppo e id; id creato per `create_post`, `create_task`, `add_comment` | unitario (parametrico) |
| 18-C08 | `409`, timeout dopo l'invio e `403` sulla scrittura: una riga con `conflict`, `unknown_outcome`, `error` | unitario |
| 18-C09 | community fuori allowlist e tetto esaurito: una riga con il motivo, nessuna richiesta di scrittura | unitario |
| 18-C10 | `--dry-run-writes`: una riga `dry_run` per strumento, nessuna riga `ok` | unitario |
| 18-C11 | lettura, argomenti non validi, validazione dei campi: nessuna riga `mcp.write` | unitario |
| 18-C12 | rete: `person` della riga `mcp.write` uguale a quello della riga di accesso della stessa richiesta; stdio: campo assente | unitario (server in processo) |
| 18-C13 | sequenza completa in rete e su stdio con valori sentinella in titolo, descrizione, commento, campi, nome, email: assenti da tutti i log catturati, insieme a `sub` e token | unitario |
| 18-C14 | server stdio in sottoprocesso: `mcp.write` sullo standard error, standard output solo JSON-RPC | unitario (sottoprocesso, come `test_mcp_server_stdio.py`) |
| 18-C15 | rete, orologio di py-key-value spostato oltre la durata: `/authorize` con il `client_id` risponde come per un client sconosciuto | unitario (server in processo) |
| 18-C16 | scambio del codice al giorno 29, orologio al giorno 40: il client è ancora riconosciuto | unitario (server in processo) |
| 18-C17 | precedenza opzione > variabile > file > predefinito in `resolve_http_settings`; valori `0`, `-1`, `1.5`, `abc` → `ConfigurationError`; dalla CLI codice `2` con il nome dell'impostazione | unitario |
| 18-C18 | cartella dello stato con una voce scaduta e una valida: dopo l'avvio del `lifespan` resta solo la valida | unitario |
| 18-C19 | `lifespan` attivo con intervallo ridotto e orologio spostato: il file della voce scaduta sparisce senza riavvio | unitario |
| 18-C20 | `cull()` che solleva `OSError`: il ciclo continua, una richiesta contemporanea riesce, un avviso con il solo tipo dell'errore | unitario |
| 18-C21 | registrazione scritta senza scadenza, riavvio: ha la scadenza, e il client ottiene token senza registrarsi di nuovo; una voce scritta con un'altra chiave resta byte per byte | unitario (server in processo) |
| 18-C22 | ponte con registrazione scaduta sul server: nuova registrazione, login con il browser simulato, chiamata riuscita | unitario (ponte e server in processo) |
| 18-C23 | `uv run mkdocs build --strict`; le quattro pagine nominano tetto sui task, `mcp.write` e `client_registration_ttl` | controllo di verifica |

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| La riga della traccia esce da `ServerContext.session()` | Da `send_write()`; da un middleware di fastmcp | `send_write()` non vede gli errori dopo l'invio né i rifiuti dell'allowlist; un middleware non conosce fase, id ed esito classificato |
| Strumento, gruppo e id viaggiano in `WritePhase` | Un oggetto nuovo accanto a `WritePhase` | Ogni strumento crea già una `WritePhase` e la passa a `session()` e `send_write()` |
| Elenco chiuso dei campi in `log_write()` | Passare un dizionario libero | Un campo con dati personali non entra per sbaglio |
| `require_budget()` all'inizio degli strumenti dei task | Solo il controllo dentro `send_write()` | Come gli altri gruppi: il rifiuto arriva prima di rileggere, anche in prova |
| Durata affidata a `client_registration_ttl_seconds` di fastmcp | Scadenza gestita da pynteracta | fastmcp la applica e la rinnova già a ogni scambio e rinnovo |
| Pulizia con `FileTreeStore.cull()` | Scansione propria dei file | È l'API pubblica dell'archivio e non cancella una voce riscritta nel frattempo |
| Ciclo orario dal `lifespan` di `FastMCP` | Pulizia alla richiesta, al più ogni ora; timer di systemd | La spec chiede la pulizia anche senza traffico, e senza dipendere dal servizio di sistema |
| Migrazione leggendo i file delle registrazioni e riscrivendole dall'archivio cifrato | Aggiungere `expires_at` nei file; dare la scadenza alla prima lettura | L'archivio non elenca le chiavi; scrivere nei file toccherebbe anche le voci non decifrabili; la prima lettura non raggiunge le registrazioni abbandonate |
| Tutti i commit di codice con tipo `fix:` | `feat:` per l'impostazione nuova | Il maintainer vuole il rilascio su 0.19.x, e semantic-release porta a 0.20.0 con un `feat:`; sono correzioni di sicurezza |

## Rischi

- **La migrazione dipende dal formato su disco di py-key-value** (file `-info.json` con
  `collection` e `directory`, voce con `value` ed `expires_at`, valore cifrato in
  `__encrypted_data__`) e dal nome della collezione di fastmcp → test di contratto in
  `test_mcp_fastmcp_contract.py` che falliscono a un cambio di formato; un file che la
  migrazione non capisce è lasciato com'è, con un avviso senza contenuti.
- **Il ponte potrebbe non riconoscere la registrazione scaduta**: oggi la dimentica solo su
  `ClientNotFoundError` al collegamento, mentre con token salvati il primo errore può
  arrivare dal rinnovo → il test di caratterizzazione e 18-C22 lo provano per primi; se
  falliscono, la correzione sta in `bridge_client.py` e resta dentro 18-C22.
- **Chi usa i soli task supera 20 scritture** e trova `write_limit_reached` dopo
  l'aggiornamento → la guida e le note di rilascio lo dicono, con `--max-writes`.
- **Orologio simulato**: py-key-value calcola le scadenze con un suo orologio → si sposta
  quello, come `_shift_cache_clock` fa per la cache di fastmcp; se non basta, durata di pochi
  secondi nei soli test.
- **`lifespan` di `FastMCP` sotto `http_app()`** → test di contratto che lo vede partire e
  fermarsi con l'app ASGI.
- **Snapshot dell'elenco degli strumenti** cambiano per le tre descrizioni → rigenerati nello
  stesso task, con il diff riletto.
- **Copertura**: due moduli nuovi → test diretti di `trace.py` e `state_cleanup.py`, sopra
  l'85 % per file.
