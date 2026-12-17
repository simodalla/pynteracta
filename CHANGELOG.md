# Changelog

All notable changes to this project will be documented in this file.
## [0.22.6] - 2026-12-17

### Documentation

- Aggiornamento del CHANGELOG per v0.22.5
- Numero delle ancore della CLI corretto in PROGRESS
- Release v0.22.6, riga di ROADMAP a shipped

### Fixes

- **cli**: Config set scrive nel profilo corrente
- Errori leggibili e senza valori per i profili incompleti

## [0.22.5] - 2026-12-16

### Documentation

- Aggiornamento del CHANGELOG per v0.22.4
- Pagina della CLI divisa in sezioni, con esempi e ricette
- Spec 25, schemi ammessi nei link Markdown
- Piano della spec 25, schemi ammessi nei link Markdown
- Task della spec 25, schemi ammessi nei link Markdown
- Schemi dei link nella guida del server MCP (25-T04)
- Esito della prova sul tenant (25-T05)
- Chiusura della spec 25, PRD e PROGRESS (25-T06)
- Verifica della spec 25, schemi ammessi nei link Markdown (M49)
- Release v0.22.5, riga di ROADMAP a shipped

### Fixes

- **mcp**: Solo http, https e mailto come schemi dei link Markdown (25-T01)
- **mcp**: Formatting_lost per i link salvati con uno schema non ammesso (25-T02)
- **mcp**: Schemi dei link nelle descrizioni degli strumenti (25-T03)

## [0.22.4] - 2026-12-16

### Documentation

- Aggiornamento del CHANGELOG per v0.22.3
- Nota sul controllo del sito pubblicato in PROGRESS e ROADMAP
- Release v0.22.4, riga di ROADMAP a shipped

### Fixes

- **mcp**: Fine degli indirizzi nudi con enfasi, virgolette e separatori
- **cli**: Posts copy senza avviso per i campi di sola lettura vuoti

## [0.22.3] - 2026-12-16

### Documentation

- Aggiornamento del CHANGELOG per v0.22.2
- Release v0.22.3, riga di ROADMAP a shipped

## [0.22.2] - 2026-12-16

### Build

- **docs**: Pagine del sito in sezioni, con redirect dai vecchi indirizzi (24-T02)
- **docs**: Variante modern e menu laterale richiudibile (24-T03)
- Minimo di mistune a 3.3 ed esito della prova di posts copy

### CI

- Deploy del sito in un job separato dalla build

### Chores

- Elenco degli indirizzi pubblicati del sito e riga 0.22.3 in ROADMAP (24-T01)
- Caratterizzazione di link Markdown e screen del workflow (23-T01)

### Documentation

- Aggiornamento del CHANGELOG per v0.22.1
- Skill release, hook sui messaggi saltato nel commit di versione
- ADR 0010, sito con la variante modern e pagine in sezioni
- Spec 23, sito con la variante modern e pagine in sezioni
- Piano 23, sito con la variante modern e pagine in sezioni
- Task 23, sito con la variante modern e pagine in sezioni
- Spec del sito rinumerata, 24 con M48 e 0.22.3
- Link del README al sito pubblicato (24-T04)
- Esito del controllo nel browser del sito modern (24-T05)
- Chiusura della spec 24, documenti e PRD sul sito modern (24-T06)
- Verifica della spec 24, sito con la variante modern (M48)
- PROGRESS, verifica del sito pubblicato con Zensical (M46)
- Spec 23, indirizzi nudi come link e campi di sola lettura
- Piano 23, indirizzi nudi come link e campi di sola lettura
- Task 23, indirizzi nudi come link e campi di sola lettura
- Indirizzi nudi e campi di sola lettura nel sito (23-T09)
- Esito delle prove sul tenant (23-T10)
- Chiusura della spec 23, PRD (23-T11)
- Verifica 23, indirizzi nudi come link e campi di sola lettura
- Release v0.22.2, riga di ROADMAP a shipped

### Fixes

- **mcp**: Indirizzi nudi come link nei testi Markdown (23-T02)
- **mcp**: Nessuna formattazione persa rileggendo un indirizzo nudo (23-T03)
- **mcp**: Descrizioni degli strumenti sugli indirizzi nudi (23-T04)
- **mcp**: Edit_post non rimanda i campi di sola lettura (23-T05)
- **mcp**: Campi di sola lettura indicati e rifiutati prima dell'invio (23-T06)
- **cli**: Posts edit non rimanda i campi di sola lettura (23-T07)
- **cli**: Posts copy senza i campi di sola lettura, con avviso (23-T08)

## [0.22.1] - 2026-12-15

### Build

- **docs**: Confronto delle lingue del sito, comando check (22-T02)
- **docs**: Sito costruito da Zensical in due lingue (22-T04)
- **docs**: Selettore di lingua e hreflang sulla pagina gemella (22-T05)
- **docs**: Anteprima locale delle due lingue, comando serve (22-T06)

### CI

- Sito costruito dal comando unico, confronto delle lingue in pre-commit (22-T07)

### Chores

- Caratterizzazione della build MkDocs del sito e riga 0.22.1 in ROADMAP (22-T01)
- Marker di 22-C05 sul test del selettore di lingua (22-T05)

### Documentation

- Aggiornamento del CHANGELOG per v0.22.0
- ROADMAP, piano di passaggio del sito da Material for MkDocs a Zensical
- ROADMAP, esito della valutazione di Zensical per il sito
- ADR 0009, sito della documentazione con Zensical, bilingue con due build
- Spec 22, sito della documentazione con Zensical
- Spec 22, ancora inglese sui titoli di livello 1 delle pagine italiane
- Piano 22, sito della documentazione con Zensical
- Task 22, sito della documentazione con Zensical
- Ancora inglese sul titolo delle pagine italiane (22-T03)
- Esito del controllo a vista e della prova dell'hook (22-T08)
- Chiusura della spec 22, documenti e PRD sul sito con Zensical (22-T09)
- Verifica 22, sito della documentazione con Zensical
- Release v0.22.1, riga di ROADMAP a shipped

## [0.22.0] - 2026-12-14

### Chores

- Caratterizzazione di workflow-execute e degli stati vuoti negli strumenti MCP (21-T01)
- Documentazione delle facciate del workflow (21-T08)

### Documentation

- Aggiornamento del CHANGELOG per v0.21.1
- Spec 21, facciate del workflow in capabilities e risultati
- Piano 21, facciate del workflow in capabilities e risultati
- Task 21, facciate del workflow in capabilities e risultati
- Correzione di spec, piano e task 21, elementi non oggetto saltati negli strumenti MCP
- Facciate del workflow nella documentazione e RNF-015 nel PRD (21-T07)
- Verifica 21, facciate del workflow in capabilities e risultati
- Release v0.22.0, riga di ROADMAP a shipped

