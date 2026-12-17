# PRD – pynteracta

Origine: ricostruito dal codice il 2026-10-08 da `/sddpa:init`
Stato: confermato (tutte le sezioni confermate dal maintainer; l'ultima il 2026-11-21)

Ogni sezione porta la data della conferma del maintainer; `/sddpa:specifica` chiede di
riconfermare le sezioni che la spec tocca. Le funzioni sono descritte per quello che il codice fa
davvero alla versione 0.14.0. Le spec per versione precedenti all'adozione del metodo stanno in
[`legacy/`](legacy/), congelate; la storia del progetto è in [`../PROGRESS.md`](../PROGRESS.md).

## 1. Scopo

Confermato dal maintainer il 2026-10-08.

`pynteracta` è una libreria Python 3.12+ e un client a riga di comando, non ufficiali, per l'API
REST `external_v2` della piattaforma Interacta™ (Dinova S.r.l. / Maggioli S.p.A.). Serve a chi
scrive automazioni e integrazioni interne: legge utenti, post, community, cataloghi, allegati,
task, gruppi e hashtag di un tenant con tipi espliciti, paginazione pigra ed esportazione su file.
Ha inoltre due usi voluti: essere la libreria che gli strumenti di *vibe coding* (agenti di
programmazione assistita) usano per lavorare con Interacta, quindi con un'API tipizzata, uniforme e
documentata che un agente possa scoprire e comporre; ed essere la base di un **server MCP non
ufficiale per Interacta**. Con [ADR 0002](adr/0002-server-mcp-locale-e-login-google-integrato.md)
il server entra nel pacchetto: locale, su stdio, avviato da `pynteracta mcp serve` e distribuito
come extra opzionale (`pynteracta[mcp]`), con letture curate e la scrittura dei task dietro un
flag esplicito (RF-027); lo stesso ADR porta nella libreria il login Google dal browser, con
rinnovo automatico della sessione (RF-026). Il login Google è realizzato dalla
[spec 10](10-google-login/spec.md); il server MCP dalla [spec 11](11-mcp-server/spec.md).
Dalla [spec 19](19-login-google-riusabile/spec.md) il login Google è riusabile da altri
pacchetti Python, attraverso un'interfaccia pubblica dichiarata, per autenticare una persona
dell'ente su servizi Google diversi da Interacta, con scope e voci di portachiavi propri
(RF-026h…RF-026k).
Con [ADR 0003](adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md) il server MCP
ha anche un trasporto di rete (HTTP), con identità Google per persona, per i colleghi
dell'ente, e un ponte locale per i client che avviano solo processi (RF-028, RF-029,
realizzati dalla [spec 14](14-mcp-rete/spec.md)); le scritture su task, commenti, post e
workflow si accendono a gruppi, su stdio e in rete, con allowlist di community, tetto e
modalità di prova (RF-031, realizzato dalla [spec 15](15-mcp-scritture-gruppi/spec.md)); il
tetto vale per tutti i gruppi, task compresi, ogni scrittura lascia una riga di traccia nei
log e lo stato del server di rete scade e si ripulisce da sé
([spec 18](18-mcp-difese/spec.md)). La ricerca di utenti e gruppi (RF-030) è
ritirata da [ADR 0005](adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md): per un
utente ordinario Interacta non trova nessuno.
La superficie è sincrona. Fino alla versione 0.9.4 era di sola lettura; con
[ADR 0001](adr/0001-apertura-della-superficie-di-scrittura.md) le scritture (post, post evento e
commenti, task, anagrafiche admin, upload di allegati) sono entrate nell'ambito e le spec dalla 02
alla 08 le hanno realizzate tutte: la superficie di scrittura dell'ADR è completa. Dalla
[spec 09](09-swagger-align/spec.md) la libreria espone tutti i 76 endpoint dello swagger
`external_v2` pinnato.

## 2. Attori e ruoli

Confermato dal maintainer il 2026-10-08 (riga "Utente Google" riconfermata il 2026-11-21,
spec 10).

| Attore | Ruolo o gruppo | Cosa può fare |
|---|---|---|
| Sviluppatore di integrazioni | usa la libreria da Python | istanzia `InteractaClient`, chiama le risorse `client.<risorsa>.*`, registra hook, legge gli errori tipizzati |
| Operatore | usa la CLI `pynteracta` | configura profili, si autentica, interroga ed esporta dati di lettura |
| Service account Interacta | identità tecnica del tenant | firma l'asserzione JWT (RS512) con cui la libreria ottiene l'access token; vede ciò che il tenant gli concede |
| Utente Google | identità personale già collegata a un utente Interacta | fornisce un access token Google, oppure (ADR 0002, RF-026) fa il login Google dal browser una volta e la libreria ne conserva e rinnova la sessione; in entrambi i casi la libreria scambia il token Google con un access token Interacta |
| Client MCP o agente LLM | agisce per conto della persona che lo avvia, con l'identità del profilo | chiama gli strumenti del server MCP locale (ADR 0002, RF-027): letture curate e le scritture dei gruppi accesi all'avvio (task, commenti, post, workflow; RF-031), solo nelle community dell'allowlist, entro il tetto, o in prova senza inviarle; mai l'area admin né l'eliminazione dei post. Con ADR 0003 raggiunge anche il server di rete, direttamente (Claude Code) o con il ponte locale (Claude Desktop), e lì agisce con l'identità Google della persona che ha fatto il login (RF-028, RF-029, spec 14) |
| Gestore del server MCP di rete | chi installa e avvia il server nella rete interna dell'ente (ADR 0003, RF-028, spec 14) | fornisce il client OAuth "Web" e i segreti del servizio (in file riservati) e tiene la cartella dello stato; decide quali gruppi di scrittura accendere, su quali community, con quale tetto per persona e se in prova (RF-031, spec 15), per tutte le persone che fanno il login; non agisce su Interacta per conto delle persone |
| Tenant Interacta | sistema esterno | espone l'API `external_v2`; decide visibilità e permessi, che la libreria non aggira |

## 3. Requisiti funzionali

Confermato dal maintainer il 2026-10-13 (i singoli requisiti portano la data della conferma
data dalla spec che li ha toccati). Uno per funzione; il dettaglio arriva con le spec che li
toccano.

- RF-001. Autenticazione con service account: da un file chiave JSON (`ServiceAccountKey`) la
  libreria costruisce un'asserzione JWT firmata RS512 e ottiene un access token dal tenant.
- RF-002. Autenticazione Google OAuth2: un access token Google (scope minimo `email`), fornito
  dall'utente o ottenuto con il login integrato (RF-026), viene scambiato con un access token
  Interacta. Verificato sul tenant il 2026-11-20: con il solo scope `profile` lo scambio
  risponde `401` `BAD_CREDENTIALS`. *(Precisato da ADR 0002, 2026-11-20.)*
- RF-003. Ciclo di vita del token: cache su file (`FileTokenCache`) o in memoria
  (`MemoryTokenCache`), refresh anticipato di 60 s rispetto alla scadenza, invalidazione quando il
  server rifiuta il token, chiave di cache distinta per tenant. Il token Interacta ottenuto
  dallo scambio Google dura un'ora (verificato sul tenant il 2026-11-20); con il login
  integrato la libreria rinnova da sola l'access token Google e ripete lo scambio (RF-026).
  *(Precisato da ADR 0002, 2026-11-20.)*
- RF-004. Identità corrente: dati dell'utente autenticato (`auth whoami`, `users me`,
  `users profile`).
- RF-005. Utenti: elenco paginato con filtri (stato, provider di login, manager, lingua, prefissi
  di nome ed email…) e ordinamento, iterazione su tutte le pagine, form di modifica
  (`get_for_edit`, che espone `occ_token`: RF-023a). *(Confermato dal maintainer il 2026-10-10,
  spec 05.)*
- RF-006. Post: dettaglio per id e per client uid, capabilities, storia degli eventi, stream
  globale, elenco in community con filtri su campi standard, custom e di workflow (validazione
  opzionale contro la definizione dei post della community) e ordinamento, controllo di visibilità
  con e senza commenti, elenco dei commenti. *(Confermato dal maintainer il 2026-10-10, spec
  03.)*
  - RF-006a. `PostCapabilities` espone `can_copy`, `can_edit_attachments`,
    `can_edit_workflow_screen_data` e le operazioni di workflow permesse, con cui il chiamante
    scopre l'`operation_id` delle transizioni. *(Spec 03, 2026-10-10.)*
  - RF-006b. Il dettaglio del post (`Post`) espone `draft` (bozza o pubblicato) e
    `publication_timestamp` (epoch in millisecondi, UTC), `None` se il tenant non li manda;
    `posts get` li mostra come `draft` e `publication_ts`. Il tenant di prova li manda.
    *(Spec 09, 2026-10-13.)*
  - RF-006c. `posts.list_in_community` e `iterate_in_community` accettano
    `to_manage_standard_tasks` e `to_manage_processes`, inviati come `toManageStandardTasks` e
    `toManageProcesses` nei filtri della community solo se indicati; in CLI
    `posts list --to-manage-standard-tasks` e `--to-manage-processes`. *(Spec 11,
    2026-11-28.)*
  - RF-006d. `Post.hashtags` restituisce gli hashtag del dettaglio del post come `PostHashtag`
    (id e nome), una lista vuota se il server non li manda. *(Spec 11, 2026-11-28.)*
  - RF-006e. La convalida dei filtri sui campi delle schermate (`screenFieldFilters`:
    `validate_field_filters(..., screen=True)`, `validate_with=` di `list_in_community` e
    `iterate_in_community`, `posts list --screen-field-filter … --validate`) controlla i campi
    delle schermate del workflow della definizione dei post (RF-007b), non i campi custom; con le
    stesse regole (colonna esistente, abbinamento tipo ↔ `type_id` confermato, valori
    enumerativi ammessi); una definizione senza workflow rifiuta ogni filtro. *(Spec 20,
    2026-12-13.)*
- RF-007. Community: elenco, dettagli singoli e in blocco, definizione dei post (singola e
  multipla).
  - RF-007a. Community per capability di visualizzazione dei post:
    `communities.list_by_view_post_capability(level=None)` con `ViewPostCapabilityLevel`
    (`PRIVATE`, `PUBLIC`, `ALL`) o il suo nome come stringa senza distinzione di maiuscole, un
    valore diverso rifiutato prima della richiesta; senza livello il parametro non è inviato e
    decide il server (sul tenant di prova, con il service account, come `ALL`: le tre scelte e
    nessuna danno le stesse 15 community, contro le 9 di `list()`). In CLI
    `communities list-by-view-post [--level private|public|all]`. *(Spec 09, 2026-10-13.)*
  - RF-007b. La definizione dei post espone il workflow in forma tipizzata:
    `PostDefinition.workflow` (`PostWorkflowDefinition`, o `None` se manca o non è un oggetto)
    con `id`, `title`, `empty`, `screen_fields` (`WorkflowScreenFieldDefinition`: id,
    etichetta, tipo come `FieldType` più `type_raw`, valori enumerativi come `FieldEnumValue`),
    `states` (`WorkflowState`: id, nome, external id, iniziale, terminale, eliminato, metadati)
    e `transitions` (`WorkflowTransition`: id, nome, external id, stati di partenza e di arrivo,
    `has_screen`), ciascuno con `.raw`; la scorciatoia `PostDefinition.workflow_screen_fields`
    dà i campi delle schermate, una lista vuota senza workflow. Gli elementi che non sono
    oggetti sono saltati. Vale anche per `PostDefinitionMap`. *(Spec 20, 2026-12-13.)*
  - RF-007c. In CLI `communities workflow COMMUNITY_ID [--show fields|states|transitions]`
    elenca campi delle schermate (`id`, `label`, `type`), stati (`id`, `name`, `initial`,
    `terminal`) o transizioni (`id`, `name`, `from_state`, `to_state`, `has_screen`) della
    definizione dei post, con il rendering comune (RF-015); una community senza workflow non
    elenca nulla. *(Spec 20, 2026-12-13.)*
- RF-008. Cataloghi: elenco dei cataloghi e delle voci, con iterazione; le scritture di
  cataloghi e voci stanno su `client.catalogs` (RF-023, RF-023e). *(Confermato dal maintainer il 2026-10-12, spec 06.)*
- RF-009. Allegati: elenco per post, dettaglio per id, controllo di visibilità.
- RF-010. Task: dettaglio per id.
  - RF-022a. La lettura di un task espone `occ_token`, il token di concorrenza da passare alla
    modifica. *(Spec 02, 2026-10-08.)*
- RF-011. Gruppi: elenco, membri di un gruppo, form di modifica (`get_for_edit`, che espone
  `occ_token`: RF-023a). *(Confermato dal maintainer il 2026-10-10, spec 05.)*
