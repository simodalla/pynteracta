# Prompt per le spec dell'ADR 0003 – server MCP di rete e ampliamento degli strumenti

Tre blocchi, nell'ordine. Ogni blocco è autonomo: non presuppone la conversazione di
brainstorming del 2026-11-29 e si incolla così com'è. I nomi di comandi, flag, extra e
strumenti sono proposte; la spec li può cambiare.

Stato al 2026-12-01: la spec 14 è chiusa (M38, `specs/14-mcp-rete/`), il suo blocco resta qui
come storia. Il blocco della ricerca di utenti e gruppi è stato riletto sul codice della 14
lo stesso giorno, ma la spec non è stata scritta: le prove sul campo hanno portato ad
[ADR 0005](../adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md), che ritira RF-030, e
il blocco resta qui come storia. Il blocco delle scritture a gruppi è stato riletto sul
codice il 2026-12-01, dopo l'ADR 0005, ed è pronto da usare.

Numerazione: ADR `0003` (accettato il 2026-11-29); l'ultima spec è la 14 e l'ultimo milestone
in `PROGRESS.md` è M38. Con la ricerca ritirata (ADR 0005) il numero 15 non è stato usato: le
scritture a gruppi diventano la spec `15` su `m39_mcp_scritture`. L'ADR ha già assegnato i
requisiti ombrello RF-028 (server di rete), RF-029 (ponte), RF-030 (ricerca di utenti e
gruppi, ritirato da ADR 0005), RF-031 (scritture a gruppi), RNF-013b (browser e canale stdio)
e RNF-014 (segreti e log del server di rete): ogni spec li precisa con i sottorequisiti
(`RF-028a`…), senza aprire numeri nuovi per le stesse funzioni.

L'ordine conta. La 14 ha cambiato il contesto su cui gli strumenti si appoggiano
(`ServerContext`, con la sorgente del client in `sources.py`): la spec delle scritture scrive
gli strumenti nuovi sul contesto già diviso tra stdio e rete.

---

## 1. Spec 14 – Server MCP di rete in sola lettura, con il ponte

```
/sddpa:specifica Server MCP di rete (HTTP) con identità Google per persona, in sola lettura, e ponte locale per Claude Desktop (ADR 0003, decisioni 1-5; RF-028, RF-029, RNF-013b, RNF-014)

Scopo. I colleghi dell'ente usano Interacta da Claude con i propri permessi senza installare
e configurare pynteracta né ricevere il client secret OAuth: un server MCP gira nella rete
interna, ognuno fa il login con il proprio account Google e il server agisce con l'identità
di quella persona. Chi usa Claude Code si collega direttamente; chi usa Claude Desktop passa
da un ponte locale. Il server stdio di oggi resta com'è.

Dipende da. Le spec 10 (login Google) e 11 (server MCP su stdio), chiuse, e l'ADR 0003.
Lasciano pronto:
- `mcp_server/`: 12 strumenti di lettura, riduzione dei risultati (`results.py`), traduzione
  degli errori (`errors.py`), controlli sugli input (`inputs.py`). Non devono cambiare
  comportamento su stdio.
- `InteractaClient(base_url, google_token_provider=...)` senza profilo: scambia il token
  Google con Interacta e usa una `MemoryTokenCache` propria.
- `keychain.py`: portachiavi di sistema con allowlist dei backend, per il ponte.

Verifiche già fatte (prototipo del 2026-11-29, `specs/bozze/prototipo-mcp-http/`).
- Il tenant accetta token Google emessi da un client OAuth "Web", diverso dal "Desktop".
- `GoogleProvider` di FastMCP 4.2.4 fa da proxy OAuth verso Google e consegna allo strumento
  il token Google della persona (`get_access_token()`), con gli scope `openid` ed `email`.
- Claude Code aggiunge il server HTTP, fa il login nel browser e chiama gli strumenti.
- Claude Desktop rifiuta i connettori `http` ("L'URL deve iniziare con https://"); con un
  ponte stdio costruito su `create_proxy` e sul client OAuth di FastMCP funziona.
- Il log di accesso di uvicorn registra la query di `/auth/callback`, con l'authorization
  code.
- Con l'archivio del proxy in memoria ogni riavvio del server obbliga tutti a rifare il
  login (`invalid_grant` al primo refresh).
- Claude Desktop avvia il ponte due volte: con i token del ponte in memoria i login nel
  browser sono due.
- Il ponte si registra con la registrazione dinamica; Claude Code con un documento di
  metadati (`client_id` = `https://claude.ai/oauth/claude-code-client-metadata`).

