# 18 – Difese del server MCP: task nel tetto, traccia delle scritture, pulizia dello stato

Stato: approvata
Branch: `m42_mcp_difese`
Requisiti del PRD: RF-031, RF-031b, RF-027b, RF-027c, RF-028a, RF-028c, RF-029, RNF-001, RNF-009, RNF-013, RNF-014, RNF-014a, RNF-014b
Dipende da: 11, 14, 15; [ADR 0008](../adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md)

## Scopo

Chiude tre debolezze emerse dall'analisi di sicurezza del server MCP del 2026-12-07. Le
scritture dei task entrano nel tetto di scritture, come le altre. Ogni scrittura, inviata o
rifiutata, lascia una riga nei log, così dopo un incidente si ricostruisce chi ha scritto cosa
senza registrare contenuti. La cartella dello stato del server di rete smette di crescere
senza limite: le registrazioni dei client non usate scadono e le voci scadute spariscono dal
disco.

## Comportamento attuale

- **Tetto.** Il tetto (`--max-writes`, predefinito 20) conta le scritture partite dei gruppi
  `comments`, `posts` e `workflow`. `create_task`, `edit_task` e `delete_task` non contano e
  non sono mai bloccati: con i soli task accesi `--max-writes` non ha effetto e
  `get_current_identity` restituisce `writes_remaining: null`. Su stdio niente limita le
  scritture dei task; in rete solo il limite di frequenza (60 chiamate al minuto per persona).
- **Log.** Una scrittura non produce alcuna riga propria. In rete resta la riga di accesso
  (`POST /mcp`, stato, durata, identificativo opaco), uguale a quella di una lettura; su stdio
  niente. Nemmeno i rifiuti di allowlist e tetto sono registrati.
- **Stato del server di rete.** Le registrazioni dei client MCP non scadono mai: ogni
  registrazione, che non richiede autenticazione, resta nella cartella dello stato per
  sempre. Le altre voci (transazioni di login, codici, token) hanno una scadenza e dopo
  quella valgono come assenti, ma i loro file restano sul disco: nessuno li cancella.

## Comportamento

### Task nel tetto

Decisa da [ADR 0008](../adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md).

- Ogni richiesta di scrittura partita da `create_task`, `edit_task` e `delete_task` conta nel
  tetto, con lo stesso contatore di commenti, post e workflow: per processo su stdio, per
  persona in rete.
- Raggiunto il tetto, anche gli strumenti dei task rispondono `write_limit_reached` senza
  alcuna richiesta verso Interacta, con lo stesso messaggio e lo stesso suggerimento degli
  altri gruppi.
- Che cosa conta non cambia: le scritture partite, anche se finiscono in conflitto, in esito
  sconosciuto o in errore. Non contano i rifiuti prima dell'invio (argomenti, validazione,
  allowlist), le letture e la modalità di prova.
- Con i soli task accesi il tetto ha effetto: `get_current_identity` restituisce
  `writes_remaining` come numero.
- Le descrizioni di `create_task`, `edit_task` e `delete_task` nominano il limite, come quelle
  degli altri strumenti di scrittura.
- Resta uguale: l'allowlist (obbligatoria per `comments`, `posts` e `workflow`, facoltativa
  con i soli task, valida anche per i task se data), l'azzeramento del tetto in rete dopo
  `session_idle_timeout` senza chiamate, la modalità di prova, il predefinito di 20.

### Traccia delle scritture

Su stdio e in rete, il server scrive una riga di log per ogni scrittura degli strumenti MCP:

- **inviata**: una riga quando la richiesta di scrittura è partita verso Interacta, con
  l'esito: riuscita, conflitto, esito sconosciuto, errore;
- **rifiutata**: una riga quando la scrittura è rifiutata dall'allowlist
  (`write_not_allowed`) o dal tetto (`write_limit_reached`), con il motivo;
- **in prova**: una riga quando la modalità di prova restituisce la richiesta senza inviarla.

Ogni riga porta: il nome dello strumento, il gruppo, l'esito e gli id che il server conosce
in quel momento (community, post, task). In rete porta anche l'identificativo opaco della
persona, lo stesso della riga di accesso. Una creazione riuscita porta l'id di ciò che ha
creato.

La riga non porta mai: titoli, descrizioni, testi dei commenti, valori dei campi, nomi,
email, id di utenti o gruppi scritti nei campi, il `sub` di Google, token, il corpo della
richiesta o della risposta.