- RF-012. Hashtag di una community. L'endpoint sta sotto `admin/` e risponde `403` a un utente
  ordinario: non è esposto dal server MCP (RF-027). *(Precisato dalla spec 11, 2026-11-28.)*
- RF-013. Form di modifica dell'area admin (sola lettura): workspace, catalogo, voce di catalogo,
  credenziali utente (`UserCredentialsForEdit` espone `occ_token`, e `users.get_credentials_for_edit`
  è l'alias di `admin_manage.user_credentials_for_edit`: RF-023a). *(Confermato dal maintainer il
  2026-10-10, spec 05.)* Tutte le façade dei form espongono `occ_token`, `CatalogForEdit` anche
  `parent_catalog_id` (RF-023e). *(Confermato dal maintainer il 2026-10-12, spec 06.)*
- RF-014. Paginazione pigra: `PageIterator` e i metodi `iterate*()` seguono `nextPageToken` fino
  all'esaurimento; nella CLI `--all`, `--page-token`, `--count`.
- RF-015. Output CLI componibile: `table` (default), `json`, `yaml`; `--full` e `--fields` per la
  selezione dei campi; `--web-url` per i deep link; `--export` su csv/json/yaml/parquet, formato
  dedotto dall'estensione (`yaml` e `parquet` sono extra opzionali).
  - RF-015a. La CLI termina con exit code `9` quando una scrittura fallisce per conflitto di
    concorrenza (`409`), distinto dagli altri errori. *(Spec 02, 2026-10-08.)*
- RF-016. Configurazione: profili in `config.toml` (`platformdirs`, override con
  `PYNTERACTA_CONFIG_FILE`), variabili `PYNTERACTA_*`, flag globali della CLI; precedenza flag >
  env > file > default; comandi `config profile|add-profile|set|use-profile|remove-profile` che
  conservano commenti e formattazione del file (`tomlkit`).
  - RF-016a. Campo di profilo `google_client_id` (`PYNTERACTA_GOOGLE_CLIENT_ID`), l'id del
    client OAuth del login integrato. *(Spec 10, 2026-11-21.)*
  - RF-016b. Senza `--profile`, `auth login` (integrato, con token statico e con service
    account) lavora sul profilo corrente di `config.toml`; un `InteractaClient` che risolve da
    sé il profilo usa il nome del profilo corrente per la sessione Google e per la chiave della
    cache del token. *(Spec 10, 2026-11-21.)*
  - RF-016c. Senza `--profile`, `config set` scrive nel profilo corrente di `config.toml`, lo
    stesso che legge `config get`; senza `current_profile` nel file vale `default`. Funziona
    anche su un file che non supera la convalida, così lo si può riparare. *(Deciso dal
    maintainer il 2026-12-17, branch `bugfix_config_set_profilo`.)*
  - RF-016d. Un problema di configurazione (file illeggibile, profilo mancante, senza `base_url` o
    con un valore non valido) è in CLI un messaggio che nomina profilo e campi, mai i valori, con
    exit code `2` (`1` per `auth logout`); se manca `base_url` il messaggio dà il comando per
    impostarlo. Si convalida solo il profilo in uso, dopo variabili d'ambiente e flag, che lo
    possono completare: un altro profilo non valido non ferma i comandi né il server MCP.
    `auth login` usa la connessione del profilo su cui lavora; a uno nuovo o senza `base_url` dà
    quella del profilo corrente. *(Deciso dal maintainer il 2026-12-17, branch
    `bugfix_profilo_incompleto`.)*
- RF-017. Audit log opzionale delle chiamate API (`audit_log`), su console o su file JSON lines
  rotante (`audit_log_file`, `audit_log_max_bytes`, `audit_log_backups`); i body sono registrati
  solo con `audit_log_bodies`; `audit_log_raw` disattiva la redazione sul solo canale di logging,
  con avviso. *(Confermato dal maintainer il 2026-10-08, spec 01.)*
- RF-018. Hook di richiesta e risposta (`ClientHooks`) che ricevono `RequestInfo` e
  `ResponseInfo`, senza tipi `httpx`. *(Confermato dal maintainer il 2026-10-08, spec 01.)*
- RF-019. Errori tipizzati: ogni stato HTTP è mappato su una sottoclasse di `InteractaError`
  (autenticazione, permessi, non trovato, validazione, concorrenza, server, trasporto), con
  stato, metodo, URL, body e `request_id`. Vale anche per le scritture di cataloghi, voci e
  workspace (`409` → `ConcurrencyError`, nessun nuovo tentativo). *(Confermato dal maintainer il 2026-10-12, spec 06.)*
  - RF-023d. Una `GET` che riceve `204` senza corpo solleva `NotFoundError` (`status_code == 204`):
    è la risposta del tenant al form di modifica di un utente inesistente. *(Spec 05,
    2026-10-10.)*
- RF-020. Deep link web (`WebUrls`) a post, utenti e community a partire da `base_url` e
  `base_path`.

Scritture, decise con [ADR 0001](adr/0001-apertura-della-superficie-di-scrittura.md): ogni spec
che le realizza ne precisa i dettagli (RF-022 dalla [spec 02](02-task-write/spec.md), 0.10.0;
RF-021 per i post custom, i commenti e il workflow dalla [spec 03](03-post-write/spec.md) e per i
post evento dalla [spec 08](08-event-post-write/spec.md); RF-024 dalla
[spec 04](04-attachment-upload/spec.md); RF-023 dalle [spec 05](05-admin-users-groups/spec.md) e
[06](06-admin-catalogs-workspace/spec.md)). Stessa forma
delle letture (façade con `.raw`, kwargs espliciti
più `*_raw`, comando CLI, test unit e contract).

