# 0003 – Server MCP di rete e ampliamento degli strumenti

Data: 2026-11-29
Stato: accettato

> Nota del 2026-11-29: per la parte sull'extra, la decisione 1 è precisata da
> [ADR 0004](0004-trasporto-di-rete-nell-extra-mcp.md): il trasporto di rete e il ponte stanno
> nell'extra `mcp`, perché con fastmcp 4.2.x un extra distinto non aggiungerebbe pacchetti.
>
> Nota del 2026-12-01: la decisione 6 (ricerca di utenti e gruppi) è sostituita da
> [ADR 0005](0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md): per un utente ordinario
> Interacta non trova né persone né gruppi, e RF-030 è ritirato.

## Contesto

[ADR 0002](0002-server-mcp-locale-e-login-google-integrato.md) ha portato nel pacchetto un
server MCP locale, su stdio, con letture curate e la scrittura dei task dietro un flag. Lo stesso
ADR ha rimandato o escluso tre cose che ora il maintainer vuole:

1. **Dare il server ai colleghi dell'ente.** Con stdio ogni collega deve installare Python e
   `pynteracta` e inserire nel proprio portachiavi il client secret OAuth dell'ente (RF-026).
   Distribuire quel segreto a decine di postazioni è il costo da evitare. L'ADR 0002 aveva
   rimandato il server remoto (HTTP) "a quando lo usano più persone", e il PRD §7 lo mette
   fuori ambito.
2. **Risolvere le persone per nome.** Oggi il modello non può trasformare "assegna a Mario" in
   un id utente: l'ADR 0002 (decisione 3) vieta gli elenchi di utenti e gruppi, e il PRD §7
   richiede un nuovo ADR per aprirli.
3. **Scrivere oltre i task.** Commentare, creare e modificare post, eseguire una transizione di
   workflow. L'ADR 0002 (decisione 4) espone solo i task; il PRD §7 chiede una spec che citi
   quell'ADR per allargare le scritture.

Vincoli emersi nella discussione del 2026-11-29:

- Il server gira nella **rete interna** dell'ente; non deve essere raggiungibile da internet.
- I colleghi usano **Claude Code e Claude Desktop**. Le protezioni non possono dipendere dal
  client: le conferme sono un'indicazione e non un obbligo (nota del 2026-11-28 all'ADR 0002:
  `delete_task` eseguito in modalità `auto` senza conferma), e i due client si comportano in
  modo diverso.
- Il server stdio di oggi **resta**: per il maintainer, per le prove, per chi vuole l'uso
  locale.
- Le regole non negoziabili sui segreti sono scritte per una postazione: "segreti di lunga
  durata solo nel portachiavi di sistema" non si applica a un server senza portachiavi, e "il
  canale stdio è riservato al protocollo" non dice nulla di un trasporto HTTP.

## Decisione

1. **Il server MCP parla anche HTTP, accanto a stdio.** Stesso pacchetto, stessi strumenti,
   stessa riduzione dei risultati e stessa traduzione degli errori; cambia solo da dove arriva
   l'identità. Il trasporto di rete è un extra opzionale distinto, così chi usa stdio non
   installa il server web. Il server di rete sta nella rete interna dell'ente, dietro TLS; non
   è pensato per essere esposto a internet.
2. **In rete l'identità è solo personale, una per richiesta.** Il server fa da resource server
   OAuth e inoltra il login a Google con un client OAuth "Web" dell'ente, nell'app "Internal"
   del Workspace. Riceve il token Google della persona, lo scambia con Interacta e agisce con
   i permessi di quella persona. Ogni persona ha il proprio client Interacta e la propria
   cache del token, in memoria: il token di una persona non serve mai la richiesta di
   un'altra. Un profilo con service account è **rifiutato all'avvio** in rete (su stdio resta
   accettato con avviso, come da ADR 0002).
3. **I segreti del server di rete hanno vincoli propri; la tecnica la sceglie la spec.** I
   refresh token Google delle persone e il client secret del client "Web" non stanno mai in
   chiaro su disco, mai nel repository né in `config.toml`, mai in un argomento di riga di
   comando, mai nei log. La spec del server di rete sceglie tra un archivio cifrato e la sola
   memoria, e dice da dove arrivano il client secret e l'eventuale chiave di cifratura. La
   regola del portachiavi resta invariata per le postazioni (stdio e ponte).
4. **Nei log del server di rete non entrano segreti né dati personali.** Il log di accesso
   non registra la query delle richieste (contiene authorization code e `state`); i bearer
   token MCP sono redatti come gli altri; l'audit log con i body (`audit_log_bodies`) è
   vietato in rete; le persone compaiono nei log applicativi con un identificativo opaco, mai
   con nome o email.
