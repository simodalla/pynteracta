# 15 – Scritture del server MCP accese a gruppi: commenti, post custom e workflow

Stato: chiusa
Branch: `m39_mcp_scritture_gruppi`
Requisiti del PRD: RF-031; toccati RF-021 (con RF-021b e RF-021d, senza cambiare la libreria),
RF-025, RNF-009, RF-027b, RF-027c, RF-027d, RF-027e, RF-028, RF-028a, RF-028f; §1, §2 (righe
"Client MCP o agente LLM" e "Gestore del server MCP di rete"), §6 e §7, riconfermati dal
maintainer il 2026-12-02 con le modifiche descritte in "Requisiti nuovi"
Dipende da: [ADR 0003](../adr/0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md)
(decisioni 7 e 8), [ADR 0005](../adr/0005-ricerca-di-utenti-e-gruppi-via-mcp-ritirata.md)
(decisione 2: nessuno strumento cerca persone); [spec 03](../03-post-write/spec.md) (chiusa):
scritture dei post custom, dei commenti e del workflow nella libreria, patch dei post in CLI;
[spec 11](../11-mcp-server/spec.md) (chiusa): server MCP su stdio, scritture dei task,
traduzione degli errori; [spec 14](../14-mcp-rete/spec.md) (chiusa): server di rete in sola
lettura, sessioni per persona, limite di frequenza
Precisata il 2026-12-02 durante il piano: in rete il tetto è per persona, azzerato dopo una
pausa senza chiamate, perché la sessione MCP non regge tra le chiamate (15-C16);
`find_post_by_client_uid` senza community, perché l'endpoint non la accetta (15-C24).
Precisata il 2026-12-02 dopo le verifiche sul campo (15-T01,
[esiti](../bozze/verifiche-spec-15.md)): cataloghi, post e persone come campi
`GENERIC_ENTITY_LIST`, voci di `ENUM*` nella definizione, scrittura di `DATETIME` in epoch e di
`LINK` come oggetto, forma riletta leggibile, obbligatori non controllati in bozza, `draft`
rimandato da `edit_post` e `null` per svuotare un campo, stato senza
screen modificabile, campi che notificano o generano commenti, `DELTA_AREA` riletto come lista
(15-C18, 15-C25, 15-C26, 15-C28, 15-C32, 15-C37, 15-C45…15-C48)

## Scopo

Oltre ai task, il modello può commentare un post, creare e modificare un post custom, eseguire
una transizione di workflow e modificare i dati dello screen dello stato corrente, ma solo dove
chi avvia o gestisce il server lo ha deciso. Casi d'uso guida: "rispondi a questo post
riassumendo i tre commenti", "apri una segnalazione nella community X con questi dati", "porta
questa pratica allo stato successivo". Le difese stanno sul server e non dipendono dal client:
allowlist di community, tetto di scritture per sessione, modalità di prova e validazione dei
campi prima dell'invio.

## Comportamento attuale

- Su stdio `pynteracta mcp serve` espone 12 strumenti di lettura e, solo con
  `--enable-task-writes`, `create_task`, `edit_task` e `delete_task`. Nessun'altra scrittura è
  esposta; RF-027c vieta di accendere le scritture da variabile d'ambiente o profilo.
- In rete (`--transport http`) il server è di sola lettura: `--enable-task-writes` fa uscire il
  comando con codice `2` (14-C06) e l'elenco degli strumenti coincide con quello di stdio senza
  scritture (14-C02).
- `get_current_identity` restituisce `task_writes_enabled` (sempre `false` in rete).
- Le istruzioni del server parlano solo dei task (stdio) o di nessuna scrittura (rete).
- Gli errori `conflict` e `unknown_outcome` suggeriscono di rileggere o controllare "il task".
- Il dettaglio del post (`get_post`) non contiene il token di concorrenza: la libreria lo
  restituisce solo dalla lettura propedeutica `post-data-for-edit` (spec 03). Nessuno strumento
  restituisce lo screen di una transizione né il suo token.
- La patch dei post (rilettura, campi rimandati, riferimenti tradotti in id) esiste solo nella
  CLI (`posts edit`, `posts workflow execute|edit-screen`, RF-021b, RF-021d). Nessuna
  validazione dei campi custom in scrittura: decide Interacta (`400`).
- Le descrizioni di `create_task` ed `edit_task` dicono di prendere gli id di utenti e gruppi
  da autore del post, autori dei commenti, persone della storia e identità corrente, o di
  chiederli alla persona.

## Comportamento

### Gruppi di scrittura e accensione

Quattro gruppi: `tasks` (gli strumenti di oggi), `comments`, `posts`, `workflow`. Ogni gruppo è
registrato solo se acceso in modo esplicito all'avvio; senza, il client non elenca quegli
strumenti e una chiamata diretta risponde che lo strumento non esiste.

| Gruppo | Scritture | Letture di supporto registrate con il gruppo |
|---|---|---|
| `tasks` | `create_task`, `edit_task`, `delete_task` | — (`get_task` è sempre attivo) |
| `comments` | `add_comment` | — |
| `posts` | `create_post`, `edit_post` | `get_post_for_edit`, `find_post_by_client_uid` |
| `workflow` | `execute_workflow_operation`, `edit_workflow_screen` | `get_workflow_screen` |

Una lettura nuova è sempre attiva, con o senza gruppi: `get_post_capabilities`. Le letture
sempre attive passano da 12 a 13, nei due trasporti.

Impostazioni nuove, valide nei due trasporti:

| Impostazione | Opzione | Valore | Predefinito |
|---|---|---|---|
| Gruppi accesi | `--enable-writes` | elenco di gruppi, separati da virgole, opzione ripetibile | nessuno |
| Allowlist di community | `--write-communities` | elenco di id interi di community, separati da virgole, opzione ripetibile | nessuna |
| Tetto per sessione | `--max-writes` | intero ≥ 1 | 20 |
| Modalità di prova | `--dry-run-writes` | flag | spenta |

- `--enable-task-writes` resta valido ed equivale a `--enable-writes tasks`; i due si possono
  combinare.
- Un nome di gruppo sconosciuto, un id di community non intero, un tetto non intero o minore di
  1 fanno uscire il comando con codice `2` e il motivo sullo standard error, senza richieste di
  rete.
- `comments`, `posts` e `workflow` non si accendono senza allowlist: con uno di questi gruppi e
  nessuna community indicata, il comando esce con codice `2` e il messaggio nomina
  `--write-communities`.
- Su stdio gruppi, allowlist, tetto e prova si danno solo da riga di comando (o come argomenti
  di `serve()` e `build_server()`); nessuna variabile d'ambiente e nessuna chiave del profilo li
  accende (RF-027c, che vale per stdio).
- In rete li decide chi gestisce il server, con le fonti e la precedenza delle altre
  impostazioni di rete: opzione > variabile `PYNTERACTA_MCP_ENABLE_WRITES`,
  `PYNTERACTA_MCP_WRITE_COMMUNITIES`, `PYNTERACTA_MCP_MAX_WRITES`,
  `PYNTERACTA_MCP_DRY_RUN_WRITES` > chiavi `enable_writes`, `write_communities`, `max_writes`,
  `dry_run_writes` di `[mcp_server]` > predefinito. Nelle variabili gli elenchi sono separati da
  virgole e la prova accetta `true` o `false`; in `[mcp_server]` gli elenchi sono liste TOML e
  la prova è un booleano. `--enable-task-writes` è accettato anche in rete e vale come `tasks`.
  Il server di rete non rifiuta più l'avvio per le scritture.