- RF-021. Post e commenti: creazione e modifica di post e post-evento (dati, campi custom,
  allegati, watcher, dati di screen del workflow), transizione di workflow, copia, eliminazione e
  marcatura per cancellazione, risposta di partecipazione a un evento, creazione di commenti; con
  gli helper di lettura propedeutici (`post-data-for-create|edit|copy`, `event-post-data-for-*`,
  `post-workflow-screen-data-for-edit`). La spec 03 realizza i post custom, i commenti e il
  workflow; la spec 08 i post evento. *(Confermato dal maintainer il 2026-10-10, spec 03, e il
  2026-10-13, spec 08.)* Nella tabella dei commenti della CLI l'autore (`creator`) è nome e
  cognome, la `caption` solo se mancano entrambi. *(Precisato dalla spec 17, 2026-12-05.)*
  - RF-021a. Le letture propedeutiche `get_for_create`, `get_for_edit`, `get_for_copy` sono
    esposte come letture e restituiscono `occ_token` (dove il server lo dà) e i dati editabili;
    `edit`, `edit_custom_data` e `copy` ricevono l'`occ_token` dal chiamante. *(Spec 03.)*
  - RF-021b. `posts edit`, `posts edit-custom-data` e `posts copy` in CLI sono patch: rileggono i
    dati propedeutici e rimandano i campi non indicati; `--custom-data` e `--screen-data`
    sovrascrivono chiave per chiave; `--occ-token` e `--screen-occ-token` impongono solo il token.
    *(Spec 03.)* I campi custom che la definizione dei post dichiara `readonly` non si rimandano,
    perché Interacta rifiuta la scrittura che ne contiene uno (`400 READONLY_FIELD`); un valore
    dato con `--custom-data` o `--json` parte comunque. La definizione si legge prima di upload e
    scrittura, solo se ci sono campi custom riletti: se la lettura fallisce non si scrive nulla.
    `posts copy` avvisa sullo standard error, con id ed etichetta e senza il valore, dei campi
    `readonly` compilati che la copia non ha. *(Precisato dalla spec 23, 2026-12-16.)*
  - RF-021c. `edit_attachments` e gli `attachments` di `create`, `edit`, `copy`, `add_comment`
    accettano riferimenti già noti al server e, dalla spec 04, i file appena caricati
    (`UploadedAttachment`, RF-024); `posts edit-attachments` in CLI è arrivato con la spec 04
    (RF-024a). Dalla spec 09 un `UploadedAttachment` con `downloadable` porta il flag nella voce
    degli allegati (RF-024b), che il server accetta solo sui post. *(Spec 03, aggiornato dalle
    spec 04 e 09.)*
  - RF-021d. In scrittura i riferimenti a voci di catalogo, utenti e gruppi nei campi custom e nei
    dati di screen si inviano come id, anche se le letture li restituiscono come oggetti; le patch
    della CLI traducono i valori letti che rimandano. `edit-post` e `copy-post` sostituiscono il
    post: la descrizione omessa conta come vuota. *(Spec 03, verificato sul tenant il
    2026-10-09.)*
  - RF-021e. Post evento: `create_event`, `edit_event`, `copy_event`, `participate` e le letture
    `get_event_for_create|edit|copy` stanno su `client.posts` con un kwarg per campo del DTO; il
    blocco `event` lo compone la libreria; `start_at` ed `end_at` sono `datetime` con fuso,
    inviati come data-ora locale più il nome IANA del fuso di `start_at` (RNF-010), o sole date
    senza fuso per gli eventi `all_day`; in lettura (`EventData`) sono nel fuso dell'evento, e
    `date` per gli eventi tutto il giorno; gli invitati si passano per id con un tipo unico
    facoltativo; la risposta di partecipazione è `ParticipationAnswer` (sì 1, forse 2, no 3), con
    le note in testo inviate come delta, e vale per l'identità autenticata (anche il service
    account, anche se non invitato). Il server sostituisce il post in modifica e copia: titolo,
    visibilità, fine, luogo e invitati sono obbligatori, la descrizione omessa conta come vuota,
    il fuso omesso diventa quello del server; gli invitati sono obbligatori con almeno un ospite
    (`typeId` 0 o omesso) e la lettura propedeutica non li restituisce. La libreria non aggiunge
    nulla da sola: lo dice la documentazione. *(Spec 08, verificato sul tenant il 2026-10-13.)*
    Il nome di un invitato utente è nome e cognome, la `caption` solo se mancano entrambi.
    *(Precisato dalla spec 17, 2026-12-05.)*
  - RF-021f. In CLI: `posts create-event|edit-event|copy-event|participate|
    get-event-for-create|get-event-for-edit|get-event-for-copy`. `edit-event` e `copy-event`
    sono patch che rileggono il form evento e rimandano titolo, descrizione, visibilità,
    copertina e il blocco `event` ripulito dai campi di sola lettura, con gli invitati tradotti
    in `{id, typeId}`; gli invitati, che la lettura non restituisce, si ripassano con
    `--invite-user`/`--invite-group`; `--start`/`--end` accettano data-ora o sola data nel fuso
    di `--timezone` (in `edit-event`, per default quello dell'evento letto), e con `allDay` nel
    blocco unito diventano sole date senza fuso; `--cover` carica la copertina (RF-024a). *(Spec
    08.)*
  - RF-021g. Stati e transizioni del workflow di un post si leggono con le facciate
    `WorkflowState` e `WorkflowTransition` (RF-007b): `PostCapabilities.workflow_transitions`,
    `WorkflowOperationResult.new_state` e `new_transitions`, `workflow_state` di `PostForEdit`
    e `WorkflowScreen`. I nomi che restituiscono i DTO generati
    (`workflow_permitted_operations`, `new_current_state`, `new_permitted_operations`,
    `current_workflow_state`) sono deprecati secondo RNF-015. Negli strumenti MCP
    `get_post_capabilities` ed `execute_workflow_operation` un elemento delle transizioni che
    non è un oggetto è saltato. *(Spec 21, 2026-12-14.)*
- RF-022. Task: creazione, modifica, eliminazione. La libreria invia solo i campi passati, in una
  sola richiesta; `edit` riceve l'`occToken` dal chiamante. Il server tratta la modifica come una
  sostituzione (i campi omessi sono azzerati, tranne watcher e allegati, che hanno coppie
  add/remove) ed esige assegnatario e scadenza: lo dice la documentazione, la libreria non aggiunge
  nulla da sola. *(Confermato dal maintainer il 2026-10-08, spec 02.)*
- RF-023. Anagrafiche admin: creazione, modifica, eliminazione e credenziali degli utenti;
  creazione, modifica, eliminazione e membri dei gruppi (spec 05, 0.12.0); creazione, modifica e
  flag `deleted` (cancellazione logica, reversibile: l'API non elimina) di cataloghi e voci;
  modifica del workspace: nome, traduzioni, descrizione, membri, ruoli, copertina e logo
  (spec 06, 0.13.0). La libreria invia solo i campi passati, in una sola richiesta; `edit`,
  `edit_entry`, `edit_credentials`, `edit_members` ed `edit_workspace` ricevono l'`occToken` dal
  chiamante (per il workspace nel path). Semantica del server verificata sul tenant
  (spec 05): `users.edit` esige `firstname` e `lastname` e azzera `contactEmail`, `privateEmail`
  ed `externalId` omessi, mentre mantiene preferenze, info e impostazioni omesse; `groups.edit`
  esige `name` e azzera `email`, `externalId` e `visible` omessi, mentre mantiene i membri; in
  `edit_credentials` i blocchi omessi sono mantenuti, un blocco con `active`/`enabled` falso e
  senza account id lo rimuove, con account id è rifiutato (`INVALID_VALUE`), e username e account
  id devono stare nel dominio del tenant; dopo `delete` utente e gruppo spariscono (il form utente
  risponde `204` vuoto: RF-023d); la password generata alla creazione arriva come stringa, che la
  façade espone in lista (`generated_password`), ed è redatta in log, audit log, hook e messaggi
  di eccezione; l'`occToken` restituito da `edit_members` vale per la chiamata successiva. Lo dice
  la documentazione, la libreria non aggiunge nulla da sola. *(Confermato dal maintainer il
  2026-10-10, spec 05.)* Semantica verificata sul tenant (spec 06): `catalogs.edit` ed
  `edit_entry` sostituiscono per intero la mappa del nome o della label (le lingue omesse perdono
  il testo e `it` riceve quello passato) ed `edit_entry` azzera `externalId` e parent omessi;
  `…/entries/{id}/deleted` risponde con `entryId`; un catalogo disabilitato non compare più e
  `catalogs.list([id])` risponde `400` `NOT_EXISTS`; la `GET` del form di una voce risponde con
  qualunque `catalogId` nel path; `edit_workspace` esige `name` (`400` `REQUIRED_FIELD`) e la sua
  risposta ha l'`occ_token` successivo ma i conteggi di utenti e gruppi a `0`; il tenant può
  rispondere mappe per lingua con valori `null`. *(Confermato dal maintainer il 2026-10-12, spec 06.)*
  - RF-023a. Le letture per la modifica (`UserForEdit`, `GroupForEdit`,
    `UserCredentialsForEdit`) espongono `occ_token`, il token di concorrenza da passare alla
    scrittura; `users.get_credentials_for_edit` è l'alias di
    `admin_manage.user_credentials_for_edit`. *(Spec 05, 2026-10-10.)*
  - RF-023b. In CLI: `users create|edit|edit-credentials|delete` e
    `groups create|edit|edit-members|delete`. `users edit` e `groups edit` sono patch che
    rileggono il form e rimandano i campi non indicati; `groups edit` non tocca i membri, che si
    cambiano con `groups edit-members` (`--add`/`--remove`, o `--json` per più gruppi con exit `9`
    se un gruppo è in conflitto); `users edit-credentials` invia solo i blocchi indicati e
    `--no-google`, `--no-microsoft`, `--no-custom` rimuovono un blocco con conferma, perché il
    server mantiene i blocchi omessi e non ha credenziali disattivate. La password custom arriva
    solo da stdin o da prompt nascosto (`--password-stdin`) o è generata dal server
    (`--generate-password`), mai da un argomento; la password generata compare nell'output di
    `users create` (anche in `--export`, con avviso nei docs). *(Spec 05, 2026-10-10.)*
  - RF-023c. `groups.edit_members` su un singolo gruppo solleva `ConcurrencyError` quando il
    server lo mette in `concurrencyErrorGroups`, anche se lo stato è `200`; `edit_members_bulk`
    restituisce le due liste senza sollevare. *(Spec 05, 2026-10-10.)*
  - RF-023e. Le letture per la modifica di catalogo, voce e workspace (`CatalogForEdit`,
    `CatalogEntryForEdit`, `WorkspaceForEdit`) espongono `occ_token`; `CatalogForEdit` espone
    `parent_catalog_id` e `WorkspaceForEdit` `translations`; le lingue con valore `null` sono
    scartate dalle mappe; `catalogs.get_for_edit` e `catalogs.get_entry_for_edit` sono alias di
    `admin_manage.catalog_for_edit` e `catalog_entry_for_edit`. *(Spec 06, 2026-10-12.)*
  - RF-023f. In CLI: `catalogs create|edit|delete|restore`,
    `catalogs create-entry|edit-entry|delete-entry|restore-entry` e `admin-manage edit-workspace`.
    Le mappe per lingua si passano con `--name|--label|--description LANG=TESTO` ripetibili e si
    uniscono per lingua alla mappa letta o di `--json`. `catalogs edit`, `edit-entry` ed
    `edit-workspace` sono patch che rileggono il form (anche con `--occ-token`) e rimandano nome o
    label, parent ed external id, o nome, traduzioni e descrizione; `edit-workspace` rilegge il
    form dopo la modifica per mostrare i conteggi e, se la rilettura fallisce, avvisa ed esce `0`;
    `--cover` e `--logo` caricano i file (RF-024a) e al primo upload fallito escono `11` senza
    modifica. `delete` e `delete-entry` sono cancellazioni logiche con conferma (RF-025a),
    reversibili con `restore` e `restore-entry`, che non chiedono conferma; il flag `deleted` non
    passa da `edit`. *(Spec 06, 2026-10-12.)*
- RF-024. Upload di allegati in due passi: `POST core/storage/upload-new-attachment` senza corpo
  restituisce il riferimento (`contentRef`), l'URL dello storage temporaneo e i campi di una
  policy firmata; il file si carica con un form multipart `POST` a quell'URL, con i campi della
  policy prima del file (verificato sul tenant il 2026-10-10: il `PUT` è rifiutato).
  `client.attachments.upload(file, *, name, mime_type)` esegue entrambi i passi e restituisce
  `UploadedAttachment`, accettato dagli allegati delle scritture di post, commenti e task (nuova
  versione con `as_version_of`); `request_upload_url()` espone il primo passo. Una risposta non
  2xx dello storage è `UploadError`, timeout e rete `TransportError`; nessun nuovo tentativo.
  *(Confermato dal maintainer il 2026-10-10, spec 04.)*
  - RF-024a. In CLI: `attachments upload PATH`; `--attach PATH` ripetibile su
    `posts create|comment|edit|copy` e `tasks create|edit`, accodato agli allegati di `--json`;
    `posts edit-attachments` con `--add PATH`, `--remove ID`, `--update ID=PATH` (il server
    mantiene l'id, incrementa la versione e applica il nome nuovo). `UploadError` esce con exit
    code `11`; al primo upload fallito nessuna scrittura parte verso Interacta. *(Spec 04.)*
  - RF-024b. `attachments.upload(..., downloadable=None)`: il flag non va allo storage;
    `UploadedAttachment.downloadable` lo conserva e `as_write_input()` e `as_version_of()` lo
    aggiungono come `"downloadable"` solo se indicato (omesso, il default del server è
    scaricabile). Sul tenant di prova è applicato agli allegati dei post custom ed evento,
    mentre su commenti e task il server rifiuta la scrittura con `400` ("Unrecognized field"):
    la libreria lo invia così come lo riceve e lo dice la documentazione. In CLI passa solo
    negli allegati di `--json`. *(Spec 09, 2026-10-13.)*
- RF-025. Concorrenza ottimistica: dove l'API richiede un `occToken`, la libreria lo espone al
  chiamante e mappa il `409` su `ConcurrencyError`; non rilegge e non riprova da sola. Le
  operazioni distruttive nella CLI chiedono conferma esplicita. *(Confermato dal maintainer il
  2026-10-08, spec 02.)*
  - RF-025a. `tasks delete` (e i comandi distruttivi futuri) chiede conferma mostrando id e titolo;
    `--yes` la salta; senza terminale interattivo e senza `--yes` il comando rifiuta con exit code
    `2` e non invia nulla. *(Spec 02, 2026-10-08.)*
  - RF-025b. `tasks edit` modifica solo i campi indicati: rilegge il task e rimanda gli altri,
    perché il server sostituisce il task intero; `--occ-token` impone solo il token. *(Spec 02,
    2026-10-08, dopo la prova sul tenant.)*

Login Google integrato e server MCP, decisi con
[ADR 0002](adr/0002-server-mcp-locale-e-login-google-integrato.md): il login è realizzato
dalla [spec 10](10-google-login/spec.md), il server MCP dalla [spec 11](11-mcp-server/spec.md);
ogni spec che li realizza ne precisa i dettagli e aggiunge i sottorequisiti.

- RF-026. Login Google integrato: `pynteracta auth login --google` esegue il flusso OAuth2 per
  applicazioni installate (authorization code con PKCE e redirect su loopback) con un client
  OAuth dell'organizzazione, il cui id sta nel profilo, e con lo scope minimo dello scambio
  (`email`, RF-002). La libreria conserva il refresh token (RNF-012) e rinnova da sola l'access
  token Google quando deve ripetere lo scambio con Interacta; la sessione si può eliminare
  (logout). Il token statico (`--google-token`, `PYNTERACTA_GOOGLE_OAUTH2_TOKEN`,
  `google_token`, `google_token_provider`) resta valido. Il client "Desktop" di Google richiede
  il client secret allo scambio del codice (verificato il 2026-11-20): la persona lo fornisce
  una volta, mai come argomento di riga di comando. *(ADR 0002, 2026-11-20; realizzato dalla
  spec 10, 2026-11-21.)*
  - RF-026a. Il login integrato si avvia con `auth login --google` senza token statico; flag
    `--google-client-id`, `--google-client-file` (id e secret dal JSON del client "Desktop"
    scaricato dalla console Google, letto una volta e mai salvato), `--client-secret-stdin`,
    `--replace-client-secret`, `--no-browser`, `--login-timeout` (predefinito 300 s); profilo
    e portachiavi sono scritti solo dopo lo scambio riuscito con Interacta; i flag del login
    integrato insieme a un token statico sono un errore d'uso (exit `2`). *(Spec 10, 2026-11-21.)*
  - RF-026b. La sessione è distinta per profilo e tenant; il client secret è legato all'id del
    client. Precedenza: token o provider esplicito > variabile d'ambiente > sessione salvata.
    Un client costruito senza profilo non usa la sessione. *(Spec 10, 2026-11-21.)*
  - RF-026c. Rinnovo senza browser. `invalid_grant` e sessione assente → `AuthenticationError`
    con l'invito al login; `invalid_client` → `AuthenticationError` con l'indicazione di
    sostituire il secret; rete e timeout → `TransportError` senza nuovo tentativo. Una sessione
    rifiutata resta nel portachiavi finché non è sostituita o eliminata. *(Spec 10, 2026-11-21.)*
  - RF-026d. `auth status`: stato del profilo e della sessione senza rete e senza segreti, exit
    `0`; `--check` prova l'autenticazione ed esce `3` se fallisce. *(Spec 10, 2026-11-21.)*
  - RF-026e. `auth logout` elimina la sessione Google del profilo senza rete;
    `--forget-client-secret` elimina il secret; `--revoke` revoca presso Google ed elimina
    comunque in locale; quando non c'è nulla da revocare o da eliminare lo dice in una nota,
    con exit `0`. *(Spec 10, 2026-11-21.)* Logout e login Google eliminano il token in cache
    del token manager che il client userebbe per il metodo di autenticazione del profilo, anche
    se il profilo conserva un `service_account_key` di una configurazione precedente; il logout
    dice "Token cache cleared" solo se un token è stato eliminato, altrimenti lo dice in una
    nota. *(Precisato dalla spec 12, 2026-11-28.)*
  - RF-026f. Funzioni pubbliche di libreria per login, logout e stato su un profilo
    (`pynteracta.google_login`). *(Spec 10, 2026-11-21.)* Oltre a queste è pubblica
    l'interfaccia di RF-026h, per gli altri pacchetti. *(Precisato dalla spec 19,
    2026-12-09.)*
  - RF-026g. Extra `pynteracta[google]` (porta `keyring`); senza, il login integrato fallisce
    nominando l'extra. Anche l'extra `pynteracta[mcp]` porta `keyring`. *(Spec 10,
    2026-11-21; precisato dalla spec 11, 2026-11-28.)* L'extra `pynteracta[mcp]` porta anche
    il trasporto di rete (RF-028) e il ponte (RF-029): nessun extra distinto, con `filelock`
    per il lock tra i ponti. *(ADR 0004, 2026-11-29; realizzato dalla spec 14, 2026-12-01.)*
  - RF-026h. Interfaccia pubblica del login Google per altri pacchetti
    (`pynteracta.google_oauth`, `pynteracta.google_session`, `pynteracta.keychain`): funzioni
    di base del protocollo (PKCE e `state`, indirizzo di consenso, ascolto su loopback,
    lettura dell'indirizzo di ritorno incollato, scambio del codice, rinnovo, email
    dell'account, revoca, file del client), portachiavi di sistema e trasporto per gli
    endpoint di Google con `User-Agent`, tempo massimo, hook e audit di chi chiama. È
    dichiarata in una pagina di `docs/api/` e nell'elenco dei nomi esportati dai moduli, ed è
    protetta da un test su nomi e firme; una modifica incompatibile passa da una spec e porta
    una nota di rottura nel changelog. *(Spec 19, 2026-12-09.)*
  - RF-026i. Flusso generico di login senza Interacta: gli scope li indica chi chiama
    (esattamente quelli, predefinito `email`, elenco vuoto rifiutato); il risultato contiene
    token, email se disponibile, scope concessi come li scrive Google e durata dell'access
    token; nulla è salvato. La sessione nel portachiavi si gestisce a passi separati
    (salvare, stato, rinnovo, eliminazione, revoca), con servizio e voce scelti da chi
    chiama; il client secret sta nel servizio di chi chiama, per id del client. Il login di
    `pynteracta` usa lo stesso flusso. *(Spec 19, 2026-12-09.)*
  - RF-026j. Login senza browser sulla stessa macchina, come funzione di libreria: indirizzo
    di consenso con ritorno su un loopback senza ascolto e lettura dell'indirizzo di ritorno
    incollato, con gli stessi controlli dell'ascolto. Nessun comando nella CLI di
    `pynteracta`. *(Spec 19, 2026-12-09.)*
  - RF-026k. I messaggi d'errore del login portano i suggerimenti forniti da chi chiama
    (rifare il login, sostituire il client secret, portachiavi mancante); senza suggerimenti
    non citano comandi né pacchetti. Quelli di `pynteracta` restano invariati. *(Spec 19,
    2026-12-09.)*
- RF-027. Server MCP locale: `pynteracta mcp serve` avvia un server MCP sul solo trasporto
  stdio, distribuito come extra opzionale (`pynteracta[mcp]`). Agisce con l'identità del
  profilo: quella prevista è Google OAuth2 personale; un profilo con service account è
  accettato con un avviso, sullo standard error e nello strumento dell'identità corrente.
  Espone letture curate per intento (identità corrente, community, post, storia, commenti,
  allegati, cataloghi, dettaglio di un task), con output ridotto e paginazione limitata; mai
  gli endpoint `admin/*` né gli elenchi di utenti e gruppi. Gli hashtag di una community non
  sono esposti: l'endpoint sta sotto `admin/` e risponde `403` a un utente ordinario (prova del
  2026-11-21, `bozze/verifiche-adr-0002.md`); gli hashtag di un post arrivano dal suo dettaglio.
  Creazione, modifica ed eliminazione dei task sono registrate come strumenti solo con
  `--enable-task-writes`; nessun'altra scrittura è esposta. Le regole sulle scritture valgono
  anche qui (RF-025, RNF-009): un esito incerto torna al modello come "esito sconosciuto, non
  ripetere", un `409` come conflitto. L'eliminazione è dichiarata distruttiva nelle annotazioni
  MCP, ma la conferma della persona la decidono il client e le sue impostazioni dei permessi
  (Claude Code in modalità `auto` non la chiede): la guida indica come ottenerla. Il server non
  apre mai il browser: se la sessione Google manca o è revocata, gli strumenti rispondono con
  un errore che indica di rieseguire il login. *(ADR 0002, 2026-11-20; realizzato dalla
  spec 11, 2026-11-28.)* I limiti su trasporto, utenti e gruppi e scritture descrivono il
  server realizzato dalla spec 11: ADR 0003 li supera con RF-028…RF-031. *(Precisato da
  ADR 0003, 2026-11-29.)* Il limite su utenti e gruppi resta: RF-030 è ritirato. *(Precisato
  da ADR 0005, 2026-12-01.)* Il server ha due trasporti: stdio, il predefinito, descritto qui, e
  HTTP (RF-028), realizzato dalla spec 14. *(Precisato dalla spec 14, 2026-12-01.)* Le
  scritture si accendono a gruppi (RF-031). *(Precisato dalla spec 15, 2026-12-02.)*
  - RF-027a. Avvio: `pynteracta mcp serve [--profile] [--enable-task-writes]`, con le opzioni
    globali della CLI. Senza la libreria MCP, o con profilo inesistente o configurazione non
    valida, esce con codice `2` e il motivo sullo standard error. L'avvio non fa richieste di
    rete e non apre il browser. Con un service account scrive un avviso sullo standard error e
    lo ripete nello strumento dell'identità; con service account e scritture un secondo avviso.
    Le chiamate verso Interacta sono eseguite una alla volta. *(Spec 11, 2026-11-28.)*
  - RF-027b. Letture: 12 strumenti (`get_current_identity`, `list_communities`,
    `get_community`, `get_post_definition`, `search_posts`, `list_global_stream`, `get_post`,
    `list_post_history`, `list_post_comments`, `list_post_attachments`,
    `list_catalog_entries`, `get_task`), dichiarati di sola lettura. Risultati ridotti ai campi
    elencati nella spec, con il link web quando `WebUrls` lo costruisce; persone con id, nome
    ed email; date-ora in ISO 8601 con l'offset del fuso locale; pagina predefinita 20 e
    massima 50, con cursore, senza iterazione automatica; allegati solo come metadati. Le
    descrizioni degli strumenti che restituiscono testo di altri avvertono che è contenuto di
    terzi, da trattare come dato. *(Spec 11, 2026-11-28.)* La descrizione di
    `get_current_identity` è la stessa nei due trasporti. *(Precisato dalla spec 14,
    2026-12-01.)* Le letture sempre attive sono 13, con `get_post_capabilities` (che cosa
    l'identità può fare su un post e le transizioni permesse); `get_current_identity`
    restituisce `write_groups`, `write_communities`, `dry_run`, `max_writes` e
    `writes_remaining` al posto di `task_writes_enabled`. *(Precisato dalla spec 15,
    2026-12-02.)* `writes_remaining` è un numero con qualunque gruppo acceso, anche con i
    soli task, ed è `null` solo senza gruppi. *(Precisato dalla spec 18, 2026-12-07.)* Il
    nome di una persona è nome e cognome; la `caption` di Interacta, la riga
    mostrata sotto il nome (spesso l'ufficio), vale solo se mancano entrambi. Un post collegato
    in un campo custom torna con `id`, `title`, `custom_id`, `state` (`id`, `name`) e
    `deleted` quando Interacta li dà, senza altri metadati del workflow né link. *(Precisato
    dalla spec 17, 2026-12-05.)* `get_post_definition` restituisce anche
    `workflow_screen_fields`: id, etichetta e tipo di ogni campo delle schermate del workflow
    (RF-007b), una lista vuota senza workflow. *(Precisato dalla spec 20, 2026-12-13.)* Ogni campo custom
    di `get_post_definition` porta `readonly`, vero o falso. *(Precisato dalla spec 23,
    2026-12-16.)*
  - RF-027c. Scritture dei task solo con `--enable-task-writes`, mai da variabile d'ambiente o
    profilo: `create_task` (titolo, scadenza con fuso e assegnatario obbligatori),
    `edit_task` come patch con rilettura e token di concorrenza del modello, `delete_task`
    dichiarato distruttivo. `409` → conflitto senza rilettura; timeout, rete o `5xx` sulla
    richiesta di scrittura → esito sconosciuto. *(Spec 11, 2026-11-28.)* Lo stesso per una
    risposta `2xx` che non si legge (non JSON, non un oggetto): la scrittura può essere
    applicata. *(Precisato dalla spec 14, 2026-12-01.)* `--enable-task-writes` è l'alias del
    gruppo `tasks` (RF-031a); il divieto di accendere le scritture da variabile d'ambiente o
    profilo vale per stdio; le descrizioni dei task dicono dove prendere gli id delle persone
    (ADR 0005). *(Precisato dalla spec 15, 2026-12-02.)*
  - RF-027d. Errori come risultati leggibili dal modello: categoria, messaggio, cosa fare,
    stato HTTP e `request_id`; mai body, URL completi, tracce dello stack o segreti. Dopo un
    errore il server resta attivo. *(Spec 11, 2026-11-28.)* Categoria `rate_limited` per il
    limite di frequenza del server di rete; il suggerimento degli errori di autenticazione
    dipende dal trasporto: su stdio rieseguire `pynteracta auth login`, in rete rifare il login
    dal client MCP. *(Precisato dalla spec 14, 2026-12-01.)* Categorie `write_not_allowed` e
    `write_limit_reached`; i suggerimenti di `conflict` e `unknown_outcome` sono propri di ogni
    strumento (RF-031e). *(Precisato dalla spec 15, 2026-12-02.)* Un rifiuto `400` di
    Interacta con `validationErrors` riporta, per le prime cinque voci, solo il codice
    (`REQUIRED_FIELD`…) e il campo (`customFieldId`, altrimenti `field`), così il modello sa
    cosa correggere; mai valori, `defaultMessage`, `args` o il resto del body. *(Precisato dalla
    spec 17, 2026-12-05.)*
  - RF-027e. Funzione pubblica di libreria `pynteracta.mcp_server.serve()` che avvia il server
    su stdio con profilo e abilitazione delle scritture. *(Spec 11, 2026-11-28.)* Accetta anche
    il trasporto (`transport="http"`) e le impostazioni del server di rete, e senza argomenti
    nuovi si comporta come prima; `bridge()` e `bridge_logout()` sono le funzioni pubbliche del
    ponte (RF-029). *(Precisato dalla spec 14, 2026-12-01.)* `serve()` e `build_server()`
    accettano anche gruppi, allowlist, tetto e prova (`enable_writes`, `write_communities`,
    `max_writes`, `dry_run_writes`), con la stessa validazione delle opzioni; senza si
    comportano come prima. *(Precisato dalla spec 15, 2026-12-02.)*

Server MCP di rete e ampliamento degli strumenti, decisi con
[ADR 0003](adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md): RF-028 e RF-029
realizzati dalla [spec 14](14-mcp-rete/spec.md) (2026-12-01), RF-030 ritirato da
[ADR 0005](adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md), RF-031 realizzato dalla
[spec 15](15-mcp-scritture-gruppi/spec.md) (2026-12-02);
ogni spec che li realizza ne precisa i dettagli e aggiunge i sottorequisiti.

- RF-028. Server MCP di rete: lo stesso server parla anche HTTP, accanto a stdio, con gli
  stessi strumenti; il trasporto di rete sta nell'extra `pynteracta[mcp]`, come stdio, che
  resta il predefinito (precisato da ADR 0004). Sta nella rete interna
  dell'ente, dietro TLS. L'identità è solo personale e arriva dalla richiesta: il server fa da
  resource server OAuth, inoltra il login a Google con un client OAuth "Web" dell'ente, scambia
  il token Google della persona con Interacta e agisce con i suoi permessi. Ogni persona ha il
  proprio client Interacta e la propria cache del token, in memoria; il token di una persona
  non serve mai la richiesta di un'altra. Un profilo con service account è rifiutato
  all'avvio. Il server non apre mai il browser. *(ADR 0003, 2026-11-29; realizzato dalla
  spec 14, 2026-12-01, in sola lettura: le scritture in rete arrivano con RF-031.)* Il server
  di rete accetta i gruppi di scrittura accesi da chi lo gestisce (RF-031a). *(Precisato dalla
  spec 15, 2026-12-02.)*
  - RF-028a. Avvio: `pynteracta mcp serve --transport http`, stdio predefinito; impostazioni
    con precedenza opzione > variabile `PYNTERACTA_MCP_*` > tabella `[mcp_server]` di
    `config.toml` > predefinito; segreti (client secret, chiave del server, chiave TLS) solo da
    file riservati. Rifiuti all'avvio con codice `2` e il motivo sullo standard error: service
    account, `--enable-task-writes`, `audit_log_bodies` o `audit_log_raw`, URL pubblico non
    `https` fuori da loopback, impostazioni o file mancanti o illeggibili, permessi larghi,
    chiave del server sotto 32 byte, TLS incompleto o certificato mancante, numeri non validi
    (booleani, decimali dove serve un intero, `nan`, `inf`), chiavi sconosciute in
    `[mcp_server]`. Avvio senza rete e
    senza browser. All'arresto le connessioni ancora aperte, compresi gli stream dei client, si
    chiudono entro 5 secondi. *(Spec 14, 2026-12-01.)* Il rifiuto di `--enable-task-writes`
    cade; impostazioni nuove `enable_writes`, `write_communities`, `max_writes` e
    `dry_run_writes`, con la stessa precedenza (elenchi con virgole nelle variabili e liste TOML
    nel file); rifiuto all'avvio per valori non validi e per `comments`, `posts` o `workflow`
    senza allowlist. *(Precisato dalla spec 15, 2026-12-02.)* Impostazione nuova
    `client_registration_ttl` (`--client-registration-ttl`,
    `PYNTERACTA_MCP_CLIENT_REGISTRATION_TTL`), in secondi, intero ≥ 1, predefinito `2592000`
    (30 giorni), con la stessa precedenza; un valore non valido fa uscire con codice `2`
    (RNF-014d). *(Precisato dalla spec 18, 2026-12-07.)* Il massimo è `315360000` (10 anni):
    oltre, la scadenza non si calcola più e il server non parte; sotto le due ore il server
    parte con l'avviso `mcp.client_registration_ttl_short`, perché la registrazione di un
    client in uso scadrebbe tra un rinnovo di token e l'altro. *(Precisato dalla revisione del
    codice della spec 18, 2026-12-07, branch `bugfix_mcp_difese_revisione`.)*
  - RF-028b. TLS terminato dal server con certificato (catena completa) e chiave, oppure da un
    reverse proxy davanti, che inoltra l'header `Host`: il server accetta solo richieste per
    l'host del proprio URL pubblico. *(Spec 14, 2026-12-01.)*
  - RF-028c. Login: proxy OAuth verso Google con il client "Web", scope `openid` ed `email`;
    registrazione solo di client con redirect su loopback e del documento di metadati di
    Claude Code; pagina di consenso alla prima autorizzazione di ogni client, poi ricordata;
    nessun filtro d'accesso oltre all'app "Internal". La verifica del token presso Google è
    ricordata per al più 5 minuti, mai oltre la scadenza del token: un accesso revocato su
    Google smette di funzionare entro quel tempo. Se Google non risponde alla verifica (timeout,
    errore di rete, `5xx`) la richiesta riceve `503` con `Retry-After`, non `401`, così il
    client non rifà il login; un token rifiutato da Google resta `401`. Lo stesso al rinnovo dei
    token di un client (`POST /token`): `503` con l'errore `temporarily_unavailable`, e il
    refresh token resta valido. Le chiamate a Google rispettano i proxy dell'ambiente
    (`HTTPS_PROXY`). *(Spec 14, 2026-12-01; cache e `503` dalle prove sul campo, rinnovo e proxy
    dalla revisione del codice.)*
  - RF-028d. Sessioni per persona in memoria (client Interacta e cache del token), chiamate una
    alla volta per persona e in parallelo tra persone fuori dal ciclo degli eventi, con le
    chiamate in attesa di una persona che non occupano i thread del server; chiusura
    per inattività (predefinito 1 h) e oltre un tetto (predefinito 200, la meno recente); la
    chiusura non toglie il login. *(Spec 14, 2026-12-01.)*
  - RF-028e. Limite di frequenza per persona sulle chiamate agli strumenti (predefinito 60 al
    minuto), con errore `rate_limited`; il server non ritenta. *(Spec 14, 2026-12-01.)*
  - RF-028f. Strumenti in rete: i 12 di lettura, identici a stdio; `get_current_identity` con
    l'origine `server_login` e senza nome di profilo; errori di autenticazione con l'invito a
    rifare il login dal client. *(Spec 14, 2026-12-01.)* Gli strumenti in rete sono quelli di
    stdio per la stessa combinazione di gruppi, con gli stessi risultati ed errori; le
    istruzioni del server cambiano solo nella frase sull'identità. *(Precisato dalla spec 15,
    2026-12-02.)*
  - RF-028g. `GET /health` senza autenticazione, risposta `{"status": "ok"}` e nient'altro,
    senza richieste a Google o Interacta. *(Spec 14, 2026-12-01.)*
- RF-029. Ponte MCP locale: `pynteracta mcp bridge` è un processo stdio che inoltra al server
  di rete per i client che avviano solo processi locali (Claude Desktop). Fa il login nel
  browser della persona e conserva i propri token nel portachiavi della postazione (RNF-012).
  È l'unico componente MCP che può aprire il browser. *(ADR 0003, 2026-11-29; realizzato dalla
  spec 14, 2026-12-01.)* Per Claude Desktop il ponte è necessario: il connettore personalizzato
  non raggiunge un nome della rete interna (prova del 2026-12-01).
  - RF-029a. `pynteracta mcp bridge --url URL [--login-timeout]`: token nel portachiavi in voci
    legate all'URL del server, divise in parti di al più 1000 caratteri con un indice (entro il
    limite di 2560 byte per voce di Gestione credenziali di Windows); un solo login per più
    ponti avviati insieme (lock su file per URL); con più ponti vivi, alla scadenza un ponte
    rilegge i token dal portachiavi e rinnova uno alla volta con gli altri, perché il server
    ruota il refresh token a ogni rinnovo; nuovo login nel browser se il rinnovo è rifiutato;
    `--logout` elimina indice e parti senza rete. *(Spec 14, 2026-12-01.)*
  - RF-029b. Errori del ponte: portachiavi assente o in chiaro → codice `2` prima del
    protocollo; server irraggiungibile, login annullato o scaduto, server che non può verificare
    il login presso Google → errore leggibile dal client; rinnovo a cui il server risponde
    `5xx` → errore leggibile che dice di riprovare, token conservati, nessun browser; una
    scrittura rifiutata dal portachiavi → avviso sullo standard error, token solo in memoria.
    *(Spec 14, 2026-12-01.)*