Comportamento voluto: server di rete.
- Un comando avvia lo stesso server su HTTP (per esempio `pynteracta mcp serve --transport
  http`, con indirizzo, porta e URL pubblico), accanto a stdio, che resta il predefinito. Il
  trasporto di rete è un extra opzionale distinto: senza, il comando esce con codice 2 e
  nomina l'extra.
- L'identità arriva dalla richiesta: il server inoltra il login a Google con il client "Web"
  dell'ente, riceve il token Google della persona, lo scambia con Interacta e agisce con i
  suoi permessi. Un client Interacta e una cache del token per persona, in memoria; il token
  di una persona non serve mai la richiesta di un'altra. Serve un test con due persone.
- Un profilo con service account è rifiutato all'avvio, con un messaggio che lo spiega. Dal
  profilo il server di rete prende solo indirizzo, percorso e versione dell'API del tenant.
- Gli stessi 12 strumenti di lettura, con gli stessi risultati. Nessuna scrittura: in rete
  `--enable-task-writes` è rifiutato all'avvio (le scritture in rete arrivano con la spec 16).
- Lo strumento dell'identità corrente dice che l'identità è personale e arriva dal login sul
  server; non espone il nome di un profilo locale.
- Token Google scaduto o revocato, rinnovo fallito, scambio rifiutato dal tenant: errori
  leggibili che dicono di rifare il login dal client. Il server non apre mai il browser.
- Il server resta sincrono verso Interacta (RNF-004): le chiamate girano fuori dal ciclo
  degli eventi, una alla volta per persona.

Comportamento voluto: segreti e log (RNF-014).
- Refresh token Google delle persone e client secret del client "Web": mai in chiaro su
  disco, mai nel repository né in `config.toml`, mai in un argomento di riga di comando, mai
  nei log.
- Il log di accesso non registra la query delle richieste. I bearer token MCP sono redatti.
  `audit_log_bodies` in rete è rifiutato all'avvio. Le persone compaiono nei log con un
  identificativo opaco, mai con nome o email. Servono test che lo dimostrino, compreso uno
  sul percorso di callback.
- L'avvio non fa richieste di rete oltre a quelle che il provider OAuth richiede; banner,
  telemetria e controllo degli aggiornamenti di FastMCP restano spenti.

Comportamento voluto: ponte (RF-029).
- `pynteracta mcp bridge --url URL` è un processo stdio che inoltra al server di rete. Al
  primo collegamento apre il browser per il login; conserva i propri token nel portachiavi
  della postazione, così i riavvii del client non chiedono un nuovo login.
- Lo standard output porta solo messaggi del protocollo; log sullo standard error.
- Portachiavi non disponibile: errore chiaro, nessun ripiego su file.
- Server irraggiungibile, login annullato o scaduto: errori leggibili dal client.
- Due ponti avviati insieme dalla stessa persona non devono chiedere due login.

Stato del codice da cui partire (verificato il 2026-11-29).
- `serve()` in `mcp_server/__init__.py` termina con `server.run(transport="stdio")`.
- `ServerContext` (`mcp_server/server.py`) ha un profilo, un client costruito alla prima
  chiamata e un lock; gli strumenti usano `ctx.session()`, che restituisce sempre quel
  client. `get_current_identity` legge dal contesto profilo, tenant e avvisi.
- Senza profilo `InteractaClient` usa la chiave di cache `default`: innocua con una cache in
  memoria per client, da non condividere tra persone.
- `_fastmcp_env.py` forza `FASTMCP_LOG_ENABLED=false`: in rete va deciso che cosa si registra
  degli errori del proxy OAuth.
- Il provider Google di FastMCP, senza `client_storage`, crea un archivio cifrato su file
  nella cartella dati, con la chiave derivata dal client secret; accetta
  `allowed_client_redirect_uris`, `require_authorization_consent`, `jwt_signing_key`.