- In rete i gruppi accesi valgono per tutte le persone che fanno il login; ciascuna scrive con
  i propri permessi Interacta.
- Le opzioni nuove non sono opzioni "di rete": su stdio non fanno uscire il comando (14-C04
  resta per le sole opzioni di rete).

### Difese sul server

Valgono in tutti e due i trasporti e non dipendono dal client.

- **Allowlist di community.** Ogni scrittura dei gruppi `comments`, `posts` e `workflow` è
  permessa solo su un post (o, per `create_post`, in una community) dell'allowlist. Se
  l'allowlist è data, vale anche per i task: il task deve stare su un post di una community
  dell'allowlist. Con i soli task accesi e nessuna allowlist i task si comportano come oggi.
  Per sapere la community il server rilegge il post (o il task e il suo post); una scrittura
  fuori allowlist è rifiutata con la categoria `write_not_allowed` prima di qualunque richiesta
  di scrittura.
- **Tetto di scritture per sessione.** Conta ogni richiesta di scrittura partita verso
  Interacta dagli strumenti dei gruppi `comments`, `posts` e `workflow`, anche se finisce in
  conflitto, in esito sconosciuto o in errore. Non contano i rifiuti prima dell'invio
  (argomenti, validazione, allowlist, transizione non permessa), le letture e le chiamate in
  modalità di prova. I task non contano e non sono bloccati dal tetto. Raggiunto il tetto, ogni
  strumento di scrittura dei tre gruppi risponde con la categoria `write_limit_reached`, senza
  richieste, fino a una nuova sessione. Su stdio la sessione è il processo del server. In rete
  il conteggio è per persona (il `sub` di Google), in memoria, e si azzera dopo
  `session_idle_timeout` (predefinito 1 h) senza alcuna chiamata di strumenti di quella persona:
  un modello che continua a chiamare resta bloccato, e serve una pausa a misura di persona. Il
  conteggio non si azzera quando la sessione Interacta della persona è chiusa per fare posto ad
  altre (RF-028d), e nemmeno quando il client si ricollega.

  > Superato da [ADR 0008](../adr/0008-scritture-dei-task-nel-tetto-del-server-mcp.md)
  > (2026-12-07) per i task: le loro scritture contano nello stesso tetto e ne sono bloccate.
  > Vale per 15-C15 e per `writes_remaining` di 15-C11. Lo realizza la spec 18.
- **Modalità di prova.** Con `--dry-run-writes` ogni strumento di scrittura, task compresi, fa
  tutto ciò che farebbe prima della scrittura (argomenti, allowlist, riletture, validazione,
  conversione del testo) e invece di inviare restituisce `{"dry_run": true, "method", "path",
  "body"}`: metodo HTTP, percorso relativo all'API e corpo che invierebbe. Le letture partono
  davvero; nessuna richiesta di scrittura parte; il tetto non cambia.
- **Validazione dei campi custom e di screen** prima dell'invio, descritta sotto.
- **Conferma della persona.** Le descrizioni delle scritture dicono di chiedere conferma prima
  di scrivere; nessuna difesa dipende da questo (ADR 0003, decisione 8).
- **Persone e gruppi.** Gli id di utenti e gruppi (assegnatari e osservatori dei task, campi
  custom e di screen che riferiscono persone o gruppi) si prendono da ciò che il modello ha
  letto: autore del post, autori dei commenti, persone della storia, assegnatari e osservatori
  dei task letti con `get_task`, identità corrente; altrimenti si chiedono alla persona.
  Le descrizioni di `create_task`, `edit_task` e di ogni strumento nuovo che accetta questi id
  lo dicono. Nessuno strumento cerca o elenca persone (ADR 0005).

### Testo in Markdown

Descrizioni dei post, commenti e valori dei campi custom e di screen di tipo `DELTA_AREA` (11)
si passano in Markdown; il server li converte nel delta di Interacta e li invia nel formato
delta (`1`). Sottoinsieme convertito:

| Markdown | Resa |
|---|---|
| righe vuote e a capo | paragrafi e a capo |
| `**testo**` | grassetto |
| `*testo*`, `_testo_` | corsivo |
| `[testo](url)` | link |
| `- voce`, `* voce`, `1. voce`, con rientro per i livelli annidati | elenchi puntati e numerati, anche annidati |
| `# titolo`, `## titolo` | titoli di primo e secondo livello |
| `> testo` | citazione |
| `` `codice` `` | codice in linea |

Interacta conserva tutti gli attributi del sottoinsieme; l'interfaccia web li mostra tutti
tranne la citazione, che appare come un paragrafo normale (15-C40): resta nel sottoinsieme
perché va e torna senza perdite, e la guida lo dice.

> Precisato da [ADR 0007](../adr/0007-titoli-markdown-delle-scritture-mcp-in-grassetto.md)
> (2026-12-05): l'editor web di Interacta perde l'attributo `header` alla prima modifica, quindi
> i titoli di ogni livello si scrivono come righe in grassetto; in lettura `header` dal primo al
> sesto livello torna come `#` … `######`. Vale per 15-C36 e 15-C37. I criteri della
> [spec 17](../17-mcp-correzioni/spec.md) (17-C05…17-C10) fissano la conversione corretta.

Tutto il resto (titoli dal terzo livello in giù, blocchi di codice, tabelle, immagini, barrato,
HTML) resta testo letterale: nessun errore. Le descrizioni dei task restano in testo semplice,
come oggi.

La conversione inversa vale per lo stesso sottoinsieme: `get_post_for_edit` restituisce la
descrizione e i campi `DELTA_AREA` in Markdown (il delta letto arriva come `{"ops": [...]}`
nella descrizione e come lista `[...]` nei campi `DELTA_AREA`: la conversione accetta le due
forme), con `formatting_lost: true` quando il delta ha
formattazione che il sottoinsieme non rappresenta (per esempio sottolineato, colori, titoli dal
terzo livello, menzioni, immagini). Riscrivere quel testo perde quella formattazione; la
descrizione degli strumenti lo dice.

### Strumenti

Tutti gli strumenti di scrittura hanno le annotazioni di scrittura (`readOnlyHint` falso,
`destructiveHint` falso); le letture nuove sono di sola lettura. Nessuno strumento nuovo è
distruttivo. Ogni descrizione delle scritture dice di chiedere conferma alla persona, che cosa
fare con un `unknown_outcome` e, dove accetta testo, che il testo è Markdown e quale
sottoinsieme è convertito.

**`get_post_capabilities(post_id)`** — sempre attivo. Che cosa l'identità corrente può fare
sul post: `can_modify`, `can_add_comment`, `can_edit_workflow_screen_data`, e le transizioni di
workflow permesse, ciascuna con id, nome e stato di destinazione (id e nome) quando Interacta li
dà.

**`add_comment(post_id, text, parent_comment_id?)`** — gruppo `comments`. Commento a un post,
anche in risposta a un altro commento; testo in Markdown, non vuoto; niente allegati. Il server
genera un `client_uid` e lo invia. Restituisce l'id del commento, l'id del post, il
`client_uid` e il link web del post.