- RF-030. *Ritirato.* Ricerca di utenti e gruppi via MCP. *(ADR 0003, 2026-11-29; ritirato
  da [ADR 0005](adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md), 2026-12-01: per un
  utente ordinario `admin/data/users` e `admin/data/groups` rispondono `200` senza elementi, e
  i membri di un gruppo, leggibili da chiunque ne conosca l'id, permetterebbero di ricostruire
  l'anagrafica.)* Il server MCP non cerca né elenca utenti, gruppi o membri dei gruppi; il
  modello prende l'id di una persona da quelle che gli strumenti di lettura già restituiscono
  (autore del post, commenti, storia, assegnatari e osservatori dei task) o lo chiede a chi
  lo usa, come dicono le descrizioni delle scritture (RF-031). Il numero non si riusa.
- RF-031. Scritture via MCP a gruppi: ai task si aggiungono commenti, post (creazione e
  modifica dei post custom) e workflow (transizioni). Ogni gruppo è registrato solo se acceso
  in modo esplicito all'avvio: su stdio da chi avvia il server, in rete da chi lo gestisce; il
  primo rilascio in rete è di sola lettura. Le scritture oltre i task hanno difese sul server,
  indipendenti dal client: allowlist di community, tetto per sessione, modalità di prova che
  restituisce la richiesta senza inviarla, validazione dei campi custom contro la definizione
  dei post. Valgono RF-025 e RNF-009. Mai via MCP senza un nuovo ADR: eliminazione dei post,
  marcatura per cancellazione, scritture dell'area admin. *(ADR 0003, 2026-11-29; realizzato
  dalla spec 15, 2026-12-02, su stdio e in rete.)* Il tetto vale per tutti i gruppi, task
  compresi. *(Precisato da
  [ADR 0008](adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md), 2026-12-07;
  realizzato dalla spec 18, 2026-12-07.)*
  - RF-031a. Accensione: gruppi `tasks`, `comments`, `posts`, `workflow` con `--enable-writes`
    (elenco con virgole, opzione ripetibile), `--enable-task-writes` alias di `tasks`; su stdio
    solo da riga di comando o argomenti di `serve()` e `build_server()`; in rete con opzione >
    `PYNTERACTA_MCP_*` > `[mcp_server]`, validi per tutte le persone; `comments`, `posts` e
    `workflow` richiedono l'allowlist. Valori non validi → codice `2` con il nome
    dell'opzione. Solo i gruppi accesi sono registrati. *(Spec 15, 2026-12-02.)*
  - RF-031b. Difese sul server: allowlist di community per id (`--write-communities`), che se
    data vale anche per i task, controllata rileggendo il post prima di ogni scrittura; tetto
    (`--max-writes`, predefinito 20) sulle scritture partite dei gruppi diversi da `tasks`,
    anche se finiscono in conflitto o in esito sconosciuto, per processo su stdio e per persona
    in rete, azzerato dopo `session_idle_timeout` senza chiamate della persona e non dalla
    chiusura della sua sessione; modalità di prova (`--dry-run-writes`) su tutti i gruppi, con
    riletture vere, che restituisce metodo, percorso e corpo senza inviarli; validazione dei
    campi custom e di screen contro la definizione o lo screen prima dell'invio (campo
    sconosciuto, tipo, voce, obbligatori salvo le bozze), senza ripetere il valore; nessuna
    difesa dipende dalla conferma del client. *(Spec 15, 2026-12-02.)* Il tetto conta le
    scritture partite di tutti i gruppi, `tasks` compreso, con un contatore unico; ha
    effetto anche con i soli task accesi; l'allowlist resta facoltativa con i soli task.
    *(Precisato da [ADR 0008](adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md),
    2026-12-07; realizzato dalla spec 18, 2026-12-07: le descrizioni di `create_task`,
    `edit_task` e `delete_task` nominano il limite.)* Un valore, anche `null`, per un campo
    custom `readonly` è rifiutato prima dell'invio, e un obbligatorio `readonly` vuoto non blocca
    la scrittura; gli screen del workflow non guardano `readonly`. *(Precisato dalla spec 23,
    2026-12-16.)*
  - RF-031c. Strumenti: `get_post_capabilities` sempre attivo; `add_comment`; `create_post`
    (titolo, descrizione, campi custom, bozza; visibilità, annuncio e stato iniziale quelli
    predefiniti di Interacta), `edit_post` come patch con rilettura e token del modello, che non
    pubblica mai una bozza, `get_post_for_edit`, `find_post_by_client_uid`;
    `execute_workflow_operation` sulle sole transizioni permesse, `edit_workflow_screen` come
    patch, `get_workflow_screen`. `client_uid` generato dal server per post e commenti. Una
    forma d'ingresso unica dei campi, quella restituita dalle letture per la modifica. *(Spec
    15, 2026-12-02.)* `edit_post` non rimanda i campi custom `readonly` riletti, e
    `get_post_for_edit` dice per ogni campo se lo è. *(Precisato dalla spec 23, 2026-12-16.)*
  - RF-031d. Testo in Markdown per descrizioni dei post, commenti e campi `DELTA_AREA`,
    convertito nel delta di Interacta per il sottoinsieme della spec 15 (paragrafi, a capo,
    grassetto, corsivo, link, elenchi su due livelli, titoli di primo e secondo livello,
    citazione, codice in linea), il resto come testo letterale; conversione inversa in lettura
    con `formatting_lost` quando si perde formattazione. *(Spec 15, 2026-12-02.)* I titoli, di
    qualunque livello, si scrivono come righe in grassetto e non come attributo `header`, che
    l'editor web di Interacta perde alla prima modifica; in lettura `header` dal primo al sesto
    livello torna come `#` … `######` senza `formatting_lost`. *(Precisato da
    [ADR 0007](adr/0007-titoli-markdown-delle-scritture-mcp-in-grassetto.md), 2026-12-05.)* Un
    titolo dentro una voce di elenco o una citazione resta nella voce o nella citazione; una
    riga di cui la lettura toglie il rientro iniziale dà `formatting_lost`. *(Precisato dalla
    spec 17, 2026-12-05.)* Un indirizzo nudo `http://`, `https://` o `www.` (con `https://`
    davanti) diventa un link, senza la punteggiatura finale; restano testo quelli in codice,
    immagini ed email. Un indirizzo letto come testo non dà `formatting_lost`. *(Precisato dalla
    spec 23, 2026-12-16.)* La punteggiatura finale comprende le virgolette tipografiche di chiusura
    e i puntini; `|` chiude l'indirizzo, e `,` o `;` attaccati a un altro indirizzo separano due
    link; un `_` seguito da punteggiatura può chiudere l'enfasi. *(Precisato dalla revisione della
    spec 23, 2026-12-16, branch `bugfix_indirizzi_link`.)* Un link scritto (`[testo](url)`, `<url>`,
    per riferimento) resta un link solo con schema `http`, `https` o `mailto`, o senza schema, e
    `www.` prende `https://`; con ogni altro schema, come `javascript:`, è testo letterale. In
    lettura un link già salvato con uno schema non ammesso torna intero, con `formatting_lost`.
    *(Precisato dalla spec 25, 2026-12-16.)*
  - RF-031e. Errori delle scritture a gruppi: `write_not_allowed`, `write_limit_reached`, mai
    esito sconosciuto; suggerimenti di `conflict` e `unknown_outcome` propri di ogni
    strumento, con il `client_uid` dove c'è. *(Spec 15, 2026-12-02.)*