- L'extra `mcp` porta `fastmcp>=4.2.4,<4.3` e `keyring`.

Vincoli.
- Le regole non negoziabili del `CLAUDE.md`, comprese le due dell'ADR 0003 (segreti e log
  del server di rete; scritture a gruppi) e la regola del canale stdio estesa al ponte.
- Il server di rete non è pensato per internet: la guida lo dice e spiega TLS, nome host e
  reverse proxy.
- Test senza rete: server HTTP esercitato in memoria, Google e Interacta simulati; l'elenco
  degli strumenti in rete è coperto da snapshot e coincide con quello di stdio senza flag.
- Ogni strumento esistente va provato nei due modi.

Fuori da questa spec. Scritture in rete (spec 16); ricerca di utenti e gruppi (spec 15);
server raggiungibile da internet; estensione Desktop che impacchetta il ponte; risorse e
prompt MCP.

Da decidere nella spec.
- Archivio dei segreti del server: archivio cifrato o sola memoria (ADR 0003, decisione 3);
  da dove arrivano il client secret e l'eventuale chiave di cifratura (credenziali del
  gestore del servizio, file riservato all'utente del servizio), e che la chiave non sia
  derivata dal client secret.
- Come gli strumenti ricevono il client: una sorgente intercambiabile dietro `ctx.session()`
  (profilo locale su stdio, persona della richiesta in rete), senza toccare `tools_read.py`.
- Vita delle sessioni per persona in memoria: scadenza, tetto, chiusura dei client.
- Quali client MCP si possono registrare (`allowed_client_redirect_uris`, documento di
  metadati di Claude Code) e se tenere la pagina di consenso di FastMCP.
- Forma e nome del comando, dell'extra e delle opzioni; se le impostazioni del server di
  rete stanno in `config.toml`, in variabili d'ambiente o in entrambi.
- Limiti di frequenza per persona verso Interacta.
- Log di accesso: spento, o sostituito con uno senza query.
- Se serve un endpoint di stato per chi gestisce il servizio, e che cosa può dire.
- Chi può entrare oltre al vincolo dell'app "Internal": lista di email o gruppo, o nulla.

Da verificare sul campo, con esiti in `specs/bozze/`.
- Rinnovo dopo la scadenza dell'ora: token Google rinnovato dal proxy e nuovo scambio con
  Interacta, senza login.
- Due persone collegate insieme, una delle quali utente ordinario.
- Login con nome DNS interno e certificato: Google accetta il redirect solo su `https` e su
  un nome con dominio pubblico.
- Connettore `https` diretto di Claude Desktop verso il nome interno: dice se il ponte è
  necessario o solo comodo.

PRD toccato. L'ADR 0003 ha già aggiornato il PRD: la spec realizza e precisa RF-028, RF-029,
RNF-013b e RNF-014 con i sottorequisiti; tocca RF-027 (il server ha due trasporti), RNF-001
(redazione estesa), RNF-012 (portachiavi per il ponte), RF-026g o un requisito nuovo per
l'extra. Chiede la riconferma di §1, §2 (attori "Client MCP" e "Gestore del server MCP di
rete"), §5 (righe "Client MCP" e "Google OAuth2, client Web"), §6 e §7, già allineati.
`CLAUDE.md`: le regole ci sono già; la spec aggiorna la mappa dei moduli, lo "Stack" e, a
server realizzato, l'introduzione.

Documentazione. La guida al server MCP si divide in tre: uso locale (esistente), server di
rete per chi lo gestisce (client OAuth "Web", nome host, TLS, segreti, log, riavvii), ponte
per i colleghi (Claude Desktop e Claude Code). `docs/cli.md` per i comandi nuovi,
`docs/authentication.md` per il login tramite il server, `docs/index.md` e `README.md` perché
cambia lo scope, senza numeri di versione. Avvertenze su dati personali: abilitare il server
è una scelta dell'ente. Riga ⏳ in `ROADMAP.md` (M38).
```

---

## 2. Spec 15 – Ricerca di utenti e gruppi via MCP (ritirata)

Ritirata il 2026-12-01 da [ADR 0005](../adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md):
per un utente ordinario `admin/data/users` e `admin/data/groups` rispondono senza elementi
(`../bozze/verifiche-adr-0005.md`). Il blocco resta come storia; non va usato.

```
/sddpa:specifica Ricerca di utenti e gruppi negli strumenti del server MCP (ADR 0003, decisione 6; RF-030)