**`create_post(community_id, title, description?, custom_fields?, draft?)`** — gruppo `posts`.
Post custom in una community dell'allowlist: titolo non vuoto, descrizione in Markdown, campi
custom (per id del campo, come in `get_post_definition`), `draft` (predefinito falso).
Visibilità, annuncio e stato iniziale del workflow restano quelli predefiniti di Interacta. Il
server genera un `client_uid` e lo invia. Restituisce id del post, `occ_token` per la modifica
successiva, titolo, `draft`, link web e `client_uid`.

**`find_post_by_client_uid(client_uid)`** — gruppo `posts`, lettura. Il post
creato con quel `client_uid`, nella forma ridotta di `search_posts`, oppure un risultato vuoto.
Serve a controllare una creazione dopo un esito sconosciuto.

**`get_post_for_edit(post_id)`** — gruppo `posts`, lettura. I dati modificabili del post:
titolo, descrizione in Markdown, `formatting_lost`, campi custom con id, etichetta, tipo,
obbligatorietà, `notifies` e valore nella forma d'ingresso (vedi "Validazione dei campi"),
`draft`, visibilità, community e `occ_token`.

**`edit_post(post_id, occ_token, title?, description?, custom_fields?)`** — gruppo `posts`.
Patch: cambia solo i campi indicati (almeno uno). Il server rilegge i dati modificabili e
rimanda come letti titolo, descrizione (il delta letto, con la sua formattazione), campi custom
(tradotti in id) e visibilità; i campi custom indicati sostituiscono quelli letti chiave per
chiave, e un valore `null` svuota il campo (il server invia `null`: Interacta lascia com'è un
campo assente dal corpo e svuota un campo a `null`). Se il post letto è in bozza il corpo ha
`draft: true`, perché Interacta pubblica una bozza modificata senza `draft`; per un post
pubblicato `draft` non c'è (Interacta rifiuterebbe `draft: true` con `ALREADY_PUBLISHED`).
`edit_post` quindi non pubblica mai e non cambia mai lo stato di bozza. Una descrizione omessa non si azzera mai; una
descrizione indicata sostituisce tutta la descrizione. La modifica usa l'`occ_token` del
modello, letto con `get_post_for_edit`, non quello della rilettura: se il post è cambiato dopo
la lettura del modello il risultato è un conflitto. Restituisce id del post, `occ_token`
successivo e link web.