Non producono righe: le letture, gli errori sugli argomenti e i rifiuti della validazione dei
campi, che sono errori di chi chiama e non decisioni delle difese.

Le righe escono al livello `INFO`, nello stesso formato degli altri log del server: sullo
standard error su stdio, in JSON sotto systemd in rete. Non dipendono dall'audit log.

### Pulizia dello stato del server di rete

- **Scadenza delle registrazioni.** La registrazione di un client MCP vale 30 giorni
  dall'ultimo scambio o rinnovo di token riuscito di quel client: ogni scambio e ogni rinnovo
  rimandano la scadenza. Una registrazione che non ottiene token per 30 giorni non è più
  valida.
- **Impostazione.** La durata si cambia con `--client-registration-ttl`, con
  `PYNTERACTA_MCP_CLIENT_REGISTRATION_TTL` o con `client_registration_ttl` in `[mcp_server]`,
  in secondi, con la precedenza delle altre impostazioni (opzione > variabile > file >
  predefinito `2592000`).
- **Client con la registrazione scaduta.** Il client si registra di nuovo e la persona rifà
  il login nel browser, una volta. Il ponte lo fa da sé, senza un errore da interpretare.
- **Voci scadute.** All'avvio del server, e poi almeno una volta ogni ora finché gira, i file
  delle voci scadute sono cancellati dalla cartella dello stato. Una voce non scaduta non è
  mai toccata. La pulizia non ritarda le richieste e un suo errore non ferma il server.
- **Registrazioni già salvate.** Al primo avvio dopo l'aggiornamento, le registrazioni senza
  scadenza che il server riesce a leggere ricevono la scadenza della durata impostata. Chi le
  usa non nota nulla; quelle abbandonate spariscono alla scadenza.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 18-C01 | Con `--max-writes 2` e i soli task accesi, dopo due scritture partite tra `create_task`, `edit_task` e `delete_task` (una riuscita e una con `409`), la terza chiamata di uno dei tre risponde `write_limit_reached` e nessuna richiesta di scrittura parte verso Interacta. | RF-031b, RF-027c |