### Features

- **models**: PostCapabilities.workflow_transitions con WorkflowTransition, workflow_permitted_operations deprecata (21-T03)
- **models**: WorkflowOperationResult.new_state e new_transitions con le facciate, new_current_state e new_permitted_operations deprecate (21-T04)
- **models**: Workflow_state di PostForEdit e WorkflowScreen con WorkflowState, current_workflow_state deprecata (21-T05)

### Fixes

- **mcp**: Transizioni dalle facciate del workflow, elementi non oggetto saltati (21-T06)

### Refactors

- **models**: Helper dei DeprecationWarning e filtro di pytest (21-T02)

## [0.21.1] - 2026-12-14

### Build

- Ty 1.4 e aggiornamento delle dipendenze

### Documentation

- Aggiornamento del CHANGELOG per v0.21.0
- Release v0.21.1, riga di ROADMAP a shipped

## [0.21.0] - 2026-12-13

### Chores

- Fixture del workflow e caratterizzazione della convalida dei filtri (20-T01)

### Documentation

- Aggiornamento del CHANGELOG per v0.20.1
- Sito della documentazione anche in italiano
- Percorso reale di config e token su Windows
- Spec 20, workflow nella definizione dei post
- Piano 20, workflow nella definizione dei post
- Task 20, workflow nella definizione dei post
- Workflow nella definizione dei post nel sito (20-T07)
- Chiusura della spec 20, PRD (20-T08)
- Verifica 20, workflow nella definizione dei post
- Release v0.21.0, riga di ROADMAP a shipped

### Features

- **models**: Facciate dei campi delle schermate, degli stati e delle transizioni del workflow (20-T02)
- **models**: Workflow tipizzato nella definizione dei post (20-T03)
- **cli**: Comando communities workflow (20-T05)
- **mcp**: Campi delle schermate del workflow in get_post_definition (20-T06)

### Fixes

- **posts**: La convalida dei filtri sulle schermate usa i campi delle schermate del workflow (20-T04)

## [0.20.1] - 2026-12-10

### Documentation

- Aggiornamento del CHANGELOG per v0.20.0
- PROGRESS, follow-up della M43 chiusi dal bugfix della catena delle eccezioni
- Release v0.20.1, riga di ROADMAP a shipped

### Fixes

- **auth**: Eccezioni senza catena verso httpx e portachiavi, porta di loopback convalidata

## [0.20.0] - 2026-12-09

### Chores

- Caratterizzazione del login Google di pynteracta (19-T01)
- Caratterizzazione delle opzioni di auth e dei nomi delle dipendenze (19-T02)
- Segreti ed email del login riusabile fuori da log, audit e hook (19-T10)

### Documentation

- Aggiornamento del CHANGELOG per v0.19.3
- Spec 19, login Google riusabile da altri pacchetti
- Piano della spec 19, login Google riusabile da altri pacchetti
- Task della spec 19, login Google riusabile da altri pacchetti
- Login Google riusabile da altri pacchetti (19-T13)
- Chiusura della spec 19, PRD e CLAUDE.md (19-T15)
- Prima verifica della spec 19, task T16 e T17 per le correzioni
- Correzioni della verifica alle pagine del login riusabile (19-T17)
- Verifica della spec 19, login Google riusabile da altri pacchetti
- Release v0.20.0, riga di ROADMAP a shipped

### Features

- **auth**: Portachiavi con il servizio di chi chiama (19-T03)
- **auth**: Scope come parametro dell'indirizzo di consenso (19-T04)
- **auth**: Suggerimenti di chi chiama e risposta del token endpoint (19-T05)
- **auth**: Lettura dell'indirizzo di ritorno incollato (19-T06)
- **auth**: Trasporto per gli endpoint di Google (19-T07)
- **auth**: Flusso generico di login Google (19-T08)
- **auth**: Sessione e client secret nel portachiavi di chi chiama (19-T09)
- **auth**: Interfaccia pubblica del login Google dichiarata e fotografata (19-T12)

### Fixes

- **auth**: Correzioni della verifica al login Google riusabile (19-T16)

### Refactors

- **auth**: Google_login si appoggia a google_session (19-T11)

## [0.19.3] - 2026-12-08

### Chores

- Caratterizzazione del ponte e dello stato del server di rete (18-T01)
- Contratti su fastmcp e py-key-value per lo stato del server di rete (18-T02)

### Documentation

- Aggiornamento del CHANGELOG per v0.19.2
- Skill release aggiornata dopo la 0.19.2
- ADR 0008, le scritture dei task contano nel tetto del server MCP
- Spec 18, difese del server MCP
- Piano della spec 18, difese del server MCP
- Task della spec 18, difese del server MCP
- Tetto esteso ai task, traccia delle scritture e scadenza delle registrazioni (18-T11)
- PRD e CLAUDE.md per le difese del server MCP (18-T12)
- Verifica della spec 18, difese del server MCP
- Release v0.19.3, riga di ROADMAP a shipped

### Fixes

- **mcp**: Le scritture dei task contano nel tetto di scritture (18-T03)
- **mcp**: Descrizioni dei task con il limite di scritture, tetto per persona in rete (18-T04)
- **mcp**: Fase di scrittura con strumento, gruppo e id e modulo della traccia (18-T05)
- **mcp**: Traccia delle scritture su stdio (18-T06)
- **mcp**: Traccia delle scritture in rete con l'identificativo opaco (18-T07)
- **mcp**: Scadenza delle registrazioni dei client del server di rete (18-T08)
- **mcp**: Pulizia delle voci scadute dello stato del server di rete (18-T09)
- **mcp**: Scadenza alle registrazioni dei client già salvate (18-T10)
- **mcp**: Limiti alla durata delle registrazioni e traccia che non altera l'esito
- **mcp**: Traccia delle sole scritture partite e avvio che non aspetta la pulizia

## [0.19.2] - 2026-12-07

### Build