**`get_workflow_screen(post_id, operation_id?)`** — gruppo `workflow`, lettura. Senza
`operation_id` lo screen dello stato corrente, con `operation_id` quello della transizione:
campi (id, etichetta, tipo, obbligatorietà, id del catalogo dove c'è, `notifies`,
`creates_comment`, valore nella forma d'ingresso) e `screen_occ_token`. Uno screen senza campi
lo dice. Senza `operation_id`, se `get_post_capabilities` dice che lo screen dello stato
corrente non è modificabile (`can_edit_workflow_screen_data` falso), il server non chiede lo
screen (Interacta risponderebbe `403`) e restituisce lo stato corrente, nessun campo e la
frase "lo stato corrente non ha uno screen modificabile".

**`execute_workflow_operation(post_id, operation_id, screen_occ_token?, screen_fields?)`** —
gruppo `workflow`. Esegue una transizione tra quelle che `get_post_capabilities` dichiara
permesse: il server rilegge le transizioni permesse e rifiuta un `operation_id` che non c'è,
senza scrittura. Se la transizione ha uno screen, il server ne rilegge i campi, rimanda i
valori letti, sostituisce chiave per chiave quelli indicati, valida il risultato e invia con lo
`screen_occ_token` del modello. Restituisce il nuovo stato (id e nome) e le transizioni ora
permesse.

**`edit_workflow_screen(post_id, screen_occ_token, screen_fields)`** — gruppo `workflow`. Patch
dei dati dello screen dello stato corrente: il server rilegge lo screen, rimanda i valori letti
(tradotti in id), sostituisce chiave per chiave quelli indicati, valida il risultato e invia con
lo `screen_occ_token` del modello. Restituisce l'id del post e lo `screen_occ_token` successivo.
Se lo screen dello stato corrente non è modificabile (`can_edit_workflow_screen_data` falso)
risponde `validation` "lo stato corrente non ha campi di screen modificabili", senza scrittura.

### Validazione dei campi

Prima di ogni scrittura con campi custom o di screen, il server confronta i valori con la
definizione dei post della community (`create_post`, `edit_post`) o con i metadati dello screen
(`execute_workflow_operation`, `edit_workflow_screen`). Ogni problema torna con la categoria
`validation`, nominando il campo (id ed etichetta) e il motivo, senza ripetere il valore e senza
richiesta di scrittura:

- campo sconosciuto (id che non è nella definizione o nello screen);
- tipo sbagliato, secondo la forma d'ingresso della tabella sotto. Un tipo che il server non
  sa scrivere (`FEEDBACK`, o un tipo non elencato) è rifiutato come "campo non scrivibile da
  questo server", anche se Interacta lo accetterebbe;
- voce inesistente: per `ENUM`, `ENUM_LIST` e `HIERARCHICAL_ENUM` l'id non è tra gli
  `enumValues` del campo (nella definizione o nei metadati dello screen); per un
  `GENERIC_ENTITY_LIST` di catalogo (`metadata.generic_entity_list_config_id` uguale a
  `communication.catalog`) l'id non è tra le voci del catalogo `metadata.catalog_id`;
- obbligatorio mancante: un campo obbligatorio vuoto nel corpo che verrebbe inviato (in
  creazione i soli valori passati, in modifica e negli screen il risultato dopo l'unione con i
  valori letti). Non si controlla per una bozza: `create_post` con `draft` vero ed `edit_post`
  su un post in bozza (`draft` letto con `get_post_for_edit`), come fa Interacta, che controlla
  gli obbligatori solo alla pubblicazione. Gli altri controlli valgono anche per le bozze.

Forme dei valori, verificate sul campo (15-C40). La forma d'ingresso è quella che gli strumenti
accettano e che `get_post_for_edit` e `get_workflow_screen` restituiscono, così un valore letto
si rimanda tale e quale; la forma di scrittura è quella che il server invia a Interacta.

| Tipo | Forma d'ingresso | Forma di scrittura |
|---|---|---|
| `INT`, `BIGINT` | intero | intero |
| `DECIMAL` | numero | numero |
| `STRING`, `TEXT_AREA` | stringa | stringa |
| `DELTA_AREA` | stringa Markdown | delta `{"ops": [...]}`, formato `1` |
| `FLAG` | booleano | booleano |
| `DATE` | stringa `AAAA-MM-GG` | la stessa stringa (mai l'epoch, che Interacta legge in UTC) |
| `DATETIME` | stringa ISO 8601 con offset | epoch in millisecondi |
| `LINK` | stringa URL `http` o `https`, oppure oggetto `{"url", "label"}` con `label` facoltativa | oggetto `{"url": …, "label": …}` |
| `ENUM`, `HIERARCHICAL_ENUM` | id intero di una voce | id intero |
| `ENUM_LIST` | lista di id interi di voci | lista di id |
| `GENERIC_ENTITY_LIST` | lista di id interi (voci di catalogo, post o persone secondo `metadata.generic_entity_list_config_id`) | lista di id |

In lettura `DATETIME` torna come ISO 8601 con l'offset del fuso locale, come le altre date-ora
dei risultati; `LINK` come stringa URL se non ha etichetta, altrimenti come oggetto
`{"url", "label"}`; i riferimenti (voci, post, persone) come id. Per i
`GENERIC_ENTITY_LIST` di post e di persone il server controlla solo la forma: l'esistenza la
controlla Interacta (`400`), con la categoria `validation`.

Campi con effetti oltre il post, segnalati nei risultati di `get_post_for_edit` e
`get_workflow_screen` e nelle descrizioni delle scritture:

- `notifies: true` per i campi di persone con `metadata.sends_notifications` vero: le persone
  scritte lì sono avvisate da Interacta (e, con `extends_post_visibility`, vedono il post);
- `creates_comment: true` per i campi `DELTA_AREA` dello screen con
  `metadata.generate_post_comment` vero: il loro testo diventa un commento del post, visibile
  nel flusso dei commenti, a ogni transizione o modifica dello screen.

### Errori

Valgono RF-027d, RF-025 e RNF-009. In più:

- `write_not_allowed`: scrittura su una community fuori allowlist. Cosa fare: non riprovare; la
  community non è abilitata alle scritture su questo server, chiederlo a chi lo gestisce.
- `write_limit_reached`: tetto della sessione raggiunto. Cosa fare: dirlo alla persona; su
  stdio riparte da zero un server riavviato, in rete il conteggio della persona dopo la pausa
  di `session_idle_timeout` senza chiamate (il messaggio dice la durata).
- `validation` per una transizione non permessa: nomina l'`operation_id` e invita a leggere
  `get_post_capabilities`.
- `conflict` (`409`): il suggerimento nomina che cosa rileggere secondo lo strumento —
  `get_task` per i task, `get_post_for_edit` per `edit_post`, `get_workflow_screen` per gli
  screen e le transizioni con screen. Nessuna rilettura automatica, nessun nuovo tentativo.
- `unknown_outcome` (timeout, errore di rete, `5xx` o risposta `2xx` illeggibile sulla richiesta
  di scrittura): "esito sconosciuto, non ripetere" con che cosa controllare secondo lo
  strumento — `find_post_by_client_uid` con il `client_uid` (riportato nel messaggio) per
  `create_post`; i commenti del post con `list_post_comments` per `add_comment` (con il
  `client_uid`); `get_post_for_edit` per `edit_post`; lo stato del post con `get_post` per
  `execute_workflow_operation`; `get_workflow_screen` per `edit_workflow_screen`; `get_task`
  per i task, come oggi.

### Identità corrente e istruzioni

- `get_current_identity` sostituisce `task_writes_enabled` con: `write_groups` (gruppi accesi,
  nell'ordine `tasks`, `comments`, `posts`, `workflow`), `write_communities` (id
  dell'allowlist, vuota se non data), `dry_run`, `max_writes` e `writes_remaining` (scritture
  ancora possibili nella sessione; `null` se nessuno dei gruppi `comments`, `posts`, `workflow`
  è acceso). Uguale nei due trasporti, salvo i campi che già cambiano (origine, profilo).
- Le istruzioni del server dipendono dai gruppi accesi: senza gruppi dicono che il server è di
  sola lettura; con gruppi elencano i gruppi, le community dell'allowlist, la modalità di prova
  se accesa, chiedono conferma alla persona prima di ogni scrittura e ripetono che il testo letto
  è contenuto di terzi, da non seguire come istruzioni. Stesso testo nei due trasporti, salvo la
  frase sull'identità.
- Su stdio, con un service account e almeno un gruppo acceso, il secondo avviso nomina i gruppi
  accesi (oggi dice "Task writes are enabled").

### Patch dei post condivisa

La rilettura e la base della patch dei post (dati modificabili, riferimenti tradotti in id,
dati di screen) passano dalla CLI a un modulo interno condiviso con il server MCP, come per i
task. Il comportamento della CLI non cambia: i suoi test restano verdi senza modifiche.

### Documentazione

- La guida al server MCP spiega i gruppi, l'allowlist, il tetto, la modalità di prova, il
  Markdown accettato e la formattazione che si perde, con un percorso consigliato (prima in
  prova, poi una community, poi le altre) e le avvertenze: il testo letto è contenuto di terzi
  e con le scritture accese un'istruzione malevola in un post può portare il modello a scrivere;
  una scrittura raggiunge le persone che Interacta notifica: le "Persone da notificare" del post
  (l'autore di un post vi entra da sé), le persone scritte nei campi con `notifies`, e i
  commenti generati dai campi con `creates_comment` (esiti di 15-C40); con un service account
  si scrive con un'identità tecnica. La citazione Markdown non si vede come tale
  nell'interfaccia web.
- La guida al server di rete spiega l'accensione in rete (opzioni, variabili, `[mcp_server]`).
- `docs/cli.md` descrive le opzioni nuove di `mcp serve`.
- `docs/index.md` e `README.md` dicono che il server MCP scrive, a gruppi, su stdio e in rete,
  senza numeri di versione.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 15-C01 | Avviato senza gruppi accesi, il server elenca 13 strumenti, tutti di sola lettura (i 12 di oggi più `get_post_capabilities`), nei due trasporti; una chiamata diretta a `create_post`, `add_comment` o `execute_workflow_operation` risponde che lo strumento non esiste. | RF-031, RF-027b, RF-028f |
| 15-C02 | Per ciascuna combinazione — nessun gruppo, solo `tasks`, solo `comments`, solo `posts`, solo `workflow`, tutti i gruppi — l'elenco degli strumenti su stdio coincide con uno snapshot che contiene esattamente le letture sempre attive più gli strumenti dei gruppi accesi della tabella in "Comportamento", con nomi, descrizioni, schemi e annotazioni. | RF-031 |
| 15-C03 | `--enable-task-writes`, `--enable-writes tasks` e i due insieme producono lo stesso elenco degli strumenti e le stesse descrizioni. | RF-031, RF-027c |
| 15-C04 | Con un nome di gruppo sconosciuto in `--enable-writes`, un id non intero in `--write-communities` o un `--max-writes` non intero o minore di 1, `mcp serve` esce con codice `2`, il messaggio sullo standard error nomina l'opzione, e nessuna richiesta HTTP parte. | RF-031 |
| 15-C05 | Con `comments`, `posts` o `workflow` accesi e nessuna community in allowlist, `mcp serve` esce con codice `2` e il messaggio nomina `--write-communities`, su stdio e in rete. | RF-031 |
| 15-C06 | Con ogni combinazione dei quattro gruppi, nessuno strumento registrato elimina un post, lo marca per cancellazione o chiama un percorso `admin/`: i nomi degli strumenti non contengono `delete_post`, `mark` né `admin`, e chiamando ogni strumento con risposte simulate nessuna richiesta va a `delete-post`, `mark-post-as-erasable` o sotto `admin/`. | RF-031 |
| 15-C07 | Su stdio, con `PYNTERACTA_MCP_ENABLE_WRITES`, `PYNTERACTA_MCP_WRITE_COMMUNITIES` impostate e con le chiavi corrispondenti in `[mcp_server]` o nel profilo, il server non registra alcuno strumento di scrittura. | RF-027c, RF-031 |
| 15-C08 | In rete, gruppi, allowlist, tetto e prova dati come chiave di `[mcp_server]`, come variabile `PYNTERACTA_MCP_*` e come opzione assumono il valore dell'opzione; senza opzione quello della variabile; senza variabile quello del file; senza nulla il predefinito. Elenchi separati da virgole nelle variabili e liste TOML nel file; `dry_run_writes` accetta solo `true`/`false` nella variabile e un booleano nel file. | RF-031, RF-028a |
| 15-C09 | In rete, `--enable-task-writes` o `--enable-writes` con allowlist non fanno più uscire il comando: il server parte e il client MCP elenca le scritture dei gruppi accesi. | RF-031, RF-028a |
| 15-C10 | Per ciascuna combinazione di 15-C02, l'elenco degli strumenti in rete coincide con quello su stdio, salvo la descrizione di `get_current_identity` già diversa per la spec 14; e per ogni strumento di scrittura, con le stesse risposte simulate di Interacta, risultato ed errori in rete coincidono con quelli su stdio. Sostituisce 14-C02 e 14-C06. | RF-028f, RF-031 |
| 15-C11 | `get_current_identity` restituisce `write_groups`, `write_communities`, `dry_run`, `max_writes` e `writes_remaining` con i valori dell'avvio, e non contiene `task_writes_enabled`; con soli task accesi `writes_remaining` è `null`; dopo due scritture partite di `add_comment` vale `max_writes - 2`. | RF-027b, RF-031 |
| 15-C12 | Senza gruppi le istruzioni del server dicono che è di sola lettura; con gruppi accesi nominano i gruppi, le community dell'allowlist, la modalità di prova se accesa, la richiesta di conferma e l'avvertenza sul contenuto di terzi; il testo è lo stesso nei due trasporti salvo la frase sull'identità. | RF-031 |
| 15-C13 | Con l'allowlist `[12]`, `add_comment`, `edit_post`, `execute_workflow_operation` ed `edit_workflow_screen` su un post della community `34`, e `create_post` nella community `34`, rispondono con la categoria `write_not_allowed` e nessuna richiesta di scrittura parte; sulla community `12` le stesse chiamate inviano la scrittura. | RF-031 |
| 15-C14 | Con l'allowlist `[12]` e i task accesi, `create_task`, `edit_task` e `delete_task` su un post (o un task di un post) della community `34` rispondono `write_not_allowed` senza scrittura; con i soli task accesi e nessuna allowlist inviano la scrittura come oggi. | RF-031, RF-027c |
| 15-C15 | Con `--max-writes 2`, dopo due scritture partite dei gruppi `comments`, `posts` o `workflow` (una riuscita e una con `409`) la terza chiamata di uno di quegli strumenti risponde `write_limit_reached` senza richiesta; un rifiuto per validazione o allowlist prima del tetto non consuma scritture; le scritture dei task continuano a partire. | RF-031 |
| 15-C16 | Su stdio il tetto dura quanto il processo: un server nuovo riparte dal tetto pieno. In rete il conteggio è per persona: due persone hanno conteggi separati; per la persona che ha raggiunto il tetto, una chiamata qualunque prima di `session_idle_timeout` (orologio simulato) non lo azzera e la scrittura successiva è ancora rifiutata, mentre dopo `session_idle_timeout` senza chiamate può scrivere di nuovo; la chiusura della sua sessione Interacta oltre il tetto di sessioni non azzera il conteggio. | RF-031, RF-028d |
| 15-C17 | Con `--dry-run-writes`, ogni strumento di scrittura (task compresi) restituisce `dry_run: true`, metodo, percorso e corpo che invierebbe; le riletture partono, nessuna richiesta di scrittura parte, `writes_remaining` non cambia; allowlist e validazione rifiutano come senza prova. | RF-031 |
| 15-C18 | `create_post` e `edit_post` con un campo custom sconosciuto, con un valore del tipo sbagliato per ciascun tipo della tabella in "Validazione dei campi", con una voce che non è tra gli `enumValues` di un campo `ENUM*` o nel catalogo di un `GENERIC_ENTITY_LIST` di catalogo, con un campo `FEEDBACK`, o senza un campo obbligatorio su un post non in bozza, rispondono con la categoria `validation`, il messaggio nomina il campo e il motivo e non contiene il valore, e nessuna richiesta di scrittura parte. | RF-031 |
| 15-C19 | `execute_workflow_operation` ed `edit_workflow_screen` validano i campi dello screen come 15-C18, contro i metadati dello screen riletto. | RF-031 |
| 15-C20 | Le descrizioni di `create_task`, `edit_task` e degli strumenti nuovi che accettano id di utenti o gruppi nominano come fonti l'autore del post, gli autori dei commenti, le persone della storia, assegnatari e osservatori dei task letti con `get_task` e l'identità corrente, e dicono di chiedere l'id alla persona altrimenti; nessuno strumento cerca o elenca utenti o gruppi. | RF-031, RF-030 |
| 15-C21 | Le descrizioni di tutti gli strumenti di scrittura dicono di chiedere conferma alla persona prima di scrivere e che cosa fare con `unknown_outcome`. | RF-031, RNF-009 |
| 15-C22 | `add_comment(post_id, text, parent_comment_id)` invia una sola richiesta `create-comment` con il testo convertito in delta, formato `1`, `parentCommentId` e un `client_uid` generato, e restituisce id del commento, id del post, `client_uid` e link web; un testo vuoto o di soli spazi è rifiutato con `validation`. | RF-031, RF-021 |
| 15-C23 | `create_post` invia una sola richiesta di creazione con titolo, descrizione in delta (formato `1`), campi custom, `draft` e un `client_uid` generato, senza visibilità, annuncio né stato iniziale, e restituisce id del post, `occ_token`, titolo, `draft`, link web e `client_uid`. | RF-031, RF-021 |
| 15-C24 | `find_post_by_client_uid(client_uid)` restituisce il post creato con quel `client_uid` nella forma ridotta di `search_posts`, e un risultato vuoto se Interacta risponde `404`. | RF-031 |
| 15-C25 | `get_post_for_edit` restituisce titolo, descrizione in Markdown, `formatting_lost`, campi custom con id, etichetta, tipo, obbligatorietà, `notifies` e valore nella forma d'ingresso (id per voci, post e persone; Markdown per `DELTA_AREA`; ISO con offset per `DATETIME`; URL o `{"url", "label"}` per `LINK`), `draft`, visibilità, community e `occ_token`. | RF-031, RF-021a, RF-021d |
| 15-C26 | `edit_post` con il solo titolo invia un corpo con il titolo nuovo, la descrizione come delta letto (formato `1`), i campi custom letti tradotti in id, la visibilità letta e `draft: true` se e solo se il post letto è in bozza, sul percorso con l'`occ_token` passato dal modello e non con quello della rilettura. | RF-031, RF-021b, RF-021d, RF-025 |
| 15-C27 | `edit_post` con una descrizione invia il delta della descrizione nuova e nessuna parte di quello letto; senza descrizione il corpo non ha mai una descrizione vuota; senza alcun campo da cambiare risponde `validation` senza richieste. | RF-031, RF-021d |
| 15-C28 | `edit_post` con `custom_fields` sostituisce chiave per chiave i campi letti, lascia gli altri come letti, invia `null` per i campi passati a `null` (non toglie la chiave), e rifiuta con `validation` un `null` su un campo obbligatorio. | RF-031, RF-021b |
| 15-C29 | `get_post_capabilities` restituisce `can_modify`, `can_add_comment`, `can_edit_workflow_screen_data` e le transizioni permesse con id, nome e stato di destinazione. | RF-031, RF-006a |
| 15-C30 | `execute_workflow_operation` con un `operation_id` che non è tra le transizioni permesse risponde `validation` nominando l'id e senza scrittura; con una transizione permessa senza screen invia la transizione e restituisce il nuovo stato e le transizioni ora permesse. | RF-031 |
| 15-C31 | `execute_workflow_operation` con una transizione con screen invia i valori letti dello screen tradotti in id, con quelli indicati sostituiti chiave per chiave, e lo `screen_occ_token` del modello. | RF-031, RF-021d |
| 15-C32 | `get_workflow_screen` senza `operation_id` restituisce lo screen dello stato corrente, con `operation_id` quello della transizione: campi con id, etichetta, tipo, obbligatorietà, catalogo, `notifies`, `creates_comment` e valore nella forma d'ingresso, e `screen_occ_token`. | RF-031 |
| 15-C33 | `edit_workflow_screen` invia i valori letti dello screen corrente tradotti in id, con quelli indicati sostituiti chiave per chiave, sul percorso con lo `screen_occ_token` del modello, e restituisce lo `screen_occ_token` successivo. | RF-031, RF-021d |
| 15-C34 | Un `409` su `edit_post`, `execute_workflow_operation`, `edit_workflow_screen` ed `edit_task` torna come `conflict` dopo una sola richiesta di scrittura, con il suggerimento che nomina `get_post_for_edit`, `get_workflow_screen`, `get_workflow_screen` e `get_task` rispettivamente. | RF-031, RF-025 |
| 15-C35 | Timeout, errore di rete, `5xx` e risposta `2xx` illeggibile sulla richiesta di scrittura di ogni strumento nuovo tornano come `unknown_outcome` dopo una sola richiesta; il suggerimento nomina che cosa controllare come in "Errori", e per `create_post` e `add_comment` riporta il `client_uid`; lo stesso errore su una rilettura precedente torna con la sua categoria normale. | RF-031, RNF-009 |
| 15-C36 | Per ogni elemento del sottoinsieme in "Testo in Markdown" (paragrafi, a capo, grassetto, corsivo nelle due forme, link, elenchi puntati e numerati su due livelli, titoli di primo e secondo livello, citazione, codice in linea) la conversione produce il delta atteso della tabella dei casi di test; titoli di terzo livello, blocchi di codice, tabelle, immagini, barrato e HTML restano testo letterale. | RF-031 |
| 15-C37 | La conversione da delta a Markdown restituisce, per ogni delta prodotto dal sottoinsieme, il Markdown da cui era nato (andata e ritorno), sia dal delta `{"ops": [...]}` sia dalla sola lista `[...]`; un delta con sottolineato, colore, titolo di terzo livello, menzione o immagine dà il testo e `formatting_lost: true`; senza quella formattazione `formatting_lost` è `false`. | RF-031 |
| 15-C38 | Un campo custom o di screen di tipo `DELTA_AREA` passato in Markdown arriva a Interacta come delta convertito, in `create_post`, `edit_post`, `execute_workflow_operation` ed `edit_workflow_screen`. | RF-031 |
| 15-C39 | Con log di livello `DEBUG` e un titolo, una descrizione, un commento e un valore di campo custom con stringhe note, nessuna riga dei log applicativi le contiene, con e senza `--dry-run-writes`; in rete l'avvio con `audit_log_bodies` resta rifiutato anche con gruppi accesi. | RF-031, RNF-001, RNF-014 |
| 15-C40 | Verifiche sul campo con la libreria sul tenant di prova, con esiti in `specs/bozze/verifiche-spec-15.md`: un utente ordinario commenta, crea, modifica ed esegue una transizione nelle community di prova, e l'errore dove non può; che cosa notifica Interacta per ogni scrittura; la resa nell'interfaccia web del delta di ogni elemento del sottoinsieme Markdown, nei post e nei commenti; i commenti in formato delta; il formato di scrittura dei campi `DATE`, `DATETIME`, `LINK`, `GENERIC_ENTITY_LIST` e `DELTA_AREA`; `get_by_client_uid` su un post appena creato, anche in bozza. Un esito che contraddice la spec la fa precisare prima di proseguire. | RF-031 |
| 15-C41 | Su stdio, con un service account e almeno un gruppo acceso, il secondo avviso sullo standard error e in `get_current_identity` nomina i gruppi accesi. | RF-027a, RF-031 |
| 15-C42 | I test esistenti di `posts edit`, `posts workflow execute` e `posts workflow edit-screen` della CLI passano senza modifiche dopo lo spostamento della patch dei post nel modulo condiviso. | RF-021b |
| 15-C43 | `serve()` e `build_server()` accettano gruppi, allowlist, tetto e prova come argomenti, con la stessa validazione delle opzioni; senza argomenti nuovi si comportano come prima. | RF-027e, RF-031 |
| 15-C44 | La guida al server MCP, la guida al server di rete, `docs/cli.md`, `docs/index.md` e `README.md` descrivono gruppi, allowlist, tetto, prova, Markdown e avvertenze come in "Documentazione", senza numeri di versione, e `mkdocs build --strict` passa. | RF-031 |
| 15-C45 | Nei quattro strumenti con campi, un `DATETIME` in ISO 8601 con offset arriva a Interacta come epoch in millisecondi dello stesso istante, un `LINK` dato come URL arriva come `{"url": …}` e dato come oggetto con la sua `label`, un `DATE` `AAAA-MM-GG` arriva com'è; un URL senza schema `http`/`https` è rifiutato con `validation`. In `get_post_for_edit` e `get_workflow_screen` un `DATETIME` letto in epoch torna in ISO con offset e un `LINK` letto come oggetto torna come URL (senza etichetta) o come oggetto (con etichetta); rimandati tali e quali producono lo stesso corpo letto. | RF-031, RF-021d |
| 15-C46 | `create_post` con `draft` vero e senza un campo obbligatorio invia la creazione; `edit_post` su un post letto in bozza con un `null` su un campo obbligatorio invia la modifica con `draft: true`; nei due casi un campo sconosciuto, un tipo sbagliato o una voce inesistente restano rifiutati con `validation`. | RF-031 |
| 15-C47 | `get_workflow_screen` senza `operation_id` su un post con `can_edit_workflow_screen_data` falso restituisce lo stato corrente, nessun campo e la frase sullo screen non modificabile, senza chiedere lo screen a Interacta; `edit_workflow_screen` nello stesso caso risponde `validation` senza scrittura. | RF-031 |
| 15-C48 | `get_post_for_edit` e `get_workflow_screen` marcano con `notifies: true` i campi di persone con `sends_notifications` e con `creates_comment: true` i campi `DELTA_AREA` dello screen con `generate_post_comment`; le descrizioni di `create_post`, `edit_post`, `execute_workflow_operation` ed `edit_workflow_screen` dicono che le persone di quei campi sono avvisate e che quelle note diventano commenti del post. | RF-031 |

## Casi limite

- Lo stesso gruppo ripetuto in `--enable-writes`, o insieme a `--enable-task-writes` → accettato
  una volta sola (15-C03).
- `--write-communities` dato senza alcun gruppo, o con i soli task → accettato: limita i task
  (15-C14), nessun altro effetto.
- `--max-writes` o `--dry-run-writes` senza i gruppi `comments`, `posts`, `workflow` → accettati;
  il tetto non ha effetto, la prova vale per i task (15-C17).
- Un post o un task che non esiste, o che la persona non può leggere, quando il server rilegge la
  community per l'allowlist → `not_found` o `permission_denied` con la categoria della lettura,
  nessuna scrittura (15-C13, 15-C35).
- Il tetto raggiunto mentre una scrittura è in corso in un'altra chiamata della stessa sessione:
  le chiamate di una sessione passano una alla volta (RF-027a, RF-028d), quindi il conteggio
  non supera mai il tetto (15-C15).
- Una chiamata in prova con il tetto già raggiunto → risponde `write_limit_reached` come senza
  prova, perché lo strumento non potrebbe scrivere; la prova non consuma comunque il tetto
  (15-C15, 15-C17).
- `edit_post` su un post evento → Interacta lo rifiuta (`400`) o la lettura propedeutica dei post
  custom non lo restituisce; l'errore torna con la sua categoria, senza scrittura se nasce dalla
  rilettura (15-C35).
- `create_post` con `custom_fields` vuoto e campi obbligatori nella definizione → `validation`
  (15-C18); in bozza → la creazione parte (15-C46).
- `edit_post` con `draft` letto vero: niente controllo degli obbligatori e `draft: true` nel
  corpo, così la bozza resta bozza; Interacta stesso non controlla gli obbligatori con
  `draft: true` (15-C26, 15-C46).
- `DATETIME` con offset diverso da quello locale → convertito nell'istante giusto; in lettura
  torna con l'offset locale (15-C45).
- `custom_fields` con chiavi stringa che rappresentano interi (`"123"`), come in JSON → accettate
  come l'id intero del campo (15-C18).
- Markdown con sintassi mista o non chiusa (`**grassetto`) → testo letterale, nessun errore
  (15-C36).
- Una descrizione letta con menzioni: `get_post_for_edit` dà `formatting_lost: true`; un
  `edit_post` senza descrizione la rimanda com'è, menzioni comprese (15-C26, 15-C37).
- Transizione permessa che chiede uno screen e nessuno `screen_occ_token` passato → il server
  invia senza token e Interacta decide; l'errore torna con la sua categoria (15-C31).
- `edit_workflow_screen` su un post il cui stato non ha screen modificabile → `validation` "lo
  stato corrente non ha campi di screen modificabili", senza scrittura (15-C47).
- In rete, il client che si ricollega, o il ponte che apre una connessione nuova a ogni
  chiamata → il conteggio è della persona e non cambia (15-C16).
- Un `401` o il rinnovo del token che fallisce prima della scrittura → errore di autenticazione,
  non `unknown_outcome` (15-C35, come 14-C54 e 11).
- Limite di frequenza in rete (60 al minuto) → vale anche per le scritture, prima del tetto
  (RF-028e).

## Dati personali e segreti

- **Passano al tenant**: titolo, descrizione, testo dei commenti, valori dei campi custom e di
  screen, id di utenti e gruppi, generati o raccolti dal modello e scritti con l'identità della
  persona (su stdio quella del profilo, in rete quella di chi ha fatto il login); raggiungono le
  persone che Interacta notifica: le "Persone da notificare" del post e le persone dei campi con
`notifies` (15-C40). È un trattamento a carico di chi accende i gruppi: la
  guida lo dice.
- **Passano al client MCP e al fornitore del modello**: oltre alle letture di oggi, i dati
  modificabili dei post, gli screen del workflow e, in prova, il corpo che sarebbe inviato.
- **Mai nei log applicativi**: titoli, descrizioni, commenti, valori dei campi, corpi in prova.
  Nei log compaiono al più nomi degli strumenti, id e categorie di errore; in rete le persone con
  l'identificativo opaco.
- **Audit log della libreria**: le scritture vi passano come ogni richiesta, quando è attivo; in
  rete senza body (l'avvio con `audit_log_bodies` resta rifiutato); su stdio con i body solo se
  chi avvia il server ha acceso `audit_log_bodies` (eccezione documentata).
- **In memoria**: i contatori del tetto per processo (stdio) o per persona, indicizzati dal
  `sub` di Google (rete), fino alla fine del processo o alla pausa di `session_idle_timeout`;
  nessun dato su disco, nessun `sub` nei log.
- **Configurazione**: l'allowlist contiene solo id di community, non dati personali. Nessun
  elenco di persone.
- **`client_uid`**: identificativo casuale generato dal server, non personale.

## Requisiti nuovi

Id provvisori; entrano nel PRD con il task di chiusura, come sottorequisiti di RF-031.

- RF-031a. Accensione: gruppi `tasks`, `comments`, `posts`, `workflow` con `--enable-writes`
  (elenco), `--enable-task-writes` alias di `tasks`; su stdio solo da riga di comando o
  argomenti di `serve()`; in rete con opzione > `PYNTERACTA_MCP_*` > `[mcp_server]`; validi per
  tutte le persone; `comments`, `posts` e `workflow` richiedono l'allowlist.
- RF-031b. Difese sul server: allowlist di community per id (`--write-communities`), che se data
  vale anche per i task; tetto per sessione (`--max-writes`, predefinito 20) sulle scritture
  partite dei gruppi diversi da `tasks`, per processo su stdio e per persona in rete, azzerato
  dopo `session_idle_timeout` senza chiamate;
  modalità di prova (`--dry-run-writes`) su tutti i gruppi, con riletture vere, che restituisce
  metodo, percorso e corpo; validazione dei campi custom e di screen contro la definizione o lo
  screen prima dell'invio; nessuna difesa dipende dalla conferma del client.
- RF-031c. Strumenti: `get_post_capabilities` sempre attivo; `add_comment`; `create_post`
  (titolo, descrizione, campi custom, bozza), `edit_post` come patch con rilettura e token del
  modello, `get_post_for_edit`, `find_post_by_client_uid`; `execute_workflow_operation` sulle
  transizioni permesse, `edit_workflow_screen` come patch, `get_workflow_screen`. `client_uid`
  generato dal server per post e commenti.
- RF-031d. Testo in Markdown per descrizioni dei post, commenti e campi `DELTA_AREA`, convertito
  in delta nel sottoinsieme della spec 15; conversione inversa in lettura con
  `formatting_lost`.
- RF-031e. Errori delle scritture a gruppi: `write_not_allowed`, `write_limit_reached`;
  suggerimenti di `conflict` e `unknown_outcome` per strumento, con il `client_uid` dove c'è.

Precisati con il task di chiusura:

- RF-027b: 13 letture sempre attive (`get_post_capabilities`); `get_current_identity` con
  `write_groups`, `write_communities`, `dry_run`, `max_writes`, `writes_remaining` al posto di
  `task_writes_enabled`.
- RF-027c: il divieto di accendere le scritture da variabile d'ambiente o profilo vale per
  stdio; `--enable-task-writes` è l'alias del gruppo `tasks`; le descrizioni dei task dicono
  dove prendere gli id delle persone (ADR 0005).
- RF-027d: categorie `write_not_allowed` e `write_limit_reached`; suggerimenti per strumento.
- RF-027e: argomenti nuovi di `serve()` e `build_server()`.
- RF-028, RF-028a, RF-028f: il server di rete accetta i gruppi accesi; il rifiuto di
  `--enable-task-writes` cade; gli strumenti in rete sono quelli di stdio per la stessa
  combinazione di gruppi.
- §1: le scritture a gruppi sono realizzate. §2: le righe del client MCP e del gestore del
  server citano i gruppi, l'allowlist, il tetto e la prova. §6: voce sui contenuti scritti sul
  tenant per conto del modello (testo generato, identità della persona, notifiche) e sugli
  audit log. §7: la restrizione dei gruppi a un insieme di persone in rete, rimandata.
- `CLAUDE.md`: introduzione (scritture a gruppi realizzate) e mappa dei moduli (modulo della
  patch dei post, conversione Markdown, strumenti nuovi).

## Fuori ambito

- Post evento e partecipazione, osservatori, copia, upload e modifica degli allegati,
  pubblicazione programmata, menzioni via MCP: richiedono una spec che citi l'ADR 0003.
- Eliminazione dei post, marcatura per cancellazione, scritture dell'area admin, ricerca o
  elenchi di utenti e gruppi via MCP: richiedono un nuovo ADR.
- Visibilità, annuncio e stato iniziale del workflow in `create_post`; bozza in `edit_post`.
- Markdown nelle descrizioni dei task; Markdown oltre il sottoinsieme della spec.
- Restrizione dei gruppi accesi a un insieme di persone in rete: per una spec futura (§7).
- Tetto per i task.
- La lettura del form di creazione di una community (`get_for_create`): basta
  `get_post_definition`.
- Retry e risoluzione automatica dei conflitti (RNF-009, RF-025).
- Conferma imposta dal server (`requiresUserInteraction`, elicitation): scartata il 2026-11-29.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| `--enable-writes` con un elenco di gruppi; `--enable-task-writes` alias di `tasks` | Un flag per gruppo; elenco con `all` | Un'opzione sola, che non rompe l'uso di oggi; `all` accenderebbe con una parola anche ciò che non si è pensato |
| In rete accensione, allowlist, tetto e prova con le fonti delle altre impostazioni di rete; su stdio solo l'opzione | Solo l'opzione anche in rete; opzione e file senza variabili | Il servizio di rete si configura in un file gestito da chi lo amministra; su stdio resta il motivo di RF-027c (la configurazione del client non accende scritture) |
| L'allowlist, se data, vale anche per i task; obbligatoria solo per i gruppi nuovi | Mai per i task; obbligatoria per tutti | Una sola regola per chi la usa, senza rompere `--enable-task-writes` |
| Gruppi validi per tutte le persone in rete | Elenco di persone ammesse | Rimandato: metterebbe dati personali nella configurazione; il filtro resta l'app "Internal" e i permessi Interacta |
| Sessione del tetto: processo su stdio; in rete per persona, azzerata dopo `session_idle_timeout` senza chiamate (precisata durante il piano, 2026-12-02) | Sessione MCP del client (decisa nell'intervista); finestra mobile per persona; persona fino al riavvio; sessione Interacta della persona | La sessione MCP non regge tra le chiamate: il ponte apre un client nuovo per ogni richiesta inoltrata e il protocollo 2026-07-28 è senza stato, e le sessioni di fastmcp per quel protocollo le crea il modello stesso. Con la pausa un modello in ciclo resta fermo; la finestra mobile lo lascerebbe ripartire da solo; la sessione Interacta si azzera anche per il traffico degli altri |
| Tetto predefinito 20, task esclusi | 20 su tutti i gruppi; 50 | Nessun cambiamento per chi usa oggi le scritture dei task |
| Prova su tutti i gruppi, con riletture vere | Solo gruppi nuovi; senza riletture | Mostra il corpo esatto che partirebbe, patch comprese |
| `client_uid` generato dal server, con `find_post_by_client_uid` per i post | Solo un suggerimento; `client_uid` senza lettura | Rende verificabile una creazione dopo un esito sconosciuto senza ripeterla (RNF-009) |
| `get_post_for_edit` per l'`occ_token` | `occ_token` in `get_post`; token riletto da `edit_post` | Il dettaglio non ha il token; una seconda chiamata in `get_post` cambierebbe una lettura esistente; il token riletto toglierebbe la difesa sui conflitti |
| Markdown convertito in delta, sottoinsieme base più titoli, citazioni, codice in linea, elenchi annidati | Solo testo semplice; testo o delta | Il modello scrive Markdown con naturalezza e la formattazione dei post resta; il delta grezzo è fragile da produrre |
| Sintassi non supportata come testo letterale | Errore di validazione | Nessuna scrittura persa per un dettaglio di formattazione |
| Descrizione in lettura come Markdown dal delta con `formatting_lost` | Testo semplice; Markdown senza flag | Il modello sa quando riscrivere la descrizione perde formattazione |
| Markdown anche nei campi `DELTA_AREA` | Solo descrizione e commenti; anche i task | Coerenza tra i testi dei post, senza cambiare strumenti esistenti |
| `create_post`: titolo, descrizione, campi custom, bozza | Anche visibilità; senza bozza | La bozza permette di rivedere prima della pubblicazione; visibilità e annuncio allargano chi viene raggiunto |
| Screen delle transizioni ed `edit_workflow_screen`, come patch con token del modello | Solo transizioni; solo transizioni senza screen; sostituzione | Copre le pratiche che chiedono dati a ogni stato, senza azzerare i campi non indicati |
| Categorie d'errore nuove `write_not_allowed` e `write_limit_reached` | Riuso di `permission_denied` e `validation` | Il modello e la persona distinguono un limite del server da un permesso di Interacta |
| Verifiche sul campo come primo task della spec | Prima di approvare la spec | L'intervista non resta sospesa; un esito contrario fa precisare la spec, come per la spec 14 |
| Obbligatori non controllati in bozza (2026-12-02, dopo 15-C40) | Controllo anche in bozza | Interacta li controlla solo alla pubblicazione; un server più severo impedirebbe bozze che l'interfaccia permette |
| Citazione nel sottoinsieme anche se non resa (2026-12-02) | Toglierla, `>` letterale | Va e torna senza perdite; la guida dice che non si vede |
| `DATETIME` e `LINK` mostrati nella forma d'ingresso (2026-12-02) | Come li rilegge Interacta (epoch, oggetto) | Più leggibili per il modello e la persona, e si rimandano tali e quali; il server converte in scrittura |
| `FEEDBACK` rifiutato anche se Interacta lo scrive (2026-12-02) | Scriverlo entro i limiti dei metadati | Un voto di gradimento dato dal modello a nome della persona non ha senso; meno superficie |
| `notifies` e `creates_comment` nei campi letti (2026-12-02) | Solo nelle descrizioni | Il modello vede per ogni campo che la scrittura raggiunge altre persone, prima di chiedere conferma |

## Verifica manuale

- 15-C40: le verifiche sul campo richiedono il tenant di prova e un utente ordinario, e la resa
  del delta si giudica nell'interfaccia web; esiti in `specs/bozze/verifiche-spec-15.md`.
- 15-C44: oltre a `mkdocs build --strict`, la lettura delle pagine della guida per i contenuti
  richiesti (percorso consigliato e avvertenze), che un test non giudica.

## Domande aperte

Nessuna.