## 4. Requisiti non funzionali

Confermato dal maintainer il 2026-10-13. Solo ciò che il codice o la configurazione mostrano.

- RNF-001. Redazione prima di log, audit log e hook, dentro il transport: gli header
  `Authorization`, `Proxy-Authorization` e quelli il cui nome contiene `token`, `secret`,
  `password` o `api-key` perdono l'intero valore; in `Cookie` e `Set-Cookie` ogni cookie perde il
  valore e conserva nome e attributi (un header cookie non analizzabile con certezza è redatto per
  intero); i JWT sono sostituiti ovunque; i campi `token|password|secret|privatekey|assertion|jwt`
  dei body sono sostituiti da `***REDACTED***`. *(Confermato dal maintainer il 2026-10-08;
  precisato dalla spec 01, che chiude P-01.)* Dalla spec 04 le chiavi sensibili dei body
  comprendono anche `signature` e `policy`, e negli URL i parametri di query il cui nome
  contiene `signature`, `token`, `secret`, `password` o `key` perdono il valore (nome e altri
  parametri restano), ovunque si applica la redazione. Dalla spec 07 i campi di concorrenza
  ottimistica `occToken`, `nextOccToken`, `screenOccToken`, `nextScreenOccToken` (e le grafie
  snake_case) non sono segreti e passano in chiaro nei body redatti, per nome esatto e senza
  distinzione di maiuscole; ogni altra chiave che contiene `token` resta redatta (RNF-001b).
  Con ADR 0002 la redazione copre anche i segreti del login Google, sulle chiamate agli
  endpoint di Google come su quelle a Interacta: refresh token, authorization code,
  verificatore PKCE, id token e client secret non compaiono in log, audit log, hook né
  messaggi di eccezione (realizzato dalla spec 10). Con ADR 0003 (realizzato dalla spec 14)
  copre anche il server MCP di rete e il ponte: i bearer token MCP non compaiono nei log, e il log di
  accesso del server non registra la query delle richieste, che porta authorization code e
  `state` (RNF-014).
  - RNF-001c. Le chiamate agli endpoint di Google (token, userinfo, revoca) sono registrate in
    log, audit log e hook con metodo, URL e stato, mai con i corpi, neppure con
    `audit_log_bodies` e `audit_log_raw`. *(Spec 10, 2026-11-21.)*
  - RNF-001d. L'indirizzo di ritorno incollato nel login senza browser (RF-026j) non compare
    in log, audit log, hook, messaggi di eccezione né catena delle eccezioni. Il trasporto
    pubblico per gli endpoint di Google (RF-026h) applica RNF-001 e RNF-001c qualunque
    configurazione scelga chi chiama. *(Spec 19, 2026-12-09.)*