| 18-C02 | Con `--max-writes 2` e i gruppi `tasks` e `comments` accesi, dopo una scrittura partita di `create_task` e una di `add_comment`, una terza scrittura di qualunque gruppo risponde `write_limit_reached`. | RF-031b |
| 18-C03 | Con i soli task accesi `get_current_identity` restituisce `writes_remaining` uguale a `max_writes`, e a `max_writes - 1` dopo una scrittura partita di un task. | RF-027b, RF-031b |
| 18-C04 | Una chiamata di uno strumento dei task rifiutata prima dell'invio (argomenti non validi, post fuori allowlist) o fatta in modalità di prova lascia `writes_remaining` invariato. | RF-031b |
| 18-C05 | In rete, con `--max-writes 1`, la persona A che ha esaurito il tetto con un task riceve `write_limit_reached`, mentre la scrittura di un task della persona B parte. | RF-031b, RF-028d |
| 18-C06 | Le descrizioni di `create_task`, `edit_task` e `delete_task` contengono la stessa frase sul limite di scritture degli strumenti degli altri gruppi (snapshot dell'elenco degli strumenti). | RF-031, RF-027c |
| 18-C07 | Per ogni strumento di scrittura dei quattro gruppi, una scrittura riuscita produce una sola riga di log con nome dello strumento, gruppo, esito "riuscita" e gli id di community, post e task noti; per `create_post`, `create_task` e `add_comment` la riga porta l'id di ciò che è stato creato. | RNF-014 |
| 18-C08 | Una scrittura che finisce in `409`, in esito sconosciuto (timeout dopo l'invio) o in un altro errore di Interacta produce una sola riga con l'esito corrispondente: conflitto, esito sconosciuto, errore. | RNF-014, RNF-009 |
| 18-C09 | Una scrittura rifiutata dall'allowlist produce una riga con esito `write_not_allowed` e l'id della community rifiutata; una rifiutata dal tetto una riga con esito `write_limit_reached`. In nessuno dei due casi parte una richiesta di scrittura. | RNF-014, RF-031b |
| 18-C10 | In modalità di prova ogni strumento di scrittura produce una riga con l'esito "prova" e nessuna riga di scrittura inviata. | RNF-014, RF-031b |
| 18-C11 | Una lettura, una chiamata con argomenti non validi e una rifiutata dalla validazione dei campi non producono alcuna riga della traccia. | RNF-014 |
| 18-C12 | In rete la riga della traccia porta lo stesso identificativo opaco della riga di accesso della stessa richiesta; su stdio non porta alcun identificativo di persona. | RNF-014b |
| 18-C13 | Dopo una sequenza di scritture riuscite, fallite, rifiutate e in prova su tutti gli strumenti, con valori riconoscibili in titolo, descrizione, commento, campi custom, nome ed email, l'insieme dei log catturati non contiene nessuno di quei valori, né il `sub` di Google, né token. | RNF-014, RNF-001 |
| 18-C14 | Su stdio le righe della traccia escono sullo standard error e lo standard output contiene solo messaggi del protocollo MCP. | RNF-013 |
| 18-C15 | Una registrazione di un client che non ottiene token per più della durata impostata (orologio simulato) non è più valida: una richiesta di autorizzazione con il suo `client_id` è rifiutata come per un client sconosciuto. | RF-028c, RNF-014a |
| 18-C16 | Uno scambio di codice o un rinnovo di token riuscito al giorno 29 rimanda la scadenza: al giorno 40 la registrazione è ancora valida. | RF-028c |
| 18-C17 | La durata si imposta con `--client-registration-ttl`, `PYNTERACTA_MCP_CLIENT_REGISTRATION_TTL` e `client_registration_ttl` in `[mcp_server]`, con precedenza opzione > variabile > file > predefinito `2592000`; un valore non intero, zero o negativo fa uscire il comando con codice `2` e un messaggio che nomina l'impostazione. | RF-028a |
| 18-C18 | All'avvio del server i file delle voci scadute presenti nella cartella dello stato sono cancellati, e quelli delle voci non scadute restano. | RNF-014a |
| 18-C19 | Con il server in funzione, una voce scaduta da più di un'ora (orologio simulato) non ha più il suo file nella cartella dello stato, senza riavvio. | RNF-014a |
| 18-C20 | Un errore della pulizia (file non cancellabile) non ferma il server e non fa fallire la richiesta in corso; resta un avviso nel log con il solo tipo dell'errore. | RNF-014a |
| 18-C21 | Una registrazione senza scadenza presente nella cartella dello stato all'avvio ha, dopo l'avvio, la scadenza della durata impostata, e il client che la usa ottiene token senza registrarsi di nuovo. | RF-028c, RNF-014a |
| 18-C22 | Il ponte il cui client ha la registrazione scaduta si registra di nuovo e completa il login (browser simulato): la chiamata dello strumento riesce senza un errore mostrato al client MCP. | RF-029 |
| 18-C23 | `docs/guides/mcp-server.md`, `docs/guides/mcp-network-server.md`, `docs/cli.md` e `docs/logging.md` descrivono il tetto esteso ai task, la traccia delle scritture con i suoi campi e la scadenza delle registrazioni con la sua impostazione; `uv run mkdocs build --strict` passa. | RF-031, RF-028a |

## Casi limite

- Tetto raggiunto con scritture di gruppi diversi → ogni strumento di scrittura, task
  compresi, risponde `write_limit_reached` (18-C02).
- `delete_task` con il tetto esaurito → rifiutato senza rileggere né eliminare (18-C01).
- Soli task accesi e `--max-writes` non dato → vale il predefinito 20 (18-C03).
- Scrittura partita il cui esito non si legge → conta nel tetto, come oggi, e la traccia dice
  "esito sconosciuto" (18-C08).
- `create_post` rifiutato dall'allowlist → la riga porta la community, non un post (18-C09).
- Su stdio con un service account → la riga non porta alcun identificativo di persona
  (18-C12).
- Livello dei log sopra `INFO` → la traccia non esce: è una scelta di chi avvia il server, e
  la guida lo dice (18-C23).
- Registrazione scaduta con token del client non ancora scaduti → il client è trattato come
  sconosciuto, si registra di nuovo e la persona rifà il login (18-C15, 18-C22).
- Voce dello stato scritta con un'altra chiave del server e ancora senza scadenza → resta
  com'è: il server non la legge e non la cancella, così tornando alla chiave giusta lo stato
  è ancora valido (18-C21 vale per le sole voci leggibili).
- Pulizia in corso mentre arriva una richiesta → la richiesta non aspetta (18-C20).
- Due server sulla stessa cartella dello stato → non previsto, come oggi (spec 14).

## Dati personali e segreti

- La traccia registra id tecnici di Interacta (community, post, task), nomi degli strumenti,
  gruppi ed esiti: nessun contenuto e nessun dato che identifichi una persona. In rete la
  persona è l'identificativo opaco di RNF-014b, mai il `sub`, il nome o l'email.
- Non entrano nella traccia gli id di utenti e gruppi passati agli strumenti (assegnatari,
  osservatori, campi persona): dicono chi è coinvolto in una scrittura.
- La conservazione della traccia è quella dei log del servizio (journald o il file scelto da
  chi gestisce il server): il server non la archivia e non la ruota.
- La pulizia cancella solo file dello stato già scaduti; non legge né registra il loro
  contenuto. Nel log va al più il numero delle voci tolte e il tipo di un errore.
- Nessun segreto nuovo. La nuova impostazione è una durata, non un segreto.

## Requisiti nuovi

- **RNF-014c** (provvisorio). Traccia delle scritture del server MCP: una riga di log per
  ogni scrittura inviata, rifiutata da allowlist o tetto, o fatta in prova, con strumento,
  gruppo, esito, id di community, post e task e, in rete, identificativo opaco; mai contenuti,
  dati personali o segreti. Vale su stdio e in rete.
- **RNF-014d** (provvisorio). Stato del server di rete limitato nel tempo: le registrazioni
  dei client scadono dopo `client_registration_ttl` (predefinito 30 giorni) senza scambio o
  rinnovo di token; le voci scadute sono cancellate dal disco all'avvio e almeno ogni ora.
- RF-028a: nuova impostazione `client_registration_ttl`.
- RF-031b è già precisato da ADR 0008; il task di chiusura toglie "da realizzare".

## Fuori ambito

- Limite di frequenza sugli endpoint OAuth non autenticati (registrazione, autorizzazione,
  token): spec successiva.
- Rifiuto dell'HTTP in chiaro fuori da loopback, sul server e sul ponte: spec successiva.
- Revoca di una singola persona, interruttore per i campi che notificano, rotazione della
  chiave del server: spec successive.
- Allowlist obbligatoria con i soli task: scartata da ADR 0008.
- Un archivio o un'esportazione della traccia, e la sua rotazione: restano al sistema di log.
- Un tetto alle registrazioni contemporanee: la scadenza e la pulizia bastano per l'uso
  normale; il resto va con il limite di frequenza.
- Il playbook Ansible in `deploy/ansible/`: il predefinito vale senza modifiche.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Task nel tetto, contatore unico | Solo `delete_task`; tetto separato; lasciare fuori | ADR 0008 |
| Allowlist facoltativa con i soli task | Obbligatoria ovunque; obbligatoria solo in rete | Chi usa i soli task su stdio non cambia configurazione; il tetto limita già il danno (maintainer, 2026-12-07) |
| Traccia di scritture inviate e rifiutate, su stdio e in rete | Solo le inviate; solo in rete | I rifiuti sono il segnale di un agente fuori controllo; su stdio la traccia serve a chi avvia il server (maintainer, 2026-12-07) |
| La modalità di prova lascia una riga | Nessuna riga in prova | Chi prova una configurazione vede che cosa sarebbe partito, senza i corpi |
| Nessuna riga per argomenti non validi e validazione dei campi | Tracciare ogni rifiuto | Sono errori di chi chiama, frequenti e senza valore per ricostruire un incidente |
| Gli id di utenti e gruppi non entrano nella traccia | Registrarli per ricostruire le notifiche | Dicono chi è coinvolto: dato personale indiretto, fuori dai log applicativi |
| Scadenza delle registrazioni di 30 giorni, configurabile | 90 giorni; 30 giorni fissi | Compromesso tra comodità e stato che non si accumula; chi gestisce il server può cambiarla (maintainer, 2026-12-07) |
| Durata in secondi | In giorni | Come `session_idle_timeout`, l'altra durata del server |
| Le registrazioni già salvate ricevono la scadenza all'avvio | Lasciarle e pulire a mano; cancellarle tutte | Nessun login da rifare per chi usa il server, e le abbandonate spariscono da sole (maintainer, 2026-12-07) |
| Le voci illeggibili senza scadenza restano | Cancellarle all'avvio | Un avvio con la chiave sbagliata non deve distruggere lo stato |
| Pulizia all'avvio e almeno ogni ora | Solo all'avvio; a ogni richiesta | Il server gira per settimane; una pulizia per richiesta costerebbe a chi usa il server |

## Verifica manuale

Nessuna.

## Domande aperte

Nessuna.