Scopo. Il modello risolve una persona o un gruppo per nome: "assegna il task a Mario Rossi",
"chi fa parte del gruppo Ragioneria". Oggi `create_task` ed `edit_task` vogliono l'id
dell'assegnatario e il server non offre alcun modo di trovarlo. Caso d'uso guida: "crea un
task su questo post e assegnalo a Mario Rossi". Il caso si chiude solo su stdio con
`--enable-task-writes`: in rete le scritture dei task non ci sono fino alla spec 16, e lì la
ricerca serve intanto alle sole letture ("chi è Mario Rossi", "chi fa parte di Ragioneria").

Dipende da. La spec 11 (server MCP su stdio) e la spec 14 (server di rete), chiuse, con gli
ADR 0003 e 0004 (trasporto di rete nell'extra `mcp`): gli strumenti si registrano sul contesto
comune ai due trasporti e vanno provati in entrambi.

Comportamento voluto.
- `search_users`: ricerca per testo libero su nome ed email. La query è obbligatoria e ha una
  lunghezza minima; senza query, o con una query troppo corta, lo strumento rifiuta prima di
  chiamare Interacta. Pagina piccola, cursore per la pagina successiva, nessuna iterazione
  automatica.
- Ogni persona è ridotta a id, nome ed email, con il link web (`WebUrls.user`) e lo stato se
  serve a distinguere un utente disattivato.
- `search_groups`: stessa forma, per nome; ogni gruppo con id, nome e link web
  (`WebUrls.group`).
- `list_group_members`: i membri di un gruppo indicato per id, paginati, con gli stessi campi
  delle persone.
- Gli strumenti sono di sola lettura e sempre attivi, su stdio e in rete, con l'identità di
  chi chiama: ognuno vede ciò che Interacta gli lascia vedere.
- Le descrizioni dicono al modello di cercare la persona per nome e di chiedere conferma
  quando i risultati sono più di uno, prima di usarne l'id in una scrittura.
- Le descrizioni di `create_task` ed `edit_task` rimandano a `search_users` per
  l'assegnatario. Quegli strumenti sono registrati solo su stdio con `--enable-task-writes`:
  il rimando non compare in rete, e l'elenco in rete non cambia per questo.
- Errori: `403` per chi non ha il permesso resta un errore leggibile nei due trasporti. Oggi
  esce come `permission_denied` ("The current identity lacks the permission: do not retry").
- In rete i nuovi strumenti passano dal limite di frequenza e dalla coda per persona, come gli
  altri (RF-028e).

Stato del codice da cui partire (verificato il 2026-12-01, dopo la spec 14).
- Gli strumenti ricevono il client da `ctx.session()`, dietro cui sta `sources.py`
  (`ProfileSource` su stdio, `PersonSessions` in rete): gli strumenti nuovi non devono
  distinguere il trasporto.
- `errors.py` traduce già il `403` in `permission_denied`; in rete diventa `authentication`
  solo il rifiuto dello scambio del token Google, non un `403` su `admin/data/*`.
- Le scritture dei task in rete sono rifiutate all'avvio (`mcp_server/__init__.py`).
- `rate_limit.py`: 60 chiamate al minuto per persona, una alla volta (RF-028e).
- `WebUrls.user` dà `/admin/user/{id}/` e `WebUrls.group` dà `/admin/group/{id}`: pagine
  dell'area admin.
- Test dei due trasporti: `tests/unit/test_mcp_http_tools.py` confronta elenco, risultati ed
  errori tra rete e stdio (criteri 14-C02 e 14-C24), con lo snapshot
  `test_mcp_http_tools.ambr`; l'elenco su stdio sta in `test_mcp_server_startup.ambr`.
- `users.list` (`POST admin/data/users`) accetta `full_text_filter`, `status_filter`,
  `page_size`, `page_token`; `groups.list_groups` (`POST admin/data/groups`) accetta
  `full_text_filter`; `groups.list_members` (`POST admin/data/groups/{id}/members`).
- Gli endpoint stanno sotto `admin/data/`. Prova del 2026-11-21
  (`specs/bozze/verifiche-adr-0002.md`): `admin/data/users` risponde `200` anche a un account
  ordinario. Per i gruppi e i loro membri la prova manca.
- `results.person()` riduce già una persona a id, nome ed email.
- `inputs.py` ha i controlli di pagina (predefinita 20, massima 50).

Vincoli.
- Mai elenchi completi: nessuno strumento restituisce utenti o gruppi senza una query, e
  nessuno itera su tutte le pagine. Serve un test che lo dimostri.
- Nessun altro endpoint `admin/*`; nessuna scrittura di utenti o gruppi.
- Nomi ed email non entrano nei log applicativi, e la query di ricerca nemmeno (è un nome).
- Test senza rete, nei due trasporti; snapshot dell'elenco degli strumenti aggiornati, e
  l'elenco in rete continua a coincidere con quello di stdio senza flag (14-C02).

Fuori da questa spec. Elenchi completi e filtri per stato, ruolo o community; dettaglio di
un utente oltre i campi ridotti; creazione e modifica di utenti e gruppi; menzioni nei post.

Da decidere nella spec.
- Gruppi: entrano solo se la prova sul tenant con un utente ordinario dà esito positivo. Se
  risponde `403`, la spec toglie `search_groups` e `list_group_members` e precisa RF-030.
- Lunghezza minima della query e dimensione massima di pagina (più piccola di quella dei
  post?).
- Se escludere per default gli utenti disattivati.
- Se l'email va sempre restituita o solo quando serve a distinguere omonimi.
- Nomi definitivi degli strumenti.
- Link web di persone e gruppi: puntano all'area admin, che un utente ordinario con ogni
  probabilità non apre. Restituirli sempre, solo se la prova sul campo dice che si aprono, o
  mai.
- Se il messaggio di `permission_denied` basta o se la ricerca ne vuole uno proprio ("ricerca
  non disponibile per questa identità").
- Se in rete la ricerca di persone vuole un limite di frequenza più stretto di quello comune.

Da verificare sul campo, con esiti in `specs/bozze/`.
- `admin/data/groups` e `admin/data/groups/{id}/members` con un utente ordinario.
- Se un utente ordinario apre i link `/admin/user/{id}/` e `/admin/group/{id}`.
- Che cosa cerca davvero `fullTextFilter` sugli utenti: nome, cognome, email, prefisso o
  sottostringa.

PRD toccato. La spec realizza e precisa RF-030; tocca RF-005 e RF-011 (letture esistenti di
utenti e gruppi, senza cambiarle), RF-027b e RF-028f (elenco degli strumenti: entrambi dicono
"12"), RF-028e (limite di frequenza, se la spec lo stringe) e §6 (nomi ed email delle persone
cercate passano al fornitore del modello). Chiede la riconferma di §6 e §7.
`CLAUDE.md`: la regola sulle scritture a gruppi vieta già gli elenchi completi; la spec
aggiorna il conteggio degli strumenti di lettura nell'introduzione e la mappa dei moduli se
nasce un modulo nuovo.

Documentazione. Le guide al server locale e al server di rete (`mcp-network-server.md`)
elencano i nuovi strumenti e dicono che cosa arriva al fornitore del modello; la guida al
ponte solo se cita l'elenco. `docs/index.md` e `README.md` se cambia lo scope, senza numeri
di versione. Riga ⏳ in `ROADMAP.md` (M39).
```

---

## 3. Spec 15 – Scritture via MCP a gruppi

```
/sddpa:specifica Scritture del server MCP accese a gruppi: commenti, post custom e workflow, con difese sul server (ADR 0003, decisioni 7 e 8; RF-031)

Scopo. Oltre ai task, il modello può commentare un post, creare e modificare un post custom
ed eseguire una transizione di workflow, ma solo dove chi avvia o gestisce il server lo ha
deciso. Casi d'uso guida: "rispondi a questo post riassumendo i tre commenti", "apri una
segnalazione nella community X con questi dati", "porta questa pratica allo stato
successivo".

Dipende da. Le spec 03 (scrittura dei post), 11 (server MCP su stdio) e 14 (server di rete),
chiuse; ADR 0005 (ricerca di utenti e gruppi ritirata: nessuno strumento cerca persone).
Lasciano pronto:
- `posts.add_comment`, `posts.create`, `posts.edit`, `posts.edit_custom_data`,
  `posts.get_for_create`, `posts.get_for_edit`, `posts.capabilities`,
  `posts.get_workflow_screen`, `posts.execute_workflow_operation`,
  `posts.edit_workflow_screen` (dati di screen dello stato corrente), `posts.get_by_client_uid`.
- `add_comment` accetta `comment_format` (`2` testo semplice), `parent_comment_id` e
  `client_uid`; `create` accetta `description_format` (`2` testo semplice), `draft`,
  `visibility`, `announcement`, `workflow_init_state_id` e `client_uid`.
- `PostCapabilities.workflow_permitted_operations` dà le transizioni permesse (RF-006a);
  `get_post_definition` dà già al modello i campi custom con tipo, obbligatorietà e catalogo.
- La semantica verificata sul tenant (RF-021b, RF-021d): `edit-post` sostituisce il post e
  la descrizione omessa conta come vuota; in scrittura i riferimenti a voci di catalogo,
  utenti e gruppi nei campi custom sono id, anche se le letture li danno come oggetti.
- Nel server: `WritePhase` e l'esito sconosciuto in `errors.py`; `_task_patch.py` come
  modello di patch con rilettura; le annotazioni `WRITE` e `DESTRUCTIVE`.

Comportamento voluto: gruppi di scrittura.
- Quattro gruppi: `tasks` (esistente), `comments`, `posts`, `workflow`. Ogni gruppo è
  registrato solo se acceso in modo esplicito all'avvio; senza, il client non elenca quegli
  strumenti e una chiamata diretta risponde che lo strumento non esiste.
- Su stdio li accende chi avvia il server, da riga di comando. `--enable-task-writes` resta
  valido ed equivale al gruppo `tasks`.
- In rete li accende chi gestisce il server. Fino a questa spec il server di rete è di sola
  lettura.
- Lo strumento dell'identità corrente dice quali gruppi sono accesi e su quali community.

Comportamento voluto: strumenti.
- `add_comment`: commento a un post, anche in risposta a un altro commento. Testo semplice;
  niente allegati.
- `create_post`: post custom in una community, con titolo, descrizione e campi custom. Può
  nascere come bozza.
- `edit_post`: patch. Cambia solo i campi indicati: rilegge il post, rimanda gli altri e usa
  il token di concorrenza indicato dal modello, letto dal dettaglio. Il modello non deve
  poter azzerare la descrizione per omissione.
- `execute_workflow_operation`: esegue una transizione tra quelle che `capabilities`
  dichiara permesse, con i dati dello screen se la transizione li chiede.
- Letture di supporto, sempre attive: `get_post_capabilities` (che cosa la persona può fare
  sul post, comprese le transizioni permesse) e, se serve, il form di creazione di una
  community.
- I campi custom sono validati contro la definizione dei post della community prima
  dell'invio: campo sconosciuto, tipo sbagliato, voce di catalogo inesistente, obbligatorio
  mancante tornano come errori leggibili dal modello, senza chiamata di scrittura.
- `409` → conflitto senza rilettura; timeout, rete o `5xx` sulla richiesta di scrittura →
  "esito sconosciuto, non ripetere", con l'indicazione di che cosa controllare (RNF-009).

Comportamento voluto: difese sul server, indipendenti dal client.
- Allowlist di community: le scritture dei gruppi `comments`, `posts` e `workflow` sono
  permesse solo sulle community indicate all'avvio. Senza allowlist quei gruppi non si
  accendono. Una scrittura fuori allowlist è rifiutata prima di chiamare Interacta.
- Tetto di scritture per sessione: superato, gli strumenti rispondono con un errore che lo
  dice, fino a una nuova sessione.
- Modalità di prova: accesa all'avvio, ogni strumento di scrittura restituisce la richiesta
  che invierebbe (con i campi validati) senza inviarla.
- Gli id di persone e gruppi (assegnatari dei task, campi custom di tipo utente o gruppo)
  si prendono da ciò che il modello ha letto, altrimenti si chiedono a chi lo usa (ADR 0005,
  decisione 2). Le descrizioni di `create_task` ed `edit_task` lo dicono già (`_PEOPLE` in
  `tools_write.py`: autore del post, commenti, storia, identità corrente); vanno allineate
  all'ADR aggiungendo assegnatari e osservatori dei task letti con `get_task`, e la stessa
  indicazione va negli strumenti nuovi che accettano id di persone. Nessuno strumento di
  ricerca di persone.
- Le descrizioni degli strumenti dicono di chiedere conferma alla persona prima di scrivere,
  ma nessuna difesa dipende da questo: la conferma del client è un di più (ADR 0003,
  decisione 8; il maintainer ha scartato il 2026-11-29 la conferma imposta dal server con
  `requiresUserInteraction`).
- Le scritture accese passano dall'audit log della libreria, quando è attivo, come ogni
  richiesta: in rete senza body (rifiutati all'avvio, RF-028a); su stdio con i body solo se
  chi avvia il server ha acceso `audit_log_bodies` (eccezione documentata).

Stato del codice da cui partire (verificato il 2026-12-01, dopo la spec 14 e l'ADR 0005).
- `tools_write.py` registra i tre strumenti dei task solo con `enable_task_writes`
  (`server.py`, `_register`); RF-027c vieta di accenderli da variabile d'ambiente o profilo.
  Le annotazioni sono `WRITE` e `DESTRUCTIVE`; ogni scrittura passa da `WritePhase` e
  `ctx.session(write)`, che in `errors.py` danno `conflict` sul `409` e `unknown_outcome` su
  timeout, rete, `5xx` o risposta `2xx` illeggibile (RF-027c).
- La patch dei post esiste solo nella CLI (`cli/posts_write.py`, RF-021b, RF-021d):
  `edit_base` rimanda titolo, descrizione (il delta letto, formato `1`), campi custom e
  visibilità; `to_write_values` traduce in id i riferimenti letti; `screen_base` fa lo stesso
  per i dati di screen. Va portata in un modulo interno condiviso, come `_task_patch.py` per i
  task. Una descrizione nuova in testo semplice (formato `2`) sostituisce tutta la
  formattazione della vecchia.
- Nessuna validazione dei campi custom in scrittura: `posts.create` li invia così come sono e
  decide il server (`400` → `ValidationError`). La libreria valida contro la definizione solo
  i filtri di ricerca (`validate_field_filters`): la validazione delle scritture è codice
  nuovo.
- `posts.create` accetta anche `attachments`, `watcher_user_ids`, `scheduled_publication`,
  `visibility`, `announcement`: non tutti vanno esposti. La libreria ha anche `delete` e
  `mark_as_erasable`, che non vanno mai esposti.
- Il server di rete rifiuta all'avvio `--enable-task-writes` (`mcp_server/__init__.py`) e si
  costruisce con `enable_task_writes=False` (`http_server.py`); le impostazioni di rete
  seguono la precedenza opzione > `PYNTERACTA_MCP_*` > `[mcp_server]` e rifiutano le chiavi
  sconosciute (`http_settings.py`). Questa spec toglie il rifiuto per i gruppi accesi.
- Lo strumento dell'identità restituisce `task_writes_enabled` (`sources.py`, `False` in
  rete): diventa l'elenco dei gruppi accesi e delle community dell'allowlist.
- Le istruzioni del server parlano solo dei task (`INSTRUCTIONS` in `server.py`) o di nessuna
  scrittura (`INSTRUCTIONS_HTTP` in `http_server.py`): vanno aggiornate secondo i gruppi
  accesi.
- In rete ogni persona ha la sua sessione Interacta (`PersonSessions`, chiusa dopo 1 h di
  inattività o oltre il tetto di 200) e il limite di 60 chiamate al minuto (RF-028e), che
  vale anche per le scritture.
- Test: `test_mcp_server_write.py` (scritture dei task), `test_mcp_http_tools.py` (rete
  contro stdio, criteri 14-C02 e 14-C24), snapshot `test_mcp_server_startup.ambr` e
  `test_mcp_http_tools.ambr`. Oggi 14-C02 vuole l'elenco di rete uguale a quello di stdio
  senza flag: con i gruppi accesi in rete il confronto va rifatto per combinazione.

Vincoli.
- Mai via MCP senza un nuovo ADR: eliminazione dei post, marcatura per cancellazione,
  scritture dell'area admin. Serve un test che controlli che quegli strumenti non esistono
  con nessuna combinazione di gruppi.
- Nessun retry, nessuna risoluzione automatica dei conflitti.
- Il testo di post e commenti letto dal modello è contenuto di terzi: con le scritture
  accese il rischio di istruzioni malevole cresce, e la guida lo dice.
- Contenuti dei post e dei commenti scritti non entrano nei log applicativi.
- Test senza rete, nei due trasporti; snapshot dell'elenco degli strumenti per ogni
  combinazione significativa di gruppi.

Fuori da questa spec. Post evento e partecipazione; osservatori; copia; upload e modifica
degli allegati; pubblicazione programmata; menzioni; eliminazioni. Richiedono una spec che
citi l'ADR 0003, o un nuovo ADR per le eliminazioni.

Da decidere nella spec.
- Forma dell'accensione: un'opzione con l'elenco dei gruppi (`--enable-writes
  comments,posts`) o un flag per gruppo; se in rete sta nella configurazione del servizio.
  RF-027c vieta oggi di accendere le scritture da variabile d'ambiente o profilo, mentre le
  impostazioni di rete accettano `PYNTERACTA_MCP_*` e `[mcp_server]`: la spec dice se in rete
  l'accensione ammette quelle fonti o solo l'opzione di avvio.
- Se l'allowlist vale anche per il gruppo `tasks` (oggi senza allowlist) senza rompere
  `--enable-task-writes`.
- Valore predefinito del tetto per sessione e che cosa conta come sessione nei due
  trasporti: su stdio il processo; in rete la sessione Interacta della persona (che si chiude
  per inattività), la sessione MCP del client o un intervallo di tempo.
- Formato del testo: solo testo semplice o anche il formato ricco dei post (delta), e come
  evitare di perdere la formattazione esistente in una modifica.
- Quali campi di `create_post` esporre: bozza sì o no, visibilità, annuncio.
- Se `create_post` e `add_comment` devono usare un `client_uid` per rendere riconoscibile
  una creazione dopo un esito sconosciuto (per i post c'è `get_by_client_uid`, per i commenti
  nessuna lettura per `client_uid`).
- Se esporre anche la modifica dei dati di screen dello stato corrente
  (`edit_workflow_screen`), oltre alla transizione.
- Transizioni con screen: quanto dei dati dello screen esporre al modello.
- Se in rete i gruppi accesi valgono per tutti o si possono restringere a un insieme di
  persone.

Da verificare sul campo, con esiti in `specs/bozze/`.
- Un utente ordinario può commentare, creare e modificare nelle community di prova, e che
  errore riceve dove non può.
- Che cosa notifica Interacta a ogni scrittura (osservatori, menzioni): serve a dire nella
  guida quante persone raggiunge un post scritto dal modello.

PRD toccato. La spec realizza e precisa RF-031; tocca RF-021 e i suoi sottorequisiti (senza
cambiare la libreria, salvo il modulo di patch condiviso), RF-027b (campo delle scritture
nello strumento dell'identità), RF-027c (accensione delle scritture), RF-028a e RF-028f
(rifiuto delle scritture all'avvio in rete, elenco degli strumenti in rete), RF-025 e
RNF-009, e §6 (contenuti scritti sul tenant per conto del modello).
Chiede la riconferma di §2 (che cosa può fare il client MCP), §6 e §7.
`CLAUDE.md`: la regola sulle scritture a gruppi c'è già; la spec aggiorna l'introduzione e
la mappa dei moduli.

Documentazione. La guida al server MCP spiega i gruppi, l'allowlist, il tetto e la modalità
di prova, con un percorso consigliato (prima in prova, poi una community, poi le altre) e le
avvertenze su contenuti non fidati e identità tecnica. `docs/cli.md` per le opzioni nuove,
`docs/index.md` e `README.md` perché cambia lo scope, senza numeri di versione; la guida al
server di rete per l'accensione in rete. Riga ⏳ in `ROADMAP.md` (M39).
```