- RNF-002. Cache del token su file con permessi POSIX stretti (`0o600` file, `0o700` cartella),
  lettura rifiutata se più larghi; su Windows avviso una tantum e raccomandazione di
  `token_cache = "memory"`.
- RNF-003. Tipizzazione completa: `py.typed`, tipi verificati con ty e annotazioni obbligatorie
  verificate da ruff (`ANN`), con le regole di
  [ADR 0006](adr/0006-ty-al-posto-di-mypy.md), modelli pydantic v2 generati dal swagger pinnato
  (`datamodel-code-generator`) e façade a mano con `extra="ignore"` e `.raw` per la
  compatibilità in avanti. I tipi sono verificati sulla versione minima (3.12) in locale e su
  tutte le versioni supportate (3.12–3.15) in CI.
- RNF-004. Python ≥ 3.12, client sincrono (`httpx.Client`); nessun client asincrono.
- RNF-005. La libreria non configura il logging a import: `structlog.configure()` solo dentro
  `setup_default_logging()`, chiamata solo dalla CLI.
- RNF-006. Qualità misurata in CI: ruff (lint e formato), verifica dei tipi (RNF-003) e unit
  test su Python 3.12–3.15, con copertura ≥ 85 %, contract test contro il swagger, build della
  distribuzione e del sito.
  Il sito è bilingue, inglese alla radice e italiano sotto `/it/`; la sua build blocca link e
  ancore rotti e le pagine italiane che divergono da quelle inglesi (titoli e ancore, blocchi di
  codice, link), e lo costruisce Zensical con due build, una per lingua, con le regole di
  [ADR 0009](adr/0009-sito-della-documentazione-con-zensical.md). *(ADR 0009, 2026-12-14;
  realizzato dalla [spec 22](22-sito-zensical/spec.md): `scripts/docs_site.py`, con il
  confronto delle lingue anche come hook di pre-commit.)* Il sito usa la variante `modern`
  del tema, senza tab e con le pagine raggruppate in sezioni; l'URL di una pagina segue la sua
  sezione, e ogni indirizzo già pubblicato resta raggiungibile con un redirect, nelle due
  lingue. *(Precisato da [ADR 0010](adr/0010-variante-modern-e-sezioni-del-sito.md),
  2026-12-16; realizzato dalla [spec 24](24-sito-modern/spec.md).)*
- RNF-007. Licenza Apache-2.0 con intestazione SPDX su ogni sorgente; distribuzione su PyPI via
  trusted publishing (OIDC), senza token nel repository.
- RNF-008. Timeout configurabile (`timeout_seconds`, default 30 s); nessun retry automatico.
- RNF-009. Nessuna operazione ripetuta in automatico verso Interacta (ADR 0001, regola non
  negoziabile): una scrittura che fallisce in modo incerto (timeout, errore di rete) non si ritenta
  da sola, l'errore risale al chiamante con esito sconosciuto; un futuro retry/backoff vale solo
  per le letture. *(Confermato dal maintainer il 2026-10-08, spec 02.)*
- RNF-010. Le date-ora di scrittura (`expiration`, `scheduled_publication`, inizio e fine degli
  eventi) accettano solo `datetime` con fuso orario e arrivano al server come data-ora locale più
  nome IANA del fuso (offset fisso → UTC); la CLI interpreta i valori senza offset nel fuso
  `--timezone` (predefinito `Europe/Rome`). Eccezione: gli eventi tutto il giorno viaggiano come
  sole date senza fuso, l'unica forma che il server accetta. *(Spec 02, 2026-10-08; confermato
  dal maintainer per gli eventi il 2026-10-13, spec 08.)*
- RNF-011. Il contenuto dei file caricati non compare mai in log, audit log né hook, neppure con
  `audit_log_bodies`: la richiesta allo storage è registrata con URL e stato, senza corpo, e non
  porta il token Interacta. *(Spec 04, 2026-10-10.)*
- RNF-012. Segreti di lunga durata nel portachiavi di sistema (ADR 0002, regola non
  negoziabile; affianca RNF-002): il refresh token Google e il client secret OAuth stanno nel
  Portachiavi di macOS o nella Gestione credenziali di Windows, mai in `config.toml`, mai in
  un file in chiaro, mai nei log. Se il portachiavi non è disponibile (per esempio Linux senza
  sessione grafica) il login integrato fallisce con un messaggio chiaro, senza ripiegare su un
  file. Nessun id o segreto di client OAuth è distribuito con il codice. *(ADR 0002,
  2026-11-20; realizzato dalla spec 10, 2026-11-21.)* Vale per le postazioni: login
  integrato, server stdio e ponte (RF-029); i segreti del server di rete seguono RNF-014.
  *(Precisato da ADR 0003, 2026-11-29.)* Il ponte conserva nel portachiavi i token che il
  server gli emette e la propria registrazione, mai su file. *(Realizzato dalla spec 14,
  2026-12-01.)*
  - RNF-012a. Sono accettati i portachiavi di sistema (macOS, Windows e, senza supporto
    dichiarato, Secret Service e KWallet su Linux); sono rifiutati quelli assenti o che
    conservano in chiaro su file. La voce della sessione contiene refresh token, email
    dell'account Google e data del login. *(Spec 10, 2026-11-21.)*
  - RNF-012b. Il nome del servizio del portachiavi è scelto da chi chiama; servizi diversi
    non condividono voci. I portachiavi accettati (RNF-012a) e il divieto di ripiego su file
    valgono per ogni chiamante; `pynteracta` non offre custodia su file. Le voci di
    `pynteracta` restano nel servizio `pynteracta`, con i nomi di oggi. *(Spec 19,
    2026-12-09.)*
- RNF-013. Canale stdio riservato al protocollo (ADR 0002, regola non negoziabile): in modalità
  server MCP lo standard output porta solo messaggi MCP; log e diagnostica vanno sullo standard
  error. *(ADR 0002, 2026-11-20; realizzato dalla spec 11, 2026-11-28.)*
  - RNF-013a. Il comando e la funzione pubblica portano i log sullo standard error prima di
    qualunque riga; importare la libreria resta senza configurazione del logging (RNF-005). Il
    server forza nel proprio processo le impostazioni di FastMCP che toccherebbero lo standard
    output o la rete all'avvio (banner, controllo degli aggiornamenti, telemetria, logging
    proprio, file `.env`). *(Spec 11, 2026-11-28.)*
  - RNF-013b. La regola vale per il server su stdio e per il ponte (RF-029). Il server, su
    stdio o in rete, non apre mai il browser; lo apre solo il ponte, per il login della
    persona. *(ADR 0003, 2026-11-29; realizzato dalla spec 14, 2026-12-01.)*
- RNF-014. Segreti e log del server MCP di rete (ADR 0003, regola non negoziabile; affianca
  RNF-012): i refresh token Google delle persone e il client secret del client "Web" non
  stanno mai in chiaro su disco, mai nel repository né in `config.toml`, mai in un argomento
  di riga di comando, mai nei log. La spec del server di rete sceglie tra un archivio cifrato
  e la sola memoria e dice da dove arrivano il client secret e l'eventuale chiave di
  cifratura. Nei log: nessuna query nel log di accesso, bearer token redatti, audit log con i
  body (`audit_log_bodies`) vietato, persone indicate con un identificativo opaco e mai con
  nome o email. *(ADR 0003, 2026-11-29; realizzato dalla spec 14, 2026-12-01: archivio
  cifrato su file; client secret, chiave del server e chiave TLS solo da file riservati; in
  rete è rifiutato anche `audit_log_raw`, che toglierebbe la redazione.)*
  - RNF-014a. Archivio dello stato del server cifrato su file, in una cartella `0o700`; una
    sola chiave del server (almeno 32 byte, file `0o600`), da cui si derivano con etichette
    distinte la cifratura dell'archivio, la firma dei token emessi e l'identificativo opaco;
    mai derivata dal client secret. Una voce illeggibile vale come assente: la persona rifà il
    login. *(Spec 14, 2026-12-01.)*
  - RNF-014b. Log del server di rete: log di accesso di uvicorn spento, sostituito da una riga
    per richiesta (in JSON sotto systemd) con metodo, percorso senza query, stato, durata e
    identificativo opaco della persona, i primi 12 caratteri di un HMAC-SHA256 del `sub` di
    Google; i messaggi di FastMCP, dell'SDK MCP e di uvicorn al livello `WARNING` o sopra,
    senza tracce e redatti. *(Spec 14, 2026-12-01.)* Lo stesso vale per i messaggi di
    py-key-value (logger `key_value`), che nominerebbero i file dello stato. *(Precisato
    dalla spec 18, 2026-12-07.)*
  - RNF-014c. Traccia delle scritture del server MCP, su stdio e in rete: una riga di log
    `mcp.write` al livello `INFO` per ogni scrittura inviata (esito `ok`, `conflict`,
    `unknown_outcome`, `error` con la categoria), rifiutata dall'allowlist o dal tetto
    (`write_not_allowed`, `write_limit_reached`) o fatta in prova (`dry_run`), con strumento,
    gruppo, esito, id di community, post, task e commento noti e, in rete, l'identificativo
    opaco della persona, lo stesso della riga di accesso. I campi sono un elenco chiuso: mai
    titoli, testi, valori dei campi, nomi, email, id di utenti o gruppi, `sub`, token o corpi.
    Letture, errori sugli argomenti e rifiuti della validazione dei campi non lasciano righe.
    Non dipende dall'audit log. *(Spec 18, 2026-12-07.)* Un errore nello scrivere la riga non
    cambia l'esito dello strumento. *(Precisato dalla revisione del codice della spec 18,
    2026-12-07.)* Una scrittura mai partita perché il rinnovo del token che la precede è
    fallito non lascia righe; la categoria della riga è quella dell'errore dato al client,
    anche in rete. *(Precisato dalla revisione del codice della spec 18, 2026-12-08, branch
    `bugfix_mcp_difese_rilievi_minori`.)*
  - RNF-014d. Stato del server di rete limitato nel tempo: la registrazione di un client MCP
    scade dopo `client_registration_ttl` (predefinito 30 giorni) senza scambio o rinnovo di
    token riuscito, e ogni scambio o rinnovo rimanda la scadenza; un client con la
    registrazione scaduta si registra di nuovo e la persona rifà il login, e il ponte lo fa
    da sé. I file delle voci scadute sono cancellati all'avvio e poi ogni ora; un errore della
    pulizia non ferma il server e lascia un avviso con il solo tipo dell'errore. Al primo
    avvio le registrazioni salvate senza scadenza e leggibili la ricevono; quelle illeggibili
    restano come sono. *(Spec 18, 2026-12-07.)* La prima passata dell'avvio gira in
    background: il server risponde mentre è in corso. *(Precisato dalla revisione del codice
    della spec 18, 2026-12-08, branch `bugfix_mcp_difese_rilievi_minori`.)*