5. **Un ponte locale serve i client che avviano solo processi.** `pynteracta mcp bridge` è un
   processo stdio che inoltra al server di rete, fa il login nel browser della persona e
   conserva i propri token nel portachiavi della postazione. Il ponte è l'unico componente
   MCP che può aprire il browser: il server, stdio o di rete, non lo apre mai. Sul ponte lo
   standard output resta riservato al protocollo.
6. **Utenti e gruppi si cercano, non si elencano.** Il server espone strumenti di ricerca con
   una query minima, pagina piccola e pochi campi (id, nome, email), senza iterazione
   automatica, su stdio e in rete. I gruppi e i loro membri entrano solo se la prova sul
   tenant con un utente ordinario dà esito positivo. Nessun altro endpoint `admin/*` è
   esposto.
7. **Le scritture si accendono a gruppi.** Ai task si aggiungono tre gruppi: commenti, post
   (creazione e modifica dei post custom) e workflow (transizioni). Ogni gruppo è registrato
   solo se acceso in modo esplicito all'avvio; senza, il modello non vede quegli strumenti.
   Su stdio li accende chi avvia il server; in rete li accende chi gestisce il server, e il
   primo rilascio in rete è di **sola lettura**. Restano fuori dal server MCP, e richiedono
   un nuovo ADR, l'eliminazione dei post, la marcatura per cancellazione e le scritture
   dell'area admin. Post evento, osservatori, copia e upload di allegati non sono decisi qui:
   richiedono una spec che citi questo ADR.
8. **Le difese stanno sul server, non sul client.** Le scritture oltre i task hanno una
   allowlist di community, un tetto per sessione, una modalità di prova che restituisce la
   richiesta senza inviarla, e la validazione dei campi custom contro la definizione dei post
   prima dell'invio. Le conferme del client e l'elicitation MCP sono un di più. Le regole
   dell'ADR 0001 restano: nessun retry, un esito incerto torna come "esito sconosciuto, non
   ripetere", un `409` come conflitto senza rilettura.

## Alternative considerate

- **stdio per tutti i colleghi**: scartata come strada principale. Richiede Python su ogni
  postazione e il client secret dell'ente in ogni portachiavi; nessun punto unico per
  aggiornare strumenti e regole. Resta disponibile.
- **Server di rete con un service account condiviso**: scartata. Ogni collega agirebbe con i
  permessi dell'identità tecnica, più larghi dei propri: è il motivo per cui l'ADR 0002 ha
  scelto l'identità personale.
- **Server raggiungibile da internet (per claude.ai e mobile)**: scartata per ora. Allarga la
  superficie esposta senza un bisogno dichiarato; i due client in uso sono serviti dalla
  rete interna, direttamente o con il ponte.
- **HTTP solo su loopback, con il profilo locale**: scartata. Non dà nulla che stdio non dia
  già.