- Ty nel gruppo dev e configurazione [tool.ty] (16-T02)
- Annotazioni obbligatorie con la regola ANN di ruff (16-T03)
- Ty al posto di mypy come controllo bloccante (16-T08)
- **deps**: Aggiornamento di httpx alla 0.29.0 e delle dipendenze di esecuzione (#43)
- **deploy**: Playbook Ansible del server MCP di rete
- **deploy**: Task dei segreti del ruolo Ansible esclusi per errore da git
- **deps**: Aggiornamento delle dipendenze e di setup-uv alla v10.4.2 (#44)

### CI

- Hook pre-commit e job della CI con ty in matrice (16-T09)

### Chores

- **deps-dev**: Aggiornamento di fastmcp, syrupy e datamodel-code-generator (#37)

### Documentation

- Aggiornamento del CHANGELOG per v0.19.1
- Ty al posto di mypy nelle guide per chi contribuisce (16-T10)
- Chiusura della spec 16, PRD e ROADMAP (16-T11)
- Verifica 16, ty al posto di mypy come verificatore dei tipi
- Run della CI verde nella verifica 16
- Release v0.19.2, riga di ROADMAP a shipped

### Refactors

- Generici annotati con i parametri al posto di type: ignore[type-arg] (16-T04)
- Annotazioni list non ambigue e contextmanager con Generator (16-T05)
- Tipi espliciti nei punti zittiti per mypy e nel listener di loopback (16-T06)
- Ritorni tipati al posto dei valori Any (16-T07)

## [0.19.1] - 2026-12-05

### Chores

- Caratterizzazione di --token-cache (16-T01)
- Test mancanti e marker della spec 16 (16-T04)

### Documentation

- Aggiornamento del CHANGELOG per v0.19.0
- ADR 0006, ty al posto di mypy come verificatore dei tipi
- Spec 16, ty al posto di mypy come verificatore dei tipi
- Piano 16, ty al posto di mypy come verificatore dei tipi
- Task 16, ty al posto di mypy come verificatore dei tipi
- ADR 0007, titoli Markdown delle scritture MCP in grassetto
- Spec 16, correzioni del server MCP del 2026-12-05
- Piano 16, correzioni del server MCP del 2026-12-05
- Task 16, correzioni del server MCP del 2026-12-05
- Chiusura della spec 16 (16-T05)
- Verifica 16, correzioni del server MCP del 2026-12-05
- Spec delle correzioni MCP rinumerata in 17, milestone M41
- Release v0.19.1, riga di ROADMAP a shipped

### Fixes

- **test**: Fuso orario fisso nel test di find_post_by_client_uid
- **mcp**: Nome delle persone da nome e cognome, non dalla caption
- **mcp**: Titoli in grassetto, righe vuote coerenti e post collegati ridotti
- **mcp**: Correzioni della revisione del delta e dei post collegati (16-T01)
- **mcp**: Errori di validazione di Interacta con codice e campo
- **mcp**: Header valido in lettura solo da 1 a 6 (16-T03)

## [0.19.0] - 2026-12-02

### Build

- **mcp**: Mistune e conversione del Markdown in delta (15-T04)

### Chores

- Caratterizzazione degli errori delle scritture dei task (15-T02)
- **mcp**: Scritture a gruppi, combinazioni e difese comuni (15-T17)

### Documentation

- Aggiornamento del CHANGELOG per v0.18.0
- Prompt della spec 15 riletto dopo la chiusura della spec 14
- ADR 0005, ricerca di utenti e gruppi via MCP ritirata
- Prompt della spec 15 (scritture a gruppi) riletto sul codice
- Spec 15, scritture del server MCP accese a gruppi
- Spec 15 precisata, tetto in rete per persona e client_uid senza community
- Piano 15, scritture del server MCP accese a gruppi
- Task 15, scritture del server MCP accese a gruppi
- Esiti delle verifiche sul campo della spec 15 (15-T01)
- Spec 15 precisata con gli esiti delle verifiche sul campo (15-T01)
- Guida alle scritture a gruppi del server MCP (15-T20)
- Chiusura della spec 15, PRD e CLAUDE.md (15-T21)
- Verifica 15, scritture del server MCP accese a gruppi
- **cli**: Posts edit conserva la programmazione di una bozza
- Release v0.19.0, riga di ROADMAP a shipped

### Features

- **mcp**: Conversione del delta in Markdown (15-T05)
- **mcp**: Politica delle scritture e tetto per sessione (15-T06)
- **mcp**: Errori delle scritture a gruppi (15-T07)
- **mcp**: Scritture accese a gruppi su stdio (15-T08)
- **cli**: Opzioni delle scritture a gruppi in mcp serve (15-T09)
- **mcp**: Identità, istruzioni e capacità del post (15-T10)
- **mcp**: Validazione dei campi custom e di screen (15-T11)
- **mcp**: Allowlist e prova per le scritture dei task (15-T12)
- **mcp**: Gruppo comments, add_comment (15-T13)
- **mcp**: Gruppo posts, creazione e ricerca per client_uid (15-T14)
- **mcp**: Gruppo posts, modifica come patch (15-T15)
- **mcp**: Gruppo workflow, transizioni e screen (15-T16)
- **mcp**: Impostazioni di rete delle scritture a gruppi (15-T18)
- **mcp**: Scritture a gruppi nel server di rete (15-T19)

### Fixes

- **mcp**: Correzioni della revisione su delta e opzioni delle scritture
- **mcp**: Allowlist dei task senza post e DELTA_AREA riletti
- **cli**: Posts edit su una bozza la lascia bozza

### Refactors

- Patch dei post in un modulo interno condiviso (15-T03)

## [0.18.0] - 2026-12-01

### Build

- Filelock nell'extra mcp e garanzie di fastmcp per il server di rete (14-T02)

### CI

- Matrice dei test e classifier estesi a Python 3.14 e 3.15

### Chores

- Caratterizzazione del server MCP su stdio e della configurazione (14-T01)
- Un solo login con due ponti in due processi (14-T17)

### Documentation

- Aggiornamento del CHANGELOG per v0.17.1
- Rimossa da PROGRESS la nota superata sulla verifica della spec 12
- Rimossa da PROGRESS la nota superata sulla release 0.17.0
- Rimossa da PROGRESS la nota superata sulla matrice Python
- Scartata la conferma imposta dal server MCP, follow-up di M37 chiusi
- ADR 0003, server MCP di rete e ampliamento degli strumenti
- Prompt delle spec 14, 15 e 16 per l'ADR 0003
- ADR 0004, trasporto di rete del server MCP nell'extra mcp
- Spec 14, server MCP di rete in sola lettura con il ponte
- Piano 14, server MCP di rete in sola lettura con il ponte
- Task 14, server MCP di rete in sola lettura con il ponte
- Guide del server MCP di rete e del ponte (14-T19)
- Scheda delle prove sul campo della spec 14 (14-T20)
- TLS terminato nel server per le prove della spec 14
- Precisazioni della spec 14 dopo le prove sul campo (T23, T24)
- Esiti delle prove sul campo della spec 14 (14-T20)
- Chiusura della spec 14, PRD e CLAUDE.md (14-T21)
- Precisazioni della spec 14 dopo la revisione del codice (T25, T26)
- Come ridurre il rischio di istruzioni nascoste nei contenuti dei post
- Verifica 14, server MCP di rete in sola lettura con il ponte
- Release v0.18.0, riga di ROADMAP a shipped

### Features

- **mcp**: Sessioni per persona del server di rete (14-T04)
- **mcp**: Identità ed errori del server secondo il trasporto (14-T05)
- **mcp**: Impostazioni e controlli d'avvio del server di rete (14-T06)
- **mcp**: Chiavi derivate e identificativo opaco del server di rete (14-T07)
- **mcp**: Server di rete con login Google tramite il proxy OAuth (14-T08)
- **mcp**: Identità della persona a ogni chiamata in rete (14-T09)
- **mcp**: Archivio cifrato e riavvio del server di rete (14-T10)
- **mcp**: Limite di frequenza per persona nel server di rete (14-T11)
- **mcp**: Log di accesso senza query e redazione dei log del server di rete (14-T12)
- **mcp**: Avvio del server di rete con uvicorn e TLS (14-T13)
- **cli**: Opzioni di rete di mcp serve (14-T14)
- **mcp**: Token del ponte nel portachiavi e logout (14-T15)
- **mcp**: Ponte stdio verso il server di rete (14-T16)
- **cli**: Comando mcp bridge (14-T18)

### Fixes

- **mcp**: Voce del portachiavi del ponte entro il limite di Windows (14-T22)
- **mcp**: Verifica presso Google con cache e 503 quando Google non risponde (14-T23)
- **mcp**: Arresto del server di rete entro 5 secondi (14-T24)
- **mcp**: Il ponte rilegge i token e rinnova sotto lock (14-T25)
- **mcp**: Proxy dell'ambiente nella verifica e 503 al rinnovo (14-T26)
- **mcp**: Chiamate in attesa di una persona fuori dal pool di thread (14-T27)
- **mcp**: Cinque correzioni minori della revisione del codice (14-T28)
- **mcp**: Esito sconosciuto per una risposta illeggibile a una scrittura (14-T29)
- **cli**: Auth logout non dichiara rimossa una sessione che il portachiavi non ha letto (14-T30)

### Refactors

- Sorgente del client del server MCP (14-T03)

## [0.17.1] - 2026-11-28

### Documentation

- Aggiornamento del CHANGELOG per v0.17.0
- Spec 13, messaggio sulla cache con revoca fallita
- Verifica 13, messaggio sulla cache con revoca fallita
- Release v0.17.1, riga di ROADMAP a shipped

### Fixes

- **cli**: Auth logout dice il vero sulla cache anche con revoca fallita (13-T01)

## [0.17.0] - 2026-11-28

### Build

- Dipendenza fastmcp nell'extra mcp e test sulle sue garanzie (11-T05)

### Chores

- Caratterizzazione dei filtri dei post e dei log su stderr (11-T01)
- **mcp**: Elenco delle letture, annotazioni ed errori in lettura (11-T11)
- **mcp**: Perimetro, concorrenza e log senza contenuti (11-T13)
- **mcp**: Stdout riservato al protocollo su sottoprocesso (11-T15)
- Conferma prima delle scritture MCP dei task nelle impostazioni del progetto (spec 11)

### Documentation

- Aggiornamento del CHANGELOG per v0.16.0
- Prompt della spec 11 rivisto dopo la chiusura della spec 10
- Verifica sul tenant degli hashtag con identità personale
- Spec 12, chiave di cache coerente al logout
- Spec 11, server MCP locale su stdio
- Piano 11, server MCP locale su stdio
- Task della spec 11, server MCP locale su stdio
- Guida e riferimento del server MCP (11-T16)
- Esito parziale della prova manuale del server MCP (11-T17)
- Conferma delle scritture MCP affidata al client, regola ask nella guida (spec 11)
- Passo 4 della prova manuale del server MCP riuscito con la regola ask (11-T17)
- Passo 5 della prova manuale del server MCP riuscito (11-T17)
- Prova manuale del server MCP riuscita in Claude Code e Claude Desktop (11-T17)
- Chiusura della spec 11, PRD, ADR e CLAUDE.md (11-T18)
- Verifica 11, server MCP locale su stdio
- Verifica 12, chiave di cache coerente al logout
- Release v0.17.0, riga di ROADMAP a shipped

### Features

- **posts**: Filtri dei post con task standard e transizioni da gestire (11-T02)
- **posts**: Hashtag del post nella façade (11-T03)
- **mcp**: Scheletro del server MCP con avvio senza rete e log su stderr (11-T06)
- **mcp**: Traduzione degli errori e lettura degli argomenti (11-T07)
- **mcp**: Strumenti dell'identità e delle community (11-T08)
- **mcp**: Ricerca, stream e dettaglio dei post (11-T09)
- **mcp**: Storia, commenti, allegati, voci di catalogo e dettaglio dei task (11-T10)
- **mcp**: Scritture dei task dietro --enable-task-writes (11-T12)
- **cli**: Comando mcp serve (11-T14)

### Fixes

- **auth**: Chiave di cache del logout scelta dal metodo di autenticazione (12-T01)
- **cli**: Auth logout dice se ha davvero eliminato un token (12-T02)

### Refactors

- Patch dei task in un modulo condiviso da CLI e server (11-T04)

## [0.16.0] - 2026-11-21

### Build

- **deps**: Aggiornamento delle dipendenze e degli hook di pre-commit
- **deps**: Aggiornamento delle dipendenze e degli hook di pre-commit
- **deps**: Aggiornamento delle dipendenze e degli hook di pre-commit

### Chores

- **deps-dev**: Aggiornamento di syrupy alla 7.0.2
- Caratterizzazione di login statico, logout e precedenza dei token (10-T01)
- I segreti del login Google non compaiono in log, audit e hook (10-T16)

### Documentation

- Aggiornamento del CHANGELOG per v0.15.0
- Aggiornamento del metodo spec-driven (sddpa 0.4.0)
- Aggiornamento del metodo spec-driven (sddpa 0.4.2)
- Bozza dell'ADR 0002 e prompt delle spec per server MCP e login Google
- Passaggi per le verifiche dell'ADR 0002 (client secret, scope, durata del token)
- Esiti delle verifiche dell'ADR 0002 e scope Google `email`
- ADR 0002: server MCP locale e login Google integrato
- Prompt delle spec 10 e 11 allineato all'ADR 0002 accettato
- Spec 10, login Google integrato con rinnovo automatico
- Revisione della spec 10, profilo corrente per i login ed email da userinfo
- Piano 10, login Google integrato con rinnovo automatico
- Task 10, login Google integrato con rinnovo automatico
- Revisione della spec 10, cache del token Google eliminata dal logout (10-C41, 10-T20)
- Login Google dal browser (10-T17)
- Revisione della spec 10, client Google dal file JSON della console (10-C42–10-C45, 10-T21)
- Revisione della spec 10, nota di auth logout senza nulla da revocare (10-C46, 10-T22)
- Esiti della prova reale su macOS e Windows (10-T18)
- Chiusura della spec 10, PRD e CLAUDE.md (10-T19)
- Verifica 10, login Google integrato con rinnovo automatico
- Release v0.16.0, riga di ROADMAP a shipped

### Features

- **config**: ConfigurationError e campo google_client_id (10-T02)
- **auth**: Login e client usano il profilo corrente (10-T04)
- **auth**: Extra google e accesso al portachiavi di sistema (10-T05)
- **transport**: Richieste esterne senza corpo in log, audit e hook (10-T06)
- **auth**: PKCE, indirizzo di consenso e listener su loopback (10-T07)
- **auth**: Chiamate a token, userinfo e revoca di Google (10-T08)
- **auth**: Rinnovo dell'access token Google dalla sessione salvata (10-T09)
- **auth**: Il client usa la sessione Google salvata (10-T10)
- **auth**: Login Google dal browser in libreria (10-T11)
- **auth**: Stato e logout della sessione Google in libreria (10-T12)
- **cli**: Auth login --google dal browser (10-T13)
- **cli**: Auth status (10-T14)
- **cli**: Auth logout elimina la sessione Google (10-T15)
- **cli**: Id e secret del client Google dal file JSON della console (10-T21)
- **cli**: Auth logout segnala quando non c'è nulla da revocare (10-T22)

### Fixes

- **logging**: Setup_default_logging non accumula più gli handler
- Il login su un profilo nuovo salva anche l'indirizzo del tenant
- **auth**: Il logout elimina la cache del token Google (10-T20)

### Refactors

- **config**: Scrittura del profilo in config.py (10-T03)

## [0.15.0] - 2026-10-13

### Chores

- Conteggio totale degli allegati richiesto esplicitamente nell'integration test
- **cli**: Caratterizzazione dei comandi delle community (09-T02)
- **integration**: View-post e allegato non scaricabile (09-T07)

### Documentation

- Aggiornamento del CHANGELOG per v0.14.0
- Allineamento dei documenti di governo a scritture complete
- Nota in PROGRESS per il conteggio totale degli allegati
- Follow-up su testing.md e cataloghi
- Spec 09, allineamento allo swagger live
- Piano 09, allineamento allo swagger live
- Task 09, allineamento allo swagger live
- Revisione della spec 09, ordine stabile delle definizioni nella rigenerazione
- Prova sul tenant della spec 09 (09-T08)
- Allineamento allo swagger live, pagine e PRD (09-T09)
- Verifica 09, allineamento allo swagger live
- Release v0.15.0, riga di ROADMAP a shipped

### Features

- **models**: Rigenerazione dei modelli dallo swagger live del tenant cert (09-T01)
- **communities**: Elenco delle community per capability di visualizzazione dei post (09-T03)
- **cli**: Communities list-by-view-post (09-T04)
- **posts**: Draft e publication_timestamp nel dettaglio del post (09-T05)
- **attachments**: Flag downloadable sugli allegati caricati (09-T06)

### Fixes

- **scripts**: A capo finale nello swagger pinnato (09-T01)
- **scripts**: Controlli sul download dello swagger prima di sovrascrivere il pinnato

## [0.14.0] - 2026-10-13

### Build

- **deps**: Aggiornamento del lock e di ruff nel hook pre-commit

### Chores

- **deps**: Bump the pre-commit group across 1 directory with 5 updates
- **deps**: Unione della PR #5 di Dependabot (hook pre-commit)
- Fixture e contract test dei DTO dei post evento (08-T02)
- Ciclo completo dei post evento sul tenant, opt-in (08-T15)
- Esito delle prove sul tenant e integration test adattato (08-T16)
- Marker 08-C25 sui test di parse_event_datetime, al posto del sostituito 08-C13 (08-T19)

### Documentation

- Aggiornamento del CHANGELOG per v0.13.1
- Lista dei cataloghi senza id vuota sul tenant
- Spec 08, scrittura dei post evento
- Piano 08, scrittura dei post evento
- Task 08, scrittura dei post evento
- Scrittura dei post evento nella libreria e nella CLI (08-T14)
- Revisione della spec 08 dopo la prova sul tenant, criteri 08-C25..31 e task T18, T19
- PRD e pagine aggiornate con l'esito delle prove sul tenant per la spec 08 (08-T17)
- Verifica 08, scrittura dei post evento
- Release v0.14.0, riga di ROADMAP a shipped

### Features

- **api**: Blocco data-ora degli eventi con fuso IANA; riga 0.14.0 in ROADMAP (08-T01)
- **posts**: Façade dei dati evento, delle letture propedeutiche e risposta di partecipazione (08-T04)
- **posts**: Letture propedeutiche e creazione dei post evento (08-T05)
- **posts**: Modifica e copia dei post evento con occToken (08-T06)
- **posts**: Risposta all'invito di un post evento (08-T07)
- **cli**: Lettura delle date degli eventi da data o data-ora (08-T08)
- **cli**: Letture propedeutiche dei post evento (08-T09)
- **cli**: Creazione dei post evento (08-T10)
- **cli**: Modifica e copia dei post evento a partire dal form letto (08-T11)
- **cli**: Risposta all'invito di un post evento (08-T12)
- **cli**: Copertina dei post evento caricata dallo storage (08-T13)

### Fixes

- Eventi tutto il giorno, date lette nel fuso dell'evento e note in delta (08-T18)
- **cli**: Eventi tutto il giorno e tabella delle scritture degli eventi (08-T19)

### Refactors

- **facade**: Helper di rivalidazione degli stub condivisi tra le façade (08-T03)

## [0.13.1] - 2026-10-12

### Documentation

- Aggiornamento del CHANGELOG per v0.13.0
- Spec 07, token di concorrenza in chiaro nei body redatti
- Piano 07, token di concorrenza in chiaro nei body redatti
- Task 07, token di concorrenza in chiaro nei body redatti
- Riga 0.13.1 in ROADMAP per la spec 07 (07-T01)
- Garanzie di redazione e PRD per i token di concorrenza (07-T03)
- Verifica 07, token di concorrenza in chiaro nei body redatti
- Release v0.13.1, riga di ROADMAP a shipped

### Fixes

- **audit**: OccToken e varianti in chiaro nei body redatti di audit log e hook (07-T02)

## [0.13.0] - 2026-10-12

### Chores

- Fixture e contract test dei DTO di scrittura di cataloghi, voci e workspace; riga 0.13.0 in ROADMAP (06-T01)
- Integration test opt-in dei cicli di scrittura di cataloghi e workspace (06-T13)
- Ciclo integration del workspace con rilettura del form, esito della prova sul tenant (06-T14)

### Documentation

- Aggiornamento del CHANGELOG per v0.12.0
- Nota di release in PROGRESS, M31 uscita nella 0.12.0 con M30
- Spec 06, anagrafiche admin: cataloghi, voci di catalogo e workspace
- Piano 06, anagrafiche admin: cataloghi, voci di catalogo e workspace
- Task 06, anagrafiche admin: cataloghi, voci di catalogo e workspace
- Revisione della spec 06 dopo la prova sul tenant, criterio 06-C23 e task T17
- Seconda revisione della spec 06, edit-workspace come patch (06-C24, task T18)
- Terza revisione della spec 06, rilettura dopo edit-workspace (06-C25, task T19)
- Scritture admin di cataloghi, voci e workspace in libreria e CLI (06-T15)
- PRD con RF-023 precisato, RF-023e e RF-023f (06-T16)
- Verifica 06, anagrafiche admin: cataloghi, voci di catalogo e workspace
- Release v0.13.0, riga di ROADMAP a shipped

### Features

- **admin-manage**: Occ_token sulle façade per-edit e parent_catalog_id del catalogo (06-T02)
- **catalogs**: Façade CatalogWriteResult, CatalogEntryWriteResult e CatalogDeletedResult; etag, voci, catalog_id e deleted su Catalog e CatalogEntry (06-T03)
- **catalogs**: Creazione, modifica e disabilitazione dei cataloghi su client.catalogs, alias get_for_edit e get_entry_for_edit (06-T04)
- **catalogs**: Creazione, modifica e disabilitazione delle voci di catalogo su client.catalogs (06-T05)
- **admin-manage**: Modifica del workspace con occToken nel path (06-T06)
- **cli**: Helper per mappe LANG=TESTO e coppie di id in cli/_write.py (06-T07)
- **cli**: Comandi catalogs create e create-entry con mappe LANG=TESTO (06-T08)
- **cli**: Catalogs edit ed edit-entry come patch con occToken letto o imposto (06-T09)
- **cli**: Cancellazione logica e ripristino di cataloghi e voci con conferma su delete (06-T10)
- **cli**: Admin-manage edit-workspace con i soli campi indicati e occToken letto o imposto (06-T11)
- **cli**: Copertina e logo del workspace da file con l'upload della spec 04 (06-T12)

### Fixes

- **admin-manage**: Le façade dei form scartano le lingue null (06-T17)
- **cli**: Admin-manage edit-workspace come patch sul form letto (06-T18)
- **cli**: Admin-manage edit-workspace mostra il form riletto dopo la modifica (06-T19)

## [0.12.0] - 2026-10-10

### Chores

- Fixture e contract test della risposta di upload-new-attachment; riga 0.12.0 in ROADMAP (04-T01)
- Caratterizzazione della redazione delle query e dei corpi non validi di posts create (04-T02)
- Integration test opt-in del ciclo upload, allegato, nuova versione, rimozione (04-T14)
- Fixture e contract test dei DTO di scrittura di utenti e gruppi; riga 0.13.0 in ROADMAP (05-T01)
- Redazione di password e generatedPassword in audit log e hook (05-T07)
- Integration test opt-in dei cicli di scrittura di gruppi e utenti (05-T14)

### Documentation

- Aggiornamento del CHANGELOG per v0.11.0
- Spec 04, upload degli allegati
- Piano 04, upload degli allegati
- Task 04, upload degli allegati
- Esito della prova sul tenant dell'upload degli allegati (04-T15)
- Upload degli allegati in libreria e CLI, redazione dei link firmati (04-T16)
- PRD con RF-024 precisato, RF-024a, RNF-001 e RNF-011 (04-T17)
- Verifica 04, upload degli allegati
- Spec 05, anagrafiche admin: utenti e gruppi
- Piano 05, anagrafiche admin: utenti e gruppi
- Task 05, anagrafiche admin: utenti e gruppi
- **spec**: Revisione della spec 05 dopo la prova sul tenant, criteri 05-C27..29 e task T18
- **spec**: Esito di T15, la prova dei cicli di scrittura sul tenant (05-T15)
- Scritture admin di utenti e gruppi in libreria e CLI (05-T16)
- PRD con RF-023 precisato, RF-023a, RF-023b, RF-023c e RF-023d (05-T17)
- Verifica 05, anagrafiche admin prima metà: utenti e gruppi (05)
- Release v0.12.0, riga di ROADMAP a shipped

### Features

- **transport**: POST multipart verso lo storage senza token né corpo nei log, UploadError (04-T05)
- **api**: Façade UploadTicket e UploadedAttachment, protocollo WriteInput nei corpi di scrittura (04-T06)
- **api**: Upload degli allegati in due passi su client.attachments (04-T07)
- **api**: UploadedAttachment accettato dalle scritture di post e task (04-T08)
- **cli**: Exit code 11 per gli upload falliti e helper per --attach (04-T09)
- **cli**: Comando attachments upload (04-T10)
- **cli**: --attach su posts create, comment, edit e copy (04-T11)
- **cli**: --attach su tasks create ed edit (04-T12)
- **cli**: Comando posts edit-attachments con upload, nuove versioni e rimozioni (04-T13)
- **users**: Occ_token sulle façade per-edit e façade UserWriteResult (05-T02)
- **groups**: Façade GroupSummary, GroupWriteResult e GroupMembersResult (05-T03)
- **users**: Creazione, modifica, eliminazione e credenziali degli utenti su client.users (05-T04)
- **groups**: Creazione, modifica ed eliminazione dei gruppi su client.groups (05-T05)
- **groups**: Modifica dei membri di uno o più gruppi, conflitto del 200 come ConcurrencyError (05-T06)
- **cli**: Comando users create con credenziali e password da stdin o generata (05-T09)
- **cli**: Users edit ed edit-credentials come patch con occToken letto o imposto (05-T10)
- **cli**: Users delete con conferma (05-T11)
- **cli**: Comandi groups create, edit (patch) e delete con conferma (05-T12)
- **cli**: Groups edit-members per un gruppo o in blocco da --json (05-T13)

### Fixes

- **logging**: Redazione delle firme negli URL e delle chiavi signature e policy (04-T03)
- **users**: GeneratedPassword stringa dal tenant normalizzata in lista, errore di forma senza valori (05-T15)
- **cli**: Users edit-credentials invia solo i blocchi indicati; GET 204 vuota è NotFoundError (05-T18)

### Refactors

- **transport**: Request scomposta in helper condivisi (04-T04)
- **cli**: Read_password e opzioni --json e --occ-token condivise in cli/_write.py (05-T08)

## [0.11.0] - 2026-10-10

### Chores

- Fixture e contract test dei DTO di scrittura dei post, dati di screen come valori qualsiasi (03-T02)
- Integration test opt-in del ciclo di scrittura dei post (03-T15)
- Campi custom obbligatori e dettaglio dell'errore nell'integration test dei post (03-T15)
- Dettaglio del server per ogni passo che fallisce nell'integration test dei post (03-T15)
- La copia dell'integration test rimanda i campi letti (03-T15)

### Documentation

- Aggiornamento del CHANGELOG per v0.10.0
- Home, README e quickstart aggiornati alla superficie di scrittura, senza numeri di versione
- Spec 03, scrittura dei post custom, commenti e workflow
- Piano 03, scrittura dei post custom, commenti e workflow
- Task 03, scrittura dei post custom, commenti e workflow
- Spec, piano e task 03 rivisti, dati di screen del workflow da rigenerare
- Scrittura dei post nelle pagine API e CLI, home e README, variabili per gli integration test (03-T14)
- Spec, piano e task 03 rivisti, riferimenti letti scritti come id
- Esito delle prove sul tenant per la spec 03 (03-T16)
- PRD e pagine aggiornate con l'esito delle prove sul tenant per la spec 03 (03-T17)
- Verifica 03, scrittura dei post custom, commenti e workflow
- Release v0.11.0, riga di ROADMAP a shipped

### Features

- **api**: PUT senza corpo di risposta vale come oggetto vuoto; riga 0.11.0 in ROADMAP (03-T01)
- **posts**: Façade per le risposte di scrittura, le letture propedeutiche, i commenti e il workflow (03-T03)
- **posts**: Capabilities di copia, allegati e operazioni di workflow permesse (03-T04)
- **posts**: Letture propedeutiche con occ_token e creazione di un post (03-T05)
- **posts**: Modifica, campi custom e copia di un post con occToken (03-T06)
- **posts**: Watcher, allegati, eliminazione, marcatura per la cancellazione e commenti (03-T07)
- **posts**: Lettura dello screen, transizioni e dati di screen del workflow (03-T08)
- **cli**: Comandi posts create, comment e get-for-create|edit|copy (03-T10)
- **cli**: Posts edit, edit-custom-data e copy come patch con occToken letto o imposto (03-T11)
- **cli**: Posts edit-watchers, delete e mark-erasable con conferma (03-T12)
- **cli**: Posts workflow-screen, workflow-execute e workflow-edit-screen (03-T13)
- **cli**: Le patch dei post rimandano i riferimenti letti come id (03-T18)

### Fixes

- **cli**: Posts delete e mark-erasable riportano l'id del post richiesto (03-T19)

### Refactors

- **cli**: Helper di scrittura condivisi in cli/_write.py e messaggio del 409 con il nome della risorsa (03-T09)

## [0.10.0] - 2026-10-09

### CI

- **deps**: Bump the github-actions group across 1 directory with 8 updates
- Pre-commit verde su tutti i file (ruamel.yaml nel hook mypy, file generati esclusi dai fixer)

### Chores

- Processore structlog e handler di file con cookie e header sensibili (01-T03)
- La pagina Audit Logging dichiara le garanzie di redazione (01-C11) (01-T04)
- Integration test opt-in del ciclo di scrittura dei task (02-T10)
- **api**: Caratterizzazione dei rami TypeError di ResourceClient (02-T01)
- **skills**: Rimozione di new-version e allineamento di release e WORKFLOW al metodo sddpa

### Documentation

- Adozione del metodo spec-driven (sddpa 0.3.0)
- ADR 0001: apertura della superficie di scrittura verso Interacta
- Conferma di scopo e attori del PRD, con gli usi vibe coding e server MCP
- Spec 01: redazione di cookie e header sensibili nei log e nei hook
- Piano 01: redazione di cookie e header sensibili nei log e nei hook
- Task 01: redazione di cookie e header sensibili nei log e nei hook
- Garanzie di redazione per cookie e header sensibili (01-T04)
- PRD, RNF-001 precisato dalla spec 01 e conferma di RF-017, RF-018, RNF-001 (01-T05)
- Verifica 01 con il problema di tracciabilità di 01-C11 e riapertura di T04
- Verifica 01: redazione di cookie e header sensibili nei log e nei hook
- Spec 02: scrittura dei task: creazione, modifica, eliminazione
- Piano 02: scrittura dei task: creazione, modifica, eliminazione
- Task 02: scrittura dei task: creazione, modifica, eliminazione
- Scrittura dei task nelle pagine API e CLI, exit code 9, variabile per gli integration test (02-T09)
- **spec**: Tasks edit come patch dopo l'esito di T11 (02-C17, 02-C18, T13)
- PRD e CLAUDE.md per la spec 02 (02-T12)
- Verifica 02 con il problema di copertura di api/_base.py e riapertura di T01
- Verifica 02: scrittura dei task, creazione, modifica, eliminazione
- Chiusura documentale della release 0.9.4 (ROADMAP, spec legacy, PROGRESS)
- Release v0.10.0, riga di ROADMAP a shipped

### Features

- **api**: Utilità per le scritture (scadenza con fuso, corpo camelCase, PUT e DELETE nel client base) (02-T01)
- **tasks**: Occ_token nella lettura e façade TaskWriteResult per le risposte di scrittura (02-T02)
- **tasks**: Creazione di un task su un post (create, create_raw) (02-T03)
- **tasks**: Modifica con occToken ed eliminazione di un task (edit, edit_raw, delete) (02-T04)
- **cli**: Exit code 9 per i conflitti, conferma delle operazioni distruttive e corpo da --json (02-T05)
- **cli**: Comando tasks create con flag e --json (02-T06)
- **cli**: Comando tasks edit con occToken letto o imposto (02-T07)
- **cli**: Comando tasks delete con conferma e --yes (02-T08)
- **cli**: Tasks edit conserva i campi non indicati rileggendo il task (02-T13)

### Fixes

- **security**: Redazione per nome degli header sensibili (01-T01)
- **security**: Redazione del valore dei cookie in Cookie e Set-Cookie (01-T02)
- **deps**: Aggiornamento del lock e PyJWT >= 2.15.0 per gli avvisi Dependabot

## [0.9.4] - 2026-09-12

### CI

- Publish releases to PyPI via trusted publishing

### Documentation

- Update CHANGELOG for v0.9.3
- Document the PyPI rewrite discontinuity and install path
- Update CHANGELOG for v0.9.4

## [0.9.3] - 2026-09-12

### Chores

- Release v0.9.3 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Update CHANGELOG for v0.9.2
- Add the v0.9.3 security-hardening spec and ROADMAP row
- Log M25 in PROGRESS.md

### Fixes

- **security**: Redact response bodies and headers inside the transport
- **security**: Scope the token-cache key to the tenant

## [0.9.2] - 2026-09-12

### CI

- Replace GitLab CI with GitHub Actions

### Chores

- Point repository URLs at GitHub
- Neutralise GITHUB_ACTIONS colour forcing in CLI tests
- **deps**: Upgrade all packages to latest compatible versions
- Release v0.9.2 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Update CHANGELOG for v0.9.1
- Align documentation with the move to GitHub
- Log M24 in PROGRESS.md

### Fixes

- **deps**: Upgrade cryptography and pydantic-settings for security advisories

## [0.9.1] - 2026-09-11

### Chores

- Add static consistency check for docs Python snippets
- Point repository URLs at the internal GitLab
- Release v0.9.1 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Update CHANGELOG for v0.9.0
- **spec**: Add v0.9.1 docs-alignment spec and ROADMAP row (M23)
- Align README and docs with the v0.9 API and CLI surface
- Log M23 in PROGRESS.md

### Fixes

- **cli**: Honour log_level from profile and environment

## [0.9.0] - 2026-09-11

### Chores

- Neutralise FORCE_COLOR/CLICOLOR_FORCE in unit tests
- Release v0.9.0 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Update CHANGELOG for v0.8.0
- Add v0.9.0 minor-enhancements spec and ROADMAP row (M22)
- **spec**: Promote features 2-13 into v0.9.0 deliverables, resolve Q-v0.9-1/2
- Add users filtering guide and expose guides/testing in MkDocs nav (M22 group D)
- Fix Python snippets to match the real API surface
- Log M22 in PROGRESS.md

### Features

- **cli**: Add --screen-field-filter to posts list (M22, v0.9.0 Feature 1)
- **cli**: Surface remaining list kwargs as flags (M22 group A)
- **cli**: Opt-in --validate, typed --filter tokens, EpochMs consistency (M22 group B)
- **cli**: --version, --count and --page-token on posts/users list (M22 group C)

### Fixes

- Accept epoch-ms given as a digit string in date filter kwargs

## [0.8.0] - 2026-06-11

### Chores

- Release v0.8.0 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Update CHANGELOG for v0.7.0
- Refactor AGENTS.md to reference CLAUDE.md, eliminate duplication

### Features

- Add curated filter & sort kwargs to users list (M21, v0.8.0)

### Fixes

- Respect --asc/--desc flag without --order-by in posts list

## [0.7.0] - 2026-06-08

### Chores

- Add /new-version and /release Claude Code skills
- Release v0.7.0 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Update CHANGELOG for v0.6.0
- Align /release skill to Option A (semantic-release-driven)
- Log M20 in PROGRESS.md

### Features

- Post filter & sort completeness (M20, v0.7.0)

### Fixes

- Always send complete communityPostFilters/communityAttachmentFilters baselines
- Render epoch-ms timestamps as datetime strings in table output

## [0.6.0] - 2026-06-08

### Documentation

- Regenerate CHANGELOG.md for v0.3.0–v0.5.0
- Make WORKFLOW.md version-agnostic process guide
- De-date development-workflow page, fix WORKFLOW.md link host
- Drop foundation-spec row from CLAUDE.md planning list
- Resolve Q-v0.6-2 — CLI command tree confirmed
- Freeze v0.6.0 spec + mark M19 shipped in ROADMAP

### Features

- Plan v0.6.0 — Admin manage edits (read forms)
- Admin manage edits read forms (M19, v0.6.0)

## [0.5.0] - 2026-06-05

### Chores

- Release v0.5.0 — flip ROADMAP to shipped, freeze spec header

### Features

- Add groups & hashtags read surface (M18, v0.5.0)

## [0.4.0] - 2026-06-05

### Chores

- Release v0.4.0 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Add v0.4 tasks spec (M17)

### Features

- Add tasks read surface (M17, v0.4.0)

## [0.3.0] - 2026-06-05

### Chores

- Release v0.3.0 — flip ROADMAP to shipped, freeze spec header

### Documentation

- Add v0.3 attachments spec (M16)

### Features

- Add attachments read surface (M16, v0.3.0)
- Release v0.3.0 — attachments read surface (M16)

### Fixes

- Allow null values in workflowScreenData for PostActivityHistoryEventDTO

## [0.2.0] - 2026-06-04

### Chores

- Release v0.2.0

### Documentation

- Restructure planning docs into ROADMAP + per-version specs

### Features

- Add seven posts data/* read endpoints (M15, v0.2.0)
- Merge M15 — posts read completeness (v0.2.0)

## [0.1.0] - 2026-06-04

### Chores

- Scaffold project (M0)
- Add AGENTS.md for Cursor agent guidance
- Release v0.1.0

### Documentation

- Apply targeted revisions to development plan
- Add integration test guide and update index
- Log Authorization-scheme regression bugfix in PROGRESS.md
- Merge PROGRESS.md update for Authorization-scheme bugfix

### Features

- Implement M1 — config, URL building, auth scaffolding
- Implement M2 — transport, error mapping, structured logging
- Implement M3 — model generation pipeline
- Implement M4 — service-account JWT auth and token cache
- Implement M5 — resource clients, pagination, and InteractaClient
- Implement M6 — CLI (auth/config/users/posts commands)
- Merge M5+M6 — resource clients, pagination, and CLI
- Implement M7 — docs, release tooling, and test hardening
- Merge M7 — docs, release tooling, and test hardening
- Implement config add-profile and remove-profile commands
- **auth**: Align JWT assertion with official Interacta docs (RS512, constant aud, Bearer)
- **dx**: Enforce branch discipline via CLAUDE.md + pre-edit hook
- Merge feature_fix_cli_docs — CLI doc fixes + branch discipline enforcement
- **docs**: Merge feature_integration_test_docs — integration test guide
- **auth**: Add Google OAuth2 device-flow authentication
- Merge feature_google_oauth2 — Google OAuth2 device-flow authentication
- Add CommunicationSettings API — communities + catalogs (M9)
- Merge feature_communication_settings — CommunicationSettings API (M9)
- Add audit logging — rotating JSON-lines API call log with redaction
- Merge feature_audit_logging — audit logging with redaction (M10)
- Use XDG config path on Linux and macOS
- Merge feature_xdg_config_path — XDG config path on Linux/macOS
- Merge bugfix_bearer_auth_scheme — default Authorization to Bearer
- Merge bugfix_integration_test_credentials — fix integration test fixtures
- Add --full and --fields per-command output options to all data-emitting commands
- Merge feature_full_fields_output — --full and --fields CLI output options
- Add --export / --export-format to all data-emitting CLI commands
- Merge feature_export_files — --export / --export-format CLI data export

### Fixes

- **docs**: Correct three CLI doc divergences from actual code
- Default Authorization scheme to Bearer in InteractaClient
- Correct integration test fixtures for auth and communities
- Expand ~ (tilde) in config file paths before validation
- Default token cache dir now follows XDG config location
- Merge bugfix_token_cache_xdg_dir — default token cache dir XDG
- Accept --output both globally and per data-emitting command
- Merge bugfix_output_placement — hybrid --output placement
- --fields no longer errors on null schema fields; --web-url honoured with --full/--fields
- Merge bugfix_fields_null_and_weburl — --fields null crash and --web-url+--full/--fields
- Patch customData/currentWorkflowScreenData to dict[str, Any] at codegen time
- Merge bugfix_custom_data_schema_types — dict[str, Any] for polymorph fields

### Style

- Ruff format config.py decorator line