- RNF-015. Deprecazione prima della rimozione: una proprietà o un metodo pubblico della
  libreria che deve cambiare tipo o nome arriva con il nome nuovo accanto al vecchio; il
  vecchio continua a funzionare come prima ed emette un `DeprecationWarning` che indica il nome
  nuovo, con un messaggio che comincia con `pynteracta: ` e attribuito alla riga di chi chiama;
  la documentazione lo segnala; la rimozione passa da una spec, non prima della minore
  successiva al rilascio della deprecazione. La suite di test fallisce se il codice di
  pynteracta usa un proprio nome deprecato. *(Spec 21, 2026-12-14.)*

## 5. Integrazioni esterne

Confermato dal maintainer il 2026-10-10 (spec 03), per la parte dell'API `external_v2`; righe
"Google OAuth2" e "Portachiavi di sistema" riconfermate il 2026-11-21 (spec 10).

| Sistema | Uso | Come si collega |
|---|---|---|
| Interacta REST API `external_v2` | letture e scritture | HTTPS verso `{base_url}{base_path}/api/external/v{api_version}/`, header `Authorization: Bearer <token>` e `User-Agent: pynteracta/<versione>` |
| Interacta auth (`core/auth`) | ottenere l'access token | `create-access-token-by-service-account` con asserzione JWT RS512; `create-access-token-by-google-oauth2-access-token-credentials` con token Google |
| Google OAuth2 | identità personale | con il token statico lo procura l'utente fuori dalla libreria, che lo inoltra una sola volta per lo scambio; con il login integrato (ADR 0002, RF-026) la libreria chiama direttamente gli endpoint di autorizzazione (nel browser della persona, redirect su loopback), di token, userinfo (email dell'account) e revoca di Google, con il client OAuth "Desktop" dell'ente in un'app "Internal" del Workspace |
| Portachiavi di sistema | custodia del refresh token Google e del client secret (RNF-012), nel servizio `pynteracta` per le voci della libreria e in un servizio scelto da chi chiama per gli altri pacchetti (RNF-012b) | Portachiavi di macOS e Gestione credenziali di Windows, tramite `keyring` (extra `pynteracta[google]`); su Linux Secret Service e KWallet, senza supporto dichiarato; rifiutati i backend assenti o in chiaro su file |
| Client MCP | usa Interacta per conto della persona (ADR 0002, RF-027) | avvia `pynteracta mcp serve` in locale e parla MCP su stdio; oppure, con ADR 0003 (spec 14), si collega in HTTPS al server di rete nella rete interna (Claude Code) o avvia il ponte `pynteracta mcp bridge` su stdio (Claude Desktop: accetta solo connettori `https`, e il connettore personalizzato non raggiunge un nome interno, prova del 2026-12-01) |
| Google OAuth2, client "Web" (ADR 0003, RF-028, spec 14) | login delle persone sul server MCP di rete | il server inoltra il login a Google con un client OAuth "Web" dell'ente nell'app "Internal" del Workspace, con redirect HTTPS su un nome con dominio pubblico risolto dal DNS interno; il tenant accetta i token emessi da questo client (verificato il 2026-11-29, `bozze/prototipo-mcp-http/README.md`, e sul campo il 2026-12-01, `bozze/verifiche-spec-14.md`); il server verifica i token presso Google (`tokeninfo`, `userinfo`) e ricorda una verifica per 5 minuti |
| PyPI, GitHub Releases, GitHub Pages | distribuzione e documentazione | solo in CI, su tag `v*` e push su `main`; nessun uso a runtime |

## 6. Dati personali trattati

Confermato dal maintainer il 2026-10-13 (le voci sulle scritture erano già confermate spec per
spec); riconfermato il 2026-11-21 per il login Google integrato (spec 10) e il 2026-12-01 per
il ritiro della ricerca di utenti e gruppi (ADR 0005).

- **Dati letti dal tenant**: anagrafiche degli utenti Interacta (nome, cognome, email, id, stato,
  provider di login), contenuti di post, commenti, allegati e task, membri dei gruppi. La libreria
  li restituisce al chiamante e, nella CLI, li stampa o li esporta su file **scelti
  dall'operatore**; non li conserva.
- **Dati scritti su disco dalla libreria**: il token di accesso (cache su file, permessi stretti,
  cartella utente); il file di configurazione (URL del tenant, percorso della chiave, profili);
  l'audit log, solo se abilitato, che contiene URL, header redatti e, con `audit_log_bodies`, i
  body delle risposte e quindi i dati personali sopra elencati (eccezione documentata nelle
  Regole non negoziabili del `CLAUDE.md`); i token di concorrenza ottimistica vi compaiono in
  chiaro (RNF-001b). *(Confermato dal maintainer il 2026-10-12, spec 07, per la parte
  sull'audit log.)* Con il login Google integrato (ADR 0002, RF-026): il refresh token Google e
  il client secret, solo nel portachiavi di sistema (RNF-012), insieme all'email dell'account
  Google e alla data del login, che `auth status` mostra e che non compaiono mai nei log
  applicativi; l'id del client OAuth nel profilo. Il file JSON del client scaricato dalla
  console (`--google-client-file`) è letto una volta e non è copiato né modificato.
- **Dati passati al client MCP** (ADR 0002, RF-027): ciò che gli strumenti del server leggono
  dal tenant (contenuti di post, commenti e task, nomi ed email delle persone, metadati degli
  allegati) passa al client MCP e da lì al fornitore del modello. È un trattamento che la libreria non controlla,
  a carico di chi abilita il server; la guida al server lo dichiara. Con ADR 0003: il server di
  rete (RF-028, realizzato dalla spec 14) tratta i dati di più persone e custodisce i loro
  refresh token Google (RNF-014), e abilitarlo è una scelta dell'ente, non della singola
  persona, che richiede un parere sul trattamento dei dati; la guida del server lo dichiara. Le
  persone che arrivano al fornitore del modello sono solo quelle che compaiono nei contenuti
  letti: il server non cerca né elenca l'anagrafica (RF-030 ritirato, ADR 0005).
- **Dati scritti sul tenant per conto del modello** (RF-031, spec 15): con le scritture a
  gruppi accese, il server scrive sul tenant testo generato dal modello (commenti, titoli e
  descrizioni dei post, valori dei campi custom e di screen, task) con l'identità della persona
  (o del service account, su stdio), e Interacta lo notifica alle "Persone da notificare" del
  post, alle persone scritte nei campi che notificano e, con le note di screen che diventano
  commenti, a chi vede il post. Il server non conserva quei contenuti e non li logga: la
  traccia delle scritture (RNF-014c) porta solo strumento, esito e id tecnici; con
  l'audit log e `audit_log_bodies`, solo su stdio, i body delle risposte li contengono, come
  sopra. Accendere le scritture è una scelta di chi avvia il server, o in rete di chi lo
  gestisce; la guida dichiara notifiche e avvertenze.
- **Dati scritti sul tenant** (dalle spec di scrittura, ADR 0001): anagrafiche di utenti
  (compresi i dati di credenziale), appartenenze ai gruppi, contenuti di post, commenti, task e
  allegati forniti dal chiamante. La libreria li inoltra al tenant così come li riceve; non li
  conserva e non li logga (eccezione: audit log con `audit_log_bodies`, come sopra). *(Confermato
  dal maintainer il 2026-10-08, spec 02: titolo e descrizione dei task, id di assegnatari e
  watcher.)* Gli allegati caricati (spec 04) passano dalla libreria allo storage temporaneo del
  tenant così come il chiamante li fornisce, con nome e MIME; la libreria non li conserva né li
  logga, e i file temporanei scadono con la policy del tenant. *(Confermato dal maintainer il
  2026-10-10, spec 04.)* Il flag `downloadable` degli allegati dei post (spec 09) non è un dato
  personale. Le anagrafiche admin (spec 05): nome, cognome, email di contatto e
  privata, riferimento esterno, preferenze, info e impostazioni degli utenti; le credenziali
  (account Google e Microsoft, username custom, password impostata o generata, che la libreria
  redige in log, audit log, hook e messaggi di eccezione e mostra solo nell'output di
  `users create`); nome, email e membri dei gruppi. *(Confermato dal maintainer il 2026-10-10,
  spec 05.)* Cataloghi e voci (spec 06): nomi e label per lingua, external id e
  parent, dati non personali; il workspace: nome, traduzioni, descrizione, id di utenti, gruppi
  e ruoli aggiunti o tolti, e i file di copertina e logo, che passano dallo storage temporaneo
  come gli allegati. *(Confermato dal maintainer il 2026-10-12, spec 06.)* Post evento (spec 08): oltre ai
  contenuti dei post, date, fuso e luogo dell'evento, id di utenti e gruppi invitati, risposta
  di partecipazione e note dell'identità autenticata. *(Confermato dal maintainer il 2026-10-13,
  spec 08.)*
- **Chiave del service account**: letta dal percorso configurato, mai copiata altrove; la chiave
  privata non compare nei log.
- **Conservazione**: nessuna, oltre a cache del token (fino alla scadenza) e audit log (rotazione a
  `audit_log_max_bytes` × `audit_log_backups`), entrambi a carico di chi li abilita, e alla
  sessione Google nel portachiavi (refresh token, email dell'account e data del login fino al
  logout o alla revoca; client secret fino a `--forget-client-secret`; ADR 0002, spec 10).
  Server MCP di rete (spec 14): l'archivio cifrato dello stato (registrazioni dei client,
  refresh token Google delle persone, token emessi ai client, scelte di consenso) fino alla
  scadenza delle voci, al cambio della chiave del server o alla cancellazione della cartella
  dello stato; le sessioni per persona solo in memoria. Postazioni con il ponte: i token del
  ponte nel portachiavi fino a `mcp bridge --logout`.

## 7. Fuori ambito

Confermato dal maintainer il 2026-10-10 (spec 03), per la parte dei post; riconfermato il
2026-11-21 (spec 10) e il 2026-12-01 (ADR 0005).

- Client asincrono.
- Autenticazione Microsoft OAuth2 e username/password.
- Retry automatico con backoff sulle scritture (vedi RNF-009); sulle letture è solo rimandato.
- Risoluzione automatica dei conflitti di concorrenza (`occToken`): spetta al chiamante.
- Server MCP raggiungibile da internet (per claude.ai e mobile): il server di rete sta nella
  rete interna dell'ente (ADR 0003).
- Server MCP di rete con un service account: in rete l'identità è solo personale (ADR 0003).
- Gruppi di scrittura accesi per un insieme di persone nel server di rete: i gruppi valgono
  per tutte le persone che fanno il login; la restrizione è rimandata (spec 15).
- Via MCP, senza un nuovo ADR: eliminazione dei post, marcatura per cancellazione, scritture
  dell'area admin, elenchi completi di utenti e gruppi, ricerca di utenti e gruppi e membri
  dei gruppi (ADR 0005: si riapre solo se Interacta espone una ricerca di persone che
  risponde agli utenti ordinari). Post evento, osservatori, copia e
  upload di allegati via MCP richiedono una spec che citi ADR 0003.
- Un client OAuth (id o segreto) distribuito con il pacchetto: lo fornisce l'organizzazione.
- Versione 1.0 con semver stretto, finché la superficie di lettura non è completa e stabile.

## Storia del documento

- 2026-10-08: prima versione, ricostruita dal codice (v0.9.4, commit `f0398bc`).
- 2026-10-08: apertura della superficie di scrittura (§1, RF-021…RF-025, RNF-009, §6, §7), vedi
  [ADR 0001](adr/0001-apertura-della-superficie-di-scrittura.md).
- 2026-10-08: §1 e §2 confermati dal maintainer; §1 aggiunge gli usi da strumenti di vibe coding e
  come base di un server MCP non ufficiale.
- 2026-10-08: RNF-001 precisato dalla [spec 01](01-redazione-cookie-header/spec.md) (cookie e
  header redatti per nome); RF-017, RF-018 e RNF-001 confermati dal maintainer.
- 2026-10-08: [spec 02](02-task-write/spec.md) (scrittura dei task, 0.10.0): RF-022 precisato con
  la semantica del server; nuovi RF-022a, RF-015a, RF-025a, RF-025b, RNF-010; RF-022, RF-025,
  RNF-009 e la voce "Dati scritti sul tenant" di §6 confermati dal maintainer.