- **Scrivere a mano il flusso OAuth lato server**: scartata. Il provider Google di FastMCP
  (4.2.x, già dipendenza dell'extra `mcp`) fa da proxy verso Google e consegna allo strumento
  il token della persona: lo ha confermato il prototipo.
- **Ponte di terze parti (`mcp-remote`)**: scartata. Richiede Node sulla postazione ed è
  codice esterno che maneggia i token; il proxy di FastMCP fa lo stesso lavoro dentro lo
  stack già in uso.
- **Rimandare il ponte e servire solo Claude Code**: scartata dal maintainer il 2026-11-29.
- **Fissare ora l'archivio dei segreti del server**: scartata dal maintainer il 2026-11-29.
  La scelta dipende da dove gira il servizio; l'ADR fissa i vincoli, la spec la tecnica.
- **Scritture mai in rete**, oppure **subito come su stdio**: scartate dal maintainer il
  2026-11-29. Si parte in sola lettura e si accende un gruppo alla volta.
- **Elenchi completi di utenti e gruppi**: scartata. Porterebbe l'intera anagrafica dell'ente
  al fornitore del modello per risolvere un nome.
- **Utenti e gruppi solo su stdio**, oppure **in un ADR separato**: scartate dal maintainer il
  2026-11-29.
- **Esporre tutte le scritture della libreria**: scartata. Un post raggiunge molte più
  persone di un task (notifiche, menzioni), e un agente che legge contenuti non fidati con
  strumenti di scrittura resta il rischio principale (ADR 0002).
- **Pacchetto separato per il server di rete**: scartata, per la stessa ragione dell'ADR
  0002. Un extra opzionale tiene leggera l'installazione senza un secondo ciclo di rilascio.

## Conseguenze

- `specs/prd.md`:
  - §1: il server MCP ha due trasporti; le funzioni di questo ADR sono decise e da realizzare.
  - §2: nuovo attore (chi gestisce il server di rete); la riga del client MCP cita il server
    di rete e il ponte.
  - §3: RF-027 precisato (i limiti su trasporto, utenti e gruppi e scritture sono quelli del
    server realizzato dalla spec 11, superati da questo ADR); nuovi RF-028 (server di rete),
    RF-029 (ponte), RF-030 (ricerca di utenti e gruppi), RF-031 (scritture a gruppi), da
    realizzare.
  - §4: RNF-001 esteso a bearer token MCP e query del log di accesso; RNF-012 precisato (vale
    per le postazioni); RNF-013 precisato (vale per server stdio e ponte; il browser lo apre
    solo il ponte); nuovo RNF-014 (segreti e log del server di rete).
  - §5: nuova riga per il client OAuth "Web"; la riga del client MCP cita il trasporto di
    rete.
  - §6: il server di rete tratta i dati di più persone; nomi ed email dalla ricerca di utenti
    passano al fornitore del modello; in rete la scelta è dell'ente e non della singola
    persona.
  - §7: escono il server remoto, le scritture oltre i task e gli elenchi di utenti e gruppi;
    entrano il server esposto a internet, l'eliminazione dei post e l'area admin via MCP.
- `CLAUDE.md`, con questo ADR: la regola sui token nei log cita i bearer token MCP e la query
  del log di accesso; la regola del portachiavi dice che vale per le postazioni e rimanda ai
  vincoli del server di rete; la regola del canale stdio vale per server stdio e ponte, e
  dice chi può aprire il browser; l'introduzione cita le funzioni decise. Mappa dei moduli e
  "Stack" li aggiornano le spec, quando i moduli esistono.
- `ROADMAP.md`: una riga ⏳ per ogni spec, alla sua apertura.
- Codice: nessuna modifica con questo ADR. Nelle spec, `ServerContext` smette di avere un
  solo client: gli strumenti chiedono il client a una sorgente intercambiabile (profilo
  locale su stdio, persona della richiesta in rete) e restano identici nei due modi.
- Spec previste, in quest'ordine: server di rete in sola lettura con il ponte; ricerca di
  utenti e gruppi; scritture a gruppi. La rete viene prima delle scritture perché cambia il
  contesto su cui gli strumenti nuovi si appoggiano.
- Fuori dal progetto: un client OAuth "Web" nel progetto Google Cloud dell'ente; un nome
  host con dominio pubblico risolto dal DNS interno (Google non accetta redirect su IP
  privati né su nomi `.local`); un certificato TLS per quel nome; l'uscita dal server verso
  Google e verso il tenant; un parere sul trattamento dei dati, perché l'invio al fornitore
  del modello diventa una scelta dell'ente.
- `docs/` e `README.md`: la guida al server MCP si divide in uso locale, server di rete (per
  chi lo gestisce) e ponte (per i colleghi); home e README descrivono lo scope.
- Limiti da dichiarare: con l'archivio in sola memoria ogni riavvio obbliga tutti a rifare il
  login; il ponte chiede un'installazione sulla postazione, anche se minima; il server non
  può impedire al modello di seguire istruzioni lette in un post, può solo ridurre ciò che è
  in grado di fare.
- Diventa più facile: usare Interacta da Claude con i propri permessi senza installare e
  configurare nulla oltre al client; aggiornare strumenti e regole in un punto solo.
  Diventa più difficile: il progetto custodisce segreti di più persone su un server; ci sono
  due modelli di identità e due insiemi di regole da tenere allineati a ogni strumento nuovo;
  ogni strumento va provato nei due modi.

## Verifiche fatte prima di accettare

Eseguite il 2026-11-29 con un prototipo usa e getta su `localhost`; passaggi, esiti e
osservazioni sono in
[`../bozze/prototipo-mcp-http/README.md`](../bozze/prototipo-mcp-http/README.md).

1. **Il tenant accetta token Google emessi da un client "Web"**, diverso dal "Desktop"
   dell'ADR 0002: lo scambio restituisce l'utente Interacta della persona.
2. **Il provider Google di FastMCP consegna allo strumento il token Google della persona**,
   emesso per il client "Web", con gli scope `openid` ed `email`.
3. **Claude Code** aggiunge il server HTTP, completa il login nel browser e chiama gli
   strumenti.
4. **Claude Desktop** rifiuta i connettori personalizzati `http` ("L'URL deve iniziare con
   https://"); attraverso il ponte stdio fa il login e chiama gli strumenti.
5. **Il log di accesso del server web registra l'authorization code** nella query di
   `/auth/callback`: da qui la decisione 4.

Da verificare nelle spec, perché il prototipo non le copre: il rinnovo dopo la scadenza
dell'ora (token Google e nuovo scambio con Interacta); due persone collegate insieme; il
connettore `https` diretto di Claude Desktop verso un nome interno; il login con nome DNS
interno e certificato; la ricerca dei gruppi con un utente ordinario.
