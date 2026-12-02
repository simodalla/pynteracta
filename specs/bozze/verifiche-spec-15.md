# Verifiche sul campo della spec 15

Le sei prove del task T01 di [tasks.md](../15-mcp-scritture-gruppi/tasks.md) (criterio 15-C40).
Gli esiti decidono la conversione Markdown ↔ delta (T04, T05), la validazione dei campi (T11) e
la lettura dei metadati di screen (T15, T16). Un esito che contraddice la spec la fa precisare,
con l'approvazione del maintainer, prima dei task che ne dipendono.

Stato: procedura scritta il 2026-12-02; prove **eseguite il 2026-12-02** (passi 1, 3,
4, 5, 6, e passo 2 dal maintainer): **T01 completo**.

In questo documento vanno solo esiti, stati HTTP, messaggi di errore di Interacta e id numerici
di community, post e campi: mai nomi, email, token o contenuti reali. Le risposte grezze salvate
dallo script (`plans/verifiche-15-out/`) restano locali.

## 0. Preparazione

- Utente ordinario: profilo `ordinario`, utente Interacta 4477 (lo stesso dell'ADR 0005), login
  Google dal browser rifatto il 2026-12-02. Prima della prova non poteva pubblicare in nessuna
  community (`communities list` vuoto) e vedeva in lettura 7 community di formazione.
- Community di prova **A** = 126, abilitata dal maintainer per l'utente 4477: campi custom
  `STRING`, `DELTA_AREA` e `GENERIC_ENTITY_LIST`, più `DATE`, `DATETIME`, `LINK`, `FEEDBACK` e
  `FLAG` (2004–2008) e poi `BIGINT`, `ENUM_LIST` e `TEXT_AREA` (2009, 2011, 2012) aggiunti dal
  maintainer durante le prove; nessun campo `INT`, `DECIMAL`, `ENUM`, `HIERARCHICAL_ENUM`;
  workflow 83 con 5 stati e transizioni con screen.
- Community **B** = 2 (formazione): l'utente vede i post, non pubblica né commenta.

Script: `plans/verifiche_spec_15.py` (fuori dal repository), più alcune chiamate dirette alla
libreria per i casi che lo script non copriva.

Post di prova creati: 24270 (pubblicato, con commento 45705 e risposta 45706, transizione
eseguita), 24271 (creato in bozza, **pubblicato** dalla modifica completa senza `draft`), 24272
(bozza senza campo obbligatorio), 24274 (creato in bozza per la prova di `draft`, poi
pubblicato).

## 1. Che cosa può fare l'utente ordinario

| Prova | Esito |
|---|---|
| Post pubblicato in A (`descriptionFormat: 1`, campo obbligatorio 2003 = voce 89) | `200`, post 24270 |
| Post in bozza in A | `200`, post 24271 |
| Commento in delta (`commentFormat: 1`) e risposta (`parentCommentId`) | `200`, commenti 45705 e 45706 |
| Modifica di un post di A rimandando tutto come letto | `200` |
| Transizione permessa con screen (5474) | `200`, nuovo stato e nuove transizioni permesse nella risposta |
| Post in B (in bozza, per prudenza) | `403` `PermissionError`, corpo `{"errorCode": null, "message": null}` |
| Commento su un post di B (`can_add_comment: false`) | `403`, stesso corpo vuoto |
| Transizione non permessa (5476 dallo stato iniziale) | `400` `ValidationError`, `INVALID_VALUE` su `field: "transitionId"`; nessun cambio di stato |
| Screen di una transizione non permessa (`workflowOperationId=5476`) | `403`, corpo vuoto |

## 2. Notifiche

Esito riferito dal maintainer il 2026-12-02, dal comportamento di Interacta:

- Interacta notifica le **"Persone da notificare"** del post (gli osservatori, `watcherUserIds`
  in scrittura) per le scritture sul post: commenti, modifiche, transizioni;
- l'**autore** del post è inserito in automatico tra le "Persone da notificare": chi crea un
  post via MCP ne riceverà le notifiche successive;
- le persone scritte nei campi `GENERIC_ENTITY_LIST` di utenti con `sends_notifications: "true"`
  (per esempio "Assegnatari" negli screen) sono avvisate, e con `extends_post_visibility` il post
  si apre loro;
- i campi `DELTA_AREA` degli screen con `generate_post_comment: "true"` generano un **commento
  del post** a ogni transizione o modifica dello screen (visti i commenti 45707 e 45708), con le
  notifiche di un commento.

| Scrittura | Chi riceve la notifica |
|---|---|
| Commento, risposta | le "Persone da notificare" del post |
| Post creato (pubblicato o in bozza) | l'autore entra tra le "Persone da notificare"; gli strumenti della spec non aggiungono osservatori |
| Post modificato | le "Persone da notificare" del post |
| Transizione, modifica dello screen | le "Persone da notificare" del post (anche per il commento generato dalle note), più le persone dei campi con `sends_notifications` |

Per la guida (T20): una scrittura via MCP raggiunge le "Persone da notificare" del post e le
persone scritte nei campi che notificano; il modello non aggiunge osservatori, perché nessuno
strumento della spec li scrive.

## 3. Resa del delta

Parte oggettiva (eseguita): il delta della descrizione e quello del commento 45705 si rileggono
**identici** a quelli inviati, con tutti gli attributi del campione (`header` 1 e 2, `bold`,
`italic`, `link`, `code`, `list` `bullet`/`ordered` con `indent: 1`, `blockquote`). Interacta
non scarta né normalizza nulla. La descrizione si rilegge come stringa JSON `{"ops": [...]}`;
il commento come `commentDelta` (stringa) più `commentPlainText`.

Parte visiva: schermate del post 24270 e del commento 45705 aperto ("Mostra di più")
nell'interfaccia web, 2026-12-02, fornite dal maintainer. Post e commento si rendono allo
stesso modo.

| Elemento | Post | Commento (formato `1`) |
|---|---|---|
| Paragrafo | reso, su una riga propria | reso |
| A capo (due righe) | reso, due righe; nessuna spaziatura in più tra paragrafi, quindi paragrafo e a capo si vedono uguali | come nel post |
| Grassetto | reso | reso |
| Corsivo | reso | reso |
| Link | reso (blu, sottolineato) | reso |
| Puntato, livelli 1 e 2 | reso, con rientro del secondo livello | reso |
| Numerato, livelli 1 e 2 | reso: `1.` al primo livello, `a.` al secondo | reso, uguale |
| Titolo 1 | reso, grande e in grassetto | reso |
| Titolo 2 | reso, quasi uguale al titolo 1 | reso |
| Citazione | **non resa**: compare come un paragrafo normale, senza rientro né barra | **non resa**, come nel post |
| Codice in linea | reso, a spaziatura fissa | reso |

Altre osservazioni dalla schermata:

- la risposta 45706 mostra il commento padre citato, poi il proprio testo;
- la transizione compare nel flusso dei commenti come scheda "stato di partenza → stato di
  arrivo" con il testo della nota di screen (la nota `DELTA_AREA` resa con il grassetto): il
  "commento generato" del passo 2 è questa scheda, e conta nel numero dei commenti (4);
- il campo di catalogo "Priorità" mostra l'etichetta della voce, gli "Assegnatari" la persona.

## 4. Formato di scrittura dei campi e campi omessi

| Tipo | Accettato | Rifiutato | Forma riletta |
|---|---|---|---|
| `DELTA_AREA` (campo custom 1999) | stringa `{"ops": [...]}` con `deltaAreaFormat: 1` e anche senza; testo semplice con `deltaAreaFormat: 2` | – | stringa JSON della **sola lista** `[...]`, senza l'oggetto `ops`; il testo semplice diventa un delta con uno spazio a larghezza zero prima dell'a capo finale |
| `DELTA_AREA` (campo di screen 5238) | `{"ops": [...]}` con `deltaAreaFormat: 1` | – | come sopra |
| `GENERIC_ENTITY_LIST` di catalogo (2000, 2001, 2003) | lista di id di voci, lista vuota | id che non è una voce del catalogo: `400` `INVALID_VALUE`, `field: "value[0].catalog"`, con `customFieldId` ed `externalId` | lista di oggetti voce |
| `GENERIC_ENTITY_LIST` di post (2002) | lista vuota | id che non è un post della community collegata: `400` `INVALID_VALUE`, `field: "post.id"` | – |
| `GENERIC_ENTITY_LIST` di utenti (1998, screen 5237) | lista di id utente | – | lista di oggetti utente completi (nome, email…) |
| `DATE` (2004) | stringa `AAAA-MM-GG`; epoch in millisecondi, letto come giorno **UTC** (23:30 UTC del giorno 1 → giorno 1, anche se in Italia è già il 2) | data-ora ISO con `Z` o con offset, `gg/mm/aaaa`, data inesistente (`2026-02-30`): `400` `INVALID_VALUE`, `field: "column_2004"` | stringa `AAAA-MM-GG` |
| `DATETIME` (2005) | **solo** epoch in millisecondi (intero) | ISO 8601 con offset, con `Z`, con millisecondi, senza offset, sola data: tutti `400` `INVALID_VALUE`, `field: "column_2005"` | epoch in millisecondi |
| `LINK` (2006) | **oggetto** `{"url": …, "label": …}`, `label` facoltativa | stringa URL, testo non URL, URL senza schema: `400` `INVALID_FORMAT`, `field: "column_2006"` | oggetto `{"label": …, "url": …}` (`label: null` se non data) |
| `FEEDBACK` (2007, 0–5, passo 1) | intero; anche un decimale (`2.5`), il passo non è controllato | valore oltre il massimo: `400` `MAX_VALUE` | numero (`3.0`) |
| `FLAG` (2008) | `true`, `false` | stringa `"true"`, intero `1`: `400` `INVALID_VALUE` | booleano |
| `BIGINT` (2009) | intero, anche negativo e oltre 2^53 (riletto esatto) | stringa numerica, decimale: `400` `INVALID_VALUE` | intero |
| `ENUM_LIST` (2011, voci nei `enumValues` della definizione, non in un catalogo) | lista di id di voci, lista vuota | id singolo, lista di oggetti: `400` `INVALID_VALUE`; voce inesistente: `400` `ENUM_VALUE_INVALID` | lista di **id** (non oggetti) |
| `TEXT_AREA` (2012) | stringa, con a capo; stringa vuota | intero: `400` `INVALID_VALUE` | stringa così com'è (una stringa delta resta testo) |

| Omissione | Esito |
|---|---|
| `edit-post` con il solo titolo | `400` `REQUIRED_FIELD` su `field: "description"`: la descrizione va sempre inviata |
| `edit-post` con titolo e descrizione, senza `customData` né `visibility` | `200`; campi custom e visibilità **restano come prima** |
| `edit-post-workflow-screen-data` con un solo campo | `200`; gli altri campi dello screen **restano come prima** |
| `edit-post` e `edit-post-workflow-screen-data` con un `occToken` vecchio | `409` `ConcurrencyError` |
| `edit-post` con `customData` parziale (una chiave assente) | `200`; il campo assente **resta com'era** |
| `edit-post` con un campo a `null` | `200`; il campo **si svuota** |
| `edit-post` con un campo `TEXT_AREA` a stringa vuota | `200`; il campo si svuota (`""`) |
| `edit-post` **senza `draft`** su un post in bozza | `200`; il post **viene pubblicato** (`draft` riletto `false`), e gli obbligatori si controllano (`400` `REQUIRED_FIELD` se mancano) |
| `edit-post` con `draft: true` su un post in bozza | `200`; resta in bozza e gli obbligatori **non** si controllano |
| `edit-post` con `draft: true` su un post pubblicato | `400` `ALREADY_PUBLISHED` su `field: "draft"` |
| `edit-post-custom-data` su una bozza | resta in bozza |

Obbligatorietà:

| Prova | Esito |
|---|---|
| Post **pubblicato** senza il campo obbligatorio 2003 | `400` `REQUIRED_FIELD`, `field: "column_2003"`, con `customFieldId`, `externalId` e `validationTypeId: 1` |
| Post **in bozza** senza il campo obbligatorio | `200` (post 24272): in bozza Interacta non controlla gli obbligatori |
| `edit-post-custom-data` su una bozza con l'obbligatorio a lista vuota | `200` |
| `edit-post` senza `draft` su una bozza senza l'obbligatorio | `400` `REQUIRED_FIELD` (la richiesta la pubblicherebbe) |
| `edit-post` con `draft: true` su una bozza senza l'obbligatorio | `200`, resta in bozza |

## 5. Metadati dei campi di screen

| Domanda | Esito |
|---|---|
| Chiavi di `screen.fieldMetadatas` | `id`, `label`, `type`, `required`, `metadata`, `validations`, `enumValues`, `searchable`, `sortable`; **nessun** `readonly` |
| Codifica del tipo | numero, come in `post-definition` (11 = `DELTA_AREA`, 15 = `GENERIC_ENTITY_LIST`) |
| Catalogo di un campo | `metadata.catalog_id` (stringa) con `metadata.generic_entity_list_config_id = "communication.catalog"`; gli altri valori visti sono `communication.post` (con `community_id`) e `core.user` |
| Altre fonti | `post-definition` contiene `workflowDefinition.transitions[].screen.fieldMetadatas` (stessa forma) e `workflowDefinition.screenFieldMetadatas` (con `readonly`, senza `required`) |
| Screen dello stato corrente senza `operation_id` | `403` quando `canEditWorkflowScreenData` è `false` (stato iniziale, senza screen); dopo la transizione lo stato ha lo screen della transizione che lo ha raggiunto e la lettura riesce |
| Forma di `screenData` | per id del campo (stringa); liste per `GENERIC_ENTITY_LIST`, stringa delta per `DELTA_AREA`, `null` se vuoto |

Fixture anonimizzata per T15 e T16: da `plans/verifiche-15-out/screen-24270-op5474-*.json`, con
etichette e valori sostituiti, in `tests/fixtures/payloads/` (la prepara Claude, senza copiarne i
contenuti reali).

## 6. Ricerca per `client_uid`

| Prova | Esito |
|---|---|
| Post pubblicato appena creato | `200`, trovato (24270) |
| Post in bozza appena creato | `200`, trovato (24271) |
| `client_uid` sconosciuto | `404` `NotFoundError`, corpo `null` |

## Pulizia

Dopo i passi 2 e 3, eliminare i post 24270, 24271, 24272 e 24274 dall'interfaccia web o con
`uv run pynteracta --profile ordinario posts delete <post>`.

## Conclusioni

Confermano la spec: commenti in delta e risposte; creazione anche in bozza; ricerca per
`client_uid` (anche in bozza, `404` per uno sconosciuto); delta conservato senza perdite;
`409` sul token vecchio; transizione non permessa rifiutata da Interacta senza scrittura; i
rifiuti per permesso sono `403` con corpo vuoto.

Da precisare nella spec prima dei task che ne dipendono:

1. **Cataloghi come `GENERIC_ENTITY_LIST`.** Nella community di prova le voci di catalogo,
   i post collegati e le persone sono tutti campi di tipo 15, distinti da
   `metadata.generic_entity_list_config_id`; il catalogo sta in `metadata.catalog_id`. La spec
   lega "id del catalogo" e "voce di catalogo inesistente" a `ENUM`/`HIERARCHICAL_ENUM`: vanno
   estesi a `GENERIC_ENTITY_LIST` di catalogo. Per quelli di post e di utenti il server non ha
   un elenco da controllare: si valida la forma (lista di interi) e il resto lo dice Interacta.
2. **Campi di persone.** Un `GENERIC_ENTITY_LIST` `core.user` con `sends_notifications` ed
   `extends_post_visibility` notifica la persona e le apre il post: va detto nella guida e nella
   descrizione degli strumenti, e le fonti degli id di persona sono quelle di `_PEOPLE` (ADR
   0005).
3. **Obbligatori in bozza.** Interacta non li controlla per le bozze. La spec (15-C18) li
   controlla in creazione sui valori passati: va deciso se il server MCP segue Interacta (nessun
   controllo in bozza) o resta più severo.
4. **`DELTA_AREA` riletto come lista.** La forma riletta è `[...]`, non `{"ops": [...]}`: la
   conversione in Markdown (T05) e la base delle patch devono accettare le due forme; per la
   scrittura basta `{"ops": [...]}` con `deltaAreaFormat: 1`.
5. **Screen dello stato corrente.** Senza screen modificabile la lettura risponde `403`, non uno
   screen vuoto: `get_workflow_screen` senza `operation_id` deve tradurre il caso (per esempio
   leggendo prima `canEditWorkflowScreenData`), invece di un errore di permesso.
6. **Note di screen che diventano commenti.** I campi con `generate_post_comment` creano un
   commento del post: una transizione o una modifica dello screen con note scrive anche un
   commento visibile a tutti, da dire nelle descrizioni del gruppo `workflow`.
7. **Patch e bozze.** `edit-post` richiede sempre la descrizione; i campi custom assenti dal
   corpo (o da `customData`), la visibilità e i campi dello screen omessi restano come sono;
   `null` svuota un campo. **`edit-post` senza `draft` pubblica una bozza**: la patch deve
   rimandare `draft: true` quando il post letto è in bozza, e non inviarlo per un post
   pubblicato (`ALREADY_PUBLISHED`). Con `draft: true` Interacta non controlla gli obbligatori.
8. **Citazione non resa.** Interacta conserva `blockquote` ma l'interfaccia web lo mostra
   come un paragrafo normale. La spec può tenerla nel sottoinsieme (va e torna senza perdite) e
   dire nella guida che non si vede, oppure toglierla e trattare `>` come testo letterale.
9. **`DATETIME` e `LINK` non si scrivono come la spec presume.** `DATETIME` accetta solo
   l'epoch in millisecondi e rifiuta ogni forma ISO; `LINK` accetta solo l'oggetto
   `{"url", "label"}` e rifiuta la stringa. La spec dice che "il server fa la conversione":
   quindi il server MCP converte la data-ora ISO con offset in epoch (millisecondi) e l'URL in
   `{"url": …}`, e la validazione dell'input resta quella della spec. Va precisato nella spec
   (forma di scrittura verso Interacta) e in T11. `DATE` si scrive come `AAAA-MM-GG`, già come
   nella spec; l'epoch va evitato perché Interacta lo legge in UTC.
10. **Forma riletta.** `DATETIME` torna in epoch e `LINK` come oggetto: per "campi in forma di
    scrittura" in `get_post_for_edit` e `get_workflow_screen` va deciso se mostrarli al modello
    come Interacta li rende (epoch, oggetto) o nella forma d'ingresso degli strumenti (ISO con
    offset, URL), che è più leggibile e si rimanda tale e quale. La seconda è coerente con lo
    scopo di quei due strumenti.
11. **`FEEDBACK` e `FLAG`.** `FLAG` vuole un booleano vero, come la spec. `FEEDBACK` è
    scrivibile (numero entro il massimo dei metadati); la spec lo rifiuta come "campo non
    scrivibile da questo server": la scelta resta valida, ma Interacta lo permetterebbe.
12. **Tipi verificati e non visti.** `BIGINT`, `ENUM_LIST` e `TEXT_AREA` si scrivono come la
    spec presume (intero, lista di id, stringa). Le voci di `ENUM_LIST` stanno nei `enumValues`
    della definizione, non in un catalogo: la validazione della voce usa quelle, senza
    `CatalogCache`, e Interacta rifiuta una voce inesistente con `ENUM_VALUE_INVALID`. `INT`,
    `DECIMAL`, `ENUM` e `HIERARCHICAL_ENUM` restano senza verifica sul campo; per analogia `ENUM`
    e `HIERARCHICAL_ENUM` hanno le voci nei `enumValues`.