- 2026-10-10: [spec 03](03-post-write/spec.md) (scrittura dei post custom, commenti e workflow,
  0.11.0): nuovi RF-006a, RF-021a, RF-021b, RF-021c, RF-021d; RF-021, RF-006, §5 (con "letture e
  scritture") e §7 confermati dal maintainer.
- 2026-10-10: [spec 04](04-attachment-upload/spec.md) (upload degli allegati, 0.12.0): RF-024
  precisato con il meccanismo verificato sul tenant (form multipart firmato); nuovi RF-024a e
  RNF-011; RNF-001 precisato (firme e query sensibili); RF-021c aggiornato; RF-024 e la voce
  "Dati scritti sul tenant" di §6 confermati dal maintainer.
- 2026-10-10: [spec 05](05-admin-users-groups/spec.md) (anagrafiche admin, prima metà: utenti e
  gruppi, 0.13.0): RF-023 precisato con la semantica verificata sul tenant; nuovi RF-023a,
  RF-023b, RF-023c, RF-023d; RF-023, RF-005, RF-011, RF-013 e la voce "Dati scritti sul tenant"
  di §6 confermati dal maintainer.
- 2026-10-12: [spec 06](06-admin-catalogs-workspace/spec.md) (anagrafiche admin, seconda metà:
  cataloghi, voci e workspace, 0.13.0): RF-023 precisato con la semantica verificata sul tenant
  e con la versione della spec 05 corretta in 0.12.0; nuovi RF-023e e RF-023f; RF-023, RF-008,
  RF-013, RF-019 e la voce "Dati scritti sul tenant" di §6 confermati dal maintainer.
- 2026-10-13: [spec 08](08-event-post-write/spec.md) (scrittura dei post evento, 0.14.0): nuovi
  RF-021e e RF-021f con la semantica verificata sul tenant; RF-021 aggiornato (post evento
  realizzati); §1 con la superficie di scrittura dell'ADR 0001 completa; RNF-010 esteso alle date
  degli eventi; RF-021, RNF-010 e la voce "Dati scritti sul tenant" di §6 confermati dal
  maintainer per la parte degli eventi.
- 2026-10-13: §3, §4 e §6 confermati per intero dal maintainer a scritture completate; lo stato del
  documento passa da bozza a confermato e la versione di riferimento da 0.9.4 a 0.14.0 (branch
  `bugfix_docs_allineamento`, allineamento dei documenti di governo).
- 2026-10-13: [spec 09](09-swagger-align/spec.md) (allineamento allo swagger live, 0.15.0):
  swagger ripinnato e modelli rigenerati con ordine stabile delle definizioni; nuovi RF-006b,
  RF-007a e RF-024b con la semantica verificata sul tenant; RF-021c e §6 aggiornati per
  `downloadable`; §1 dice che tutti i 76 endpoint dello swagger pinnato sono esposti.
- 2026-11-20: server MCP locale e login Google integrato, vedi
  [ADR 0002](adr/0002-server-mcp-locale-e-login-google-integrato.md): §1, §2 (nuovo attore, riga
  "Utente Google"), RF-002 (scope minimo `email`) e RF-003 precisati, nuovi RF-026 e RF-027,
  RNF-001 esteso, nuovi RNF-012 e RNF-013, §5, §6 e §7 (esce "ottenere un token Google per conto
  dell'utente"). RF-026, RF-027, RNF-012 e RNF-013 sono decisi e da realizzare.
- 2026-11-21: [spec 10](10-google-login/spec.md) (login Google integrato con rinnovo
  automatico): RF-026, RNF-012 e l'estensione di RNF-001 realizzati; nuovi RF-026a…RF-026g,
  RF-016a, RF-016b, RNF-012a e RNF-001c; §1 e §3 non dicono più il login "da realizzare"; §5
  con gli endpoint userinfo e revoca e i portachiavi accettati; §6 con l'email dell'account
  nel portachiavi e il file JSON del client; §2 (riga "Utente Google"), §5, §6 e §7
  riconfermati dal maintainer.
- 2026-11-28: [spec 11](11-mcp-server/spec.md) (server MCP locale su stdio): RF-027 e RNF-013
  realizzati; nuovi RF-027a…RF-027e, RNF-013a, RF-006c e RF-006d; RF-027 precisato (hashtag di
  community esclusi perché l'endpoint è sotto `admin/`; la conferma delle scritture dipende dal
  client), RF-012 e RF-026g precisati; §1 dice il server realizzato; §6 con le email tra i dati
  passati al client MCP.
- 2026-11-28: [spec 12](12-logout-cache-key/spec.md) (chiave di cache coerente al logout,
  branch `bugfix_logout_cache_key`): RF-026e precisato; nessun requisito nuovo.
- 2026-11-29: server MCP di rete e ampliamento degli strumenti, vedi
  [ADR 0003](adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md): §1, §2 (nuovo
  attore, riga del client MCP), RF-027 precisato, nuovi RF-028…RF-031, RNF-001 esteso, RNF-012
  precisato, nuovi RNF-013b e RNF-014, §5, §6 e §7 (escono il server remoto, le scritture
  oltre i task e la consultazione di utenti e gruppi; entrano il server esposto a internet e
  il service account in rete). RF-028…RF-031, RNF-013b e RNF-014 sono decisi e da realizzare.
- 2026-11-29: trasporto di rete nell'extra `mcp`, vedi
  [ADR 0004](adr/0004-trasporto-di-rete-nell-extra-mcp.md) (precisa la decisione 1 di ADR
  0003): RF-028 e RF-026g precisati; nessun extra distinto per il server di rete e il ponte.
- 2026-12-01: [spec 14](14-mcp-rete/spec.md) (server MCP di rete in sola lettura e ponte
  locale): RF-028, RF-029, RNF-013b, RNF-014 e RF-026g realizzati; nuovi RF-028a…RF-028g,
  RF-029a, RF-029b, RNF-014a e RNF-014b; RF-027, RF-027b, RF-027d, RF-027e, RNF-001 e RNF-012
  precisati; §1, §2, §5 e §6 dicono il server di rete realizzato. Dalle prove sul campo:
  verifica presso Google ricordata 5 minuti e `503` quando Google non risponde (RF-028c),
  arresto entro 5 secondi (RF-028a), voci del ponte divise in parti per Windows (RF-029a), ponte
  necessario per Claude Desktop (RF-029). RF-030 e RF-031 restano da realizzare.
- 2026-12-01: ricerca di utenti e gruppi via MCP ritirata, vedi
  [ADR 0005](adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md) (sostituisce la
  decisione 6 di ADR 0003; prove in `bozze/verifiche-adr-0005.md`): RF-030 ritirato; RF-027
  precisato; §1, §6 e §7 aggiornati (via MCP la ricerca di utenti e gruppi e i membri dei
  gruppi richiedono un nuovo ADR).
- 2026-12-02: [spec 15](15-mcp-scritture-gruppi/spec.md) (scritture via MCP a gruppi, su stdio
  e in rete): RF-031 realizzato; nuovi RF-031a…RF-031e; RF-027, RF-027b, RF-027c, RF-027d,
  RF-027e, RF-028, RF-028a e RF-028f precisati; §1 e §2 dicono le scritture a gruppi
  realizzate; §6 con i dati scritti sul tenant per conto del modello; §7 con la restrizione dei
  gruppi a un insieme di persone, rimandata.
- 2026-12-03: ty al posto di mypy come verificatore dei tipi, vedi
  [ADR 0006](adr/0006-ty-al-posto-di-mypy.md): RNF-003 e RNF-006 precisati (ty con le regole
  dell'ADR e annotazioni verificate da ruff `ANN`); la sostituzione è decisa e da realizzare.
- 2026-12-05: titoli Markdown delle scritture MCP in grassetto, vedi
  [ADR 0007](adr/0007-titoli-markdown-delle-scritture-mcp-in-grassetto.md) (prove sul tenant:
  l'editor web perde l'attributo `header`): RF-031d precisato.
- 2026-12-05: [spec 17](17-mcp-correzioni/spec.md) (correzioni del server MCP, nate fuori da
  una spec sui branch `bugfix_nome_persona`, `bugfix_delta_mcp`,
  `bugfix_errori_validazione_campi` e `bugfix_revisione_delta`): RF-027b precisato (nome delle
  persone da nome e cognome, forma dei post collegati), RF-021 e RF-021e precisati (stessa
  regola del nome nella CLI e negli invitati dei post evento), RF-027d precisato (errori di
  validazione con codice e campo), RF-031d precisato (titoli in elenchi e citazioni, `header`
  valido da 1 a 6, rientro tolto come formattazione persa). La decisione 2 di ADR 0007 è
  precisata con una nota. Nessun requisito nuovo.
- 2026-12-05: [spec 16](16-ty/spec.md) (ty al posto di mypy come verificatore dei tipi):
  RNF-003 precisato (la sostituzione è realizzata; tipi verificati su 3.12 in locale e su
  3.12–3.15 in CI), RNF-006 precisato (verifica dei tipi e unit test su 3.12–3.15). Nessun
  requisito nuovo.
- 2026-12-07: [ADR 0008](adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md) (le
  scritture dei task contano nel tetto del server MCP; precisa la decisione 8 di ADR 0003):
  RF-031 e RF-031b precisati. Da realizzare con la spec 18. Nessun requisito nuovo.
- 2026-12-07: [spec 18](18-mcp-difese/spec.md) (difese del server MCP: task nel tetto, traccia
  delle scritture nei log, scadenza delle registrazioni e pulizia dello stato del server di
  rete): RF-031 e RF-031b realizzati nella parte di ADR 0008; nuovi RNF-014c e RNF-014d;
  RF-027b, RF-028a e RNF-014b precisati; §1 e §6 nominano la traccia e la pulizia.
- 2026-12-09: [spec 19](19-login-google-riusabile/spec.md) (login Google riusabile da altri
  pacchetti): nuovi RF-026h…RF-026k, RNF-012b e RNF-001d; RF-026f precisato; §1 nomina il
  login riusabile; §5 precisa la riga "Portachiavi di sistema" (servizio scelto da chi
  chiama).
- 2026-12-13: [spec 20](20-workflow-definizione-post/spec.md) (workflow nella definizione dei
  post): nuovi RF-007b, RF-007c e RF-006e (correzione della convalida dei filtri sui campi delle
  schermate, promessa da RF-006); RF-027b precisato (`workflow_screen_fields` in
  `get_post_definition`).
- 2026-12-14: [spec 21](21-facciate-workflow-capabilities/spec.md) (facciate del workflow in
  capabilities e risultati): nuovi RF-021g e RNF-015 (politica di deprecazione, da RNF-N1
  della spec).
- 2026-12-14: sito della documentazione con Zensical, bilingue con due build, vedi
  [ADR 0009](adr/0009-sito-della-documentazione-con-zensical.md) (Material for MkDocs a fine
  vita il 2027-05-05; valutazione in `ROADMAP.md`): RNF-006 precisato (sito bilingue agli URL di
  oggi, build che blocca link, ancore e pagine italiane divergenti). Il passaggio è deciso e da
  realizzare con una spec. Nessun requisito nuovo.
- 2026-12-15: [spec 22](22-sito-zensical/spec.md) (sito della documentazione con Zensical):
  RNF-006 realizzato nella parte di ADR 0009. Le pagine italiane prendono l'ancora inglese
  anche sul titolo di livello 1. Nessun requisito nuovo.
- 2026-12-16: [spec 23](23-link-campi-sola-lettura/spec.md) (indirizzi nudi come link e campi di
  sola lettura): RF-021b, RF-027b, RF-031b, RF-031c e RF-031d precisati. Nessun requisito nuovo.
- 2026-12-16: variante `modern` e sezioni del sito della documentazione, vedi
  [ADR 0010](adr/0010-variante-modern-e-sezioni-del-sito.md) (precisa le decisioni 2 e 3 di
  ADR 0009): RNF-006 precisato. Da realizzare con una spec. Nessun requisito nuovo.
- 2026-12-16: [spec 24](24-sito-modern/spec.md) (sito con la variante `modern` e pagine in
  sezioni): RNF-006 realizzato nella parte di ADR 0010. Nessun requisito nuovo.
- 2026-12-16: revisione della spec 23 (branch `bugfix_indirizzi_link`): RF-031d precisato sulla
  fine degli indirizzi nudi. Nessun requisito nuovo.
- 2026-12-16: [spec 25](25-schemi-link/spec.md) (schemi ammessi nei link Markdown): RF-031d
  precisato. Nessun requisito nuovo.
- 2026-12-17: correzione di `config set` senza una spec (branch `bugfix_config_set_profilo`):
  nuovo RF-016c, il profilo su cui scrive senza `--profile`.
- 2026-12-17: profili incompleti senza una spec (branch `bugfix_profilo_incompleto`): nuovo
  RF-016d, errori di configurazione leggibili e limitati al profilo in uso.
