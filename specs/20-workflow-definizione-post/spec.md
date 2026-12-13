# 20 – Workflow nella definizione dei post

Stato: approvata
Branch: `m44_workflow_definizione_post`
Requisiti del PRD: RF-007, RF-006, RF-027b, RF-015, RNF-003; riconfermati dal maintainer il
2026-12-13 per la parte che la spec tocca
Dipende da: spec 03 (chiusa): filtri sui campi di workflow e scritture del workflow; spec 11
(chiusa): strumento MCP `get_post_definition`; spec 15 (chiusa): i campi delle schermate letti
con la codifica dei tipi dei campi custom. Lascia pronto per la spec 04 di `pynteracta-dtm`
("Catalogo del datamart", `catalog fields --labels`), che usa id, etichetta e tipo dei campi
delle schermate

## Scopo

Chi usa la libreria legge in forma tipizzata il workflow della definizione dei post di una
community: i campi delle schermate (id, etichetta, tipo), gli stati e le transizioni, con la
stessa ergonomia dei campi custom, senza aprire il DTO grezzo. La CLI e il server MCP mostrano
le stesse informazioni, e la convalida dei filtri sui campi delle schermate controlla
finalmente i campi delle schermate.

## Comportamento attuale

- La definizione dei post (`client.communities.post_definition(id)` e, per più community,
  `post_definitions(ids).definitions`) espone in forma tipizzata i campi custom
  (`field_definitions`, con id, nome, etichetta, tipo come `FieldType` più `type_raw`, valori
  enumerativi…), gli hashtag e `custom_fields_enabled`. Il workflow è raggiungibile solo da
  `raw.workflowDefinition`, un modello generico (`RootModel[Any]`): chi lo vuole legge un
  dizionario a mano.
- La CLI `communities post-definition <id>` elenca solo i campi custom; nessun comando mostra
  campi delle schermate, stati o transizioni della definizione.
- Lo strumento MCP `get_post_definition` restituisce `community_id`, `fields` (campi custom) e
  `workflow_states` (id e nome di ogni stato, letti dal dizionario grezzo); non i campi delle
  schermate.
- La convalida dei filtri (`validate_field_filters`, usata da `posts.list_in_community` e
  `iterate_in_community` con `validate_with=` e da `posts list --validate`) controlla i filtri
  sui campi delle schermate (`screen=True`, `--screen-field-filter`) contro i **campi custom**:
  l'id di un vero campo di schermata è rifiutato come inesistente, l'id di un campo custom passa.
  È un difetto: il PRD (RF-006) promette la convalida dei filtri di workflow contro la
  definizione dei post.

## Comportamento

### Libreria

La definizione dei post espone due nuove proprietà; tutto il resto resta com'è.

- `workflow` restituisce la facciata del workflow (`PostWorkflowDefinition`) quando la
  definizione ne porta uno, altrimenti `None`. La facciata espone:
  - `id`, `title`, `empty` (il valore di Interacta, `None` se manca);
  - `screen_fields`: i campi delle schermate, nell'ordine di Interacta, come
    `WorkflowScreenFieldDefinition`;
  - `states`: gli stati, nell'ordine di Interacta, come `WorkflowState`;
  - `transitions`: le transizioni, nell'ordine di Interacta, come `WorkflowTransition`;
  - `raw`: il modello generato tipizzato del workflow, via di fuga documentata.
- `workflow_screen_fields` è una scorciatoia: gli stessi campi di `workflow.screen_fields`, o
  una lista vuota se il workflow manca.

Le facciate degli elementi:

- **Campo di schermata** (`WorkflowScreenFieldDefinition`): `id`, `label`, `type` (un
  `FieldType`, la stessa codifica dei campi custom, oppure `None` se il valore manca o non è tra
  quelli noti), `type_raw` (il numero dato da Interacta, anche se sconosciuto), `enum_values`
  (i valori ammessi come `FieldEnumValue`: id, etichetta, external id, parent ids, eliminato;
  lista vuota se non ce ne sono) e `raw`. Le altre informazioni del campo (campo padre, sola
  lettura, ricercabile, ordinabile, visibilità, external id, metadati) restano in `raw`.
- **Stato** (`WorkflowState`): `id`, `name`, `external_id`, `initial` (stato iniziale),
  `terminal`, `deleted`, `metadata`, ciascuno `None` se Interacta non lo manda, e `raw`.
- **Transizione** (`WorkflowTransition`): `id`, `name`, `external_id`, `from_state` e
  `to_state` (come `WorkflowState`, `None` se mancano), `has_screen` (vero se la transizione
  porta uno screen, falso altrimenti) e `raw`. Lo screen completo resta in `raw`.

Le quattro facciate si importano da `pynteracta.models` e da `pynteracta.models.facade`, come
le facciate già esistenti della definizione dei post.

Dati incompleti: un workflow assente, nullo o che non è un oggetto dà `workflow` `None` e
`workflow_screen_fields` vuoto; un workflow con `empty` vero dà comunque la facciata, con le
liste che Interacta manda (di solito vuote). Un elemento delle liste (campi, stati,
transizioni) che non è un oggetto è saltato, senza errore; gli altri restano nell'ordine.

`PostDefinitionMap.definitions` restituisce definizioni con le stesse proprietà, per ogni
community.

### Convalida dei filtri sui campi delle schermate

Con `screen=True` (filtri `screenFieldFilters`), `validate_field_filters` controlla ogni filtro
contro i campi delle schermate del workflow della definizione, con le stesse regole dei campi
custom: l'id della colonna deve esistere tra i campi delle schermate; dove l'abbinamento tra
tipo del campo e `type_id` del filtro è confermato, deve corrispondere; per i campi
enumerativi i parametri devono essere id di valori ammessi (gli eliminati solo con
`allow_deleted_enum_values`). Se la definizione non ha workflow, ogni filtro sui campi delle
schermate è rifiutato come colonna inesistente. L'errore resta `ValidationError` e dice che il
campo non è tra i campi delle schermate del workflow. La convalida dei filtri sui campi custom
(`screen=False`) non cambia.

In CLI questo vale per `posts list --screen-field-filter … --validate`: un filtro non valido
termina con il codice 6 (`EXIT_VALIDATION`) senza chiamare l'elenco, come oggi per i campi
custom.

### CLI

Nuovo comando `pynteracta communities workflow COMMUNITY_ID [--show fields|states|transitions]`,
con `fields` come predefinito. Legge la definizione dei post della community (una richiesta) ed
elenca, attraverso il rendering comune (`--output`, `--full`, `--fields`, `--export`,
`--export-format` compongono come negli altri comandi):

- `--show fields`: una riga per campo delle schermate, colonne `id`, `label`, `type` (il nome
  del `FieldType`, o il numero se il tipo non è noto);
- `--show states`: una riga per stato, colonne `id`, `name`, `initial`, `terminal`;
- `--show transitions`: una riga per transizione, colonne `id`, `name`, `from_state`,
  `to_state` (i nomi degli stati, vuoti se mancano), `has_screen`.

Con `--full` ogni riga è l'elemento completo come lo dà Interacta. Se la community non ha
workflow, l'elenco è vuoto e il comando termina con 0. Un valore di `--show` diverso dai tre è
un errore d'uso (codice 2), prima di ogni richiesta. Help e messaggi in inglese, come il resto
della CLI. `communities post-definition` e `post-definitions` non cambiano.

### Server MCP

Lo strumento di lettura `get_post_definition` restituisce in più `workflow_screen_fields`: una
voce per campo delle schermate con `id`, `label` e `type` (nome del `FieldType` o numero, come
per `fields`). `community_id`, `fields` e `workflow_states` restano identici a oggi. Senza
workflow, `workflow_screen_fields` e `workflow_states` sono liste vuote. La descrizione dello
strumento cita i campi delle schermate. Lo strumento resta di sola lettura, nei due trasporti,
e il numero degli strumenti non cambia.

### Documentazione

Il sito documenta le nuove facciate nella pagina API delle community, il comando nuovo nella
pagina della CLI (inglese e italiano) e il campo nuovo di `get_post_definition` nella guida del
server MCP (inglese e italiano). README e home del sito non cambiano: non è un nuovo gruppo di
endpoint.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 20-C01 | Quando la definizione dei post porta un workflow con id, titolo, `empty`, due campi delle schermate, due stati e una transizione, `PostDefinition.workflow` restituisce un `PostWorkflowDefinition` con quei `id`, `title` ed `empty`, `screen_fields`, `states` e `transitions` delle lunghezze e nell'ordine dati, e `raw` tipizzato. | RF-007b, RNF-003 |
| 20-C02 | Un campo delle schermate con tipo noto (per esempio 7) dà `type` `FieldType.ENUM` e `type_raw` 7, con `id` e `label` dati; con tipo sconosciuto (per esempio 99) dà `type` `None` e `type_raw` 99; senza tipo, tutti e due `None`. I suoi `enum_values` sono `FieldEnumValue` con id, etichetta, external id, parent ids e `deleted`; senza valori la lista è vuota. | RF-007b |
| 20-C03 | Uno stato del workflow dà `id`, `name`, `external_id`, `initial` (da `initState`), `terminal`, `deleted` e `metadata` con i valori dati, e `None` per ciascuno che manca. | RF-007b |
| 20-C04 | Una transizione dà `id`, `name`, `external_id`, `from_state` e `to_state` come `WorkflowState` con i dati degli stati (o `None` se mancano), e `has_screen` vero quando porta uno screen e falso quando lo screen manca o è nullo. | RF-007b |
| 20-C05 | `PostDefinition.workflow_screen_fields` restituisce campi con gli stessi id, etichette e tipi di `workflow.screen_fields`, nello stesso ordine; senza workflow restituisce una lista vuota. | RF-007b |
| 20-C06 | Quando il workflow manca, è nullo o non è un oggetto, `workflow` è `None` e `workflow_screen_fields` è vuoto; quando ha `empty` vero, `workflow` è una facciata con `empty` vero. | RF-007b |
| 20-C07 | Un elemento di campi, stati o transizioni che non è un oggetto è saltato senza errore, e gli altri elementi restano nell'ordine dato. | RF-007b |
| 20-C08 | Le definizioni di `PostDefinitionMap.definitions` espongono `workflow` e `workflow_screen_fields` con gli stessi risultati di una definizione singola con gli stessi dati. | RF-007b |
| 20-C09 | `PostWorkflowDefinition`, `WorkflowScreenFieldDefinition`, `WorkflowState` e `WorkflowTransition` si importano da `pynteracta.models` e da `pynteracta.models.facade`. | RF-007b, RNF-003 |
| 20-C10 | `communities workflow <id>` senza `--show` fa una sola richiesta alla definizione dei post ed elenca i campi delle schermate con le colonne `id`, `label`, `type`, con il nome del tipo noto e il numero di quello sconosciuto; l'uscita è 0 (snapshot). | RF-007c, RF-015 |
| 20-C11 | `--show states` elenca gli stati con `id`, `name`, `initial`, `terminal`; `--show transitions` elenca le transizioni con `id`, `name`, `from_state` e `to_state` (nomi degli stati) e `has_screen` (snapshot). | RF-007c, RF-015 |
| 20-C12 | Con `--show` diverso da `fields`, `states`, `transitions` il comando termina con il codice 2 senza alcuna richiesta di rete. | RF-007c |
| 20-C13 | Quando la community non ha workflow, `communities workflow <id>` stampa un elenco vuoto e termina con 0, per ognuno dei tre `--show`. | RF-007c |
| 20-C14 | `communities workflow <id> --output json` restituisce le righe curate; con `--fields id,label` solo quelle colonne; con `--full` gli elementi completi; con `--export <file>.json` scrive le righe nel file. | RF-007c, RF-015 |
| 20-C15 | `get_post_definition` restituisce `workflow_screen_fields` con `id`, `label` e `type` (nome del tipo noto, numero come stringa di quello sconosciuto) per ogni campo delle schermate, e `community_id`, `fields` e `workflow_states` uguali a prima della spec per gli stessi dati. | RF-027b |
| 20-C16 | Per una community senza workflow `get_post_definition` restituisce `workflow_screen_fields` e `workflow_states` vuoti; la descrizione dello strumento nomina i campi delle schermate. | RF-027b |
| 20-C17 | `validate_field_filters(..., screen=True)` accetta un filtro sull'id di un campo delle schermate e rifiuta con `ValidationError` un filtro sull'id di un campo che esiste solo tra i campi custom; con una definizione senza workflow rifiuta ogni filtro. | RF-006e, RF-006 |
| 20-C18 | Con `screen=True`, un filtro su un campo delle schermate con `type_id` che non corrisponde all'abbinamento confermato, o con un parametro che non è un id di valore ammesso (o è eliminato, senza `allow_deleted_enum_values`), è rifiutato con `ValidationError`; con `allow_deleted_enum_values` il valore eliminato passa. | RF-006e |
| 20-C19 | `posts list --community <id> --screen-field-filter <colonna>:<tipo>:<valore> --validate` con una colonna che non è un campo delle schermate termina con il codice 6 e non chiama l'elenco; con un campo delle schermate valido chiama l'elenco e invia il filtro in `screenFieldFilters`. | RF-006e |
| 20-C20 | `validate_field_filters` con `screen=False` accetta e rifiuta gli stessi filtri di prima della spec: un id di un campo custom è accettato, un id che esiste solo tra i campi delle schermate è rifiutato. | RF-006 |

## Casi limite

- Workflow assente, nullo o non oggetto → `workflow` `None`, liste vuote (20-C06); in CLI
  elenco vuoto e uscita 0 (20-C13); in MCP liste vuote (20-C16).
- Workflow con `empty` vero → facciata presente con `empty` vero (20-C06).
- Elementi delle liste che non sono oggetti → saltati (20-C07).
- Tipo del campo sconosciuto o assente → `type` `None`, `type_raw` conservato (20-C02); in CLI
  e MCP il numero (20-C10, 20-C15).
- Transizione senza stato di partenza o di arrivo → `None`; in CLI nome vuoto (20-C04, 20-C11).
- Transizione con screen nullo → `has_screen` falso (20-C04).
- Valore di `--show` non valido → codice 2, nessuna richiesta (20-C12).
- Filtro sui campi delle schermate con definizione senza workflow → rifiutato (20-C17).
- Errori di Interacta (404 sulla community, 403, rete) → come per `communities
  post-definition`: l'errore tipizzato e il codice di uscita della CLI già in uso; in MCP la
  traduzione degli errori già in uso. Nessun comportamento nuovo, coperto dai test esistenti
  della lettura della definizione.

## Dati personali e segreti

Passano solo dati di configurazione della community: etichette dei campi, nomi di stati e
transizioni, valori enumerativi. Nessun dato personale, nessun segreto. La libreria non scrive
nulla di nuovo nei log; la richiesta è la stessa lettura della definizione dei post di oggi,
con la redazione del transport invariata. Niente viene salvato.

## Requisiti nuovi

- RF-007b (provvisorio). La definizione dei post espone il workflow in forma tipizzata:
  `PostDefinition.workflow` (`PostWorkflowDefinition` o `None`) con `id`, `title`, `empty`,
  `screen_fields` (`WorkflowScreenFieldDefinition`: id, etichetta, tipo come `FieldType` più
  `type_raw`, valori enumerativi), `states` (`WorkflowState`) e `transitions`
  (`WorkflowTransition`, con stati di partenza e di arrivo e `has_screen`), e la scorciatoia
  `PostDefinition.workflow_screen_fields`; un workflow assente dà `None` e liste vuote, gli
  elementi che non sono oggetti sono saltati.
- RF-007c (provvisorio). In CLI `communities workflow COMMUNITY_ID [--show
  fields|states|transitions]` elenca campi delle schermate, stati o transizioni della
  definizione dei post.
- RF-006e (provvisorio). La convalida dei filtri sui campi delle schermate
  (`screenFieldFilters`) controlla i campi delle schermate del workflow della definizione, non i
  campi custom.
- RF-027b (precisazione). `get_post_definition` restituisce anche `workflow_screen_fields`
  (id, etichetta, tipo).

## Fuori ambito

- `PostCapabilities.workflow_permitted_operations` resta una lista di DTO generati: passarla
  alla nuova facciata sarebbe un cambio incompatibile; eventualmente in una spec futura.
- Lo screen di una transizione (id, nome, campi) oltre a `has_screen`: resta in `raw`.
- Le altre proprietà del campo delle schermate (campo padre, sola lettura, ricercabile,
  ordinabile, visibilità, external id, metadati): restano in `raw`.
- Le transizioni nello strumento MCP: quelle eseguibili su un post le dà già
  `get_post_capabilities`.
- La convalida dei campi delle schermate nelle scritture MCP (spec 15), che legge già lo screen
  della transizione: non cambia.
- Rigenerazione dei modelli: lo swagger pinnato non cambia.
- README e home del sito.
- Il repository `pynteracta-dtm`.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Facciata del workflow (`PostDefinition.workflow`) più la scorciatoia `workflow_screen_fields` | Solo la proprietà diretta; solo la facciata | La facciata si estende a stati e transizioni senza moltiplicare proprietà `workflow_*`; la scorciatoia serve al caso più comune (`pynteracta-dtm`) |
| Tutto il workflow: campi, stati e transizioni | Solo i campi; campi e stati | Scelta del maintainer: una lettura completa del workflow in un colpo |
| Campo delle schermate con id, label, tipo, `type_raw` ed `enum_values` | Tutto il DTO; solo id, label, tipo | Il maintainer ha scelto il minimo; `enum_values` entra perché serve alla convalida dei filtri (20-C18) |
| Tipo come `FieldType` più `type_raw` | Un enum nuovo; solo il numero | Stessa codifica dei campi custom, già usata dal server MCP per i campi delle schermate (spec 15); `type_raw` per i valori futuri, come `PostFieldDefinition` |
| Stato con tutto il DTO | Solo id e nome | Pochi campi, tutti utili (iniziale, terminale) |
| Transizione essenziale: stati come facciate e `has_screen` | Anche id e nome dello screen; cambiare anche le capabilities | Lo screen completo è raro da leggere da qui; cambiare `workflow_permitted_operations` romperebbe chi lo usa |
| Nomi `PostWorkflowDefinition`, `WorkflowScreenFieldDefinition`, `WorkflowState`, `WorkflowTransition` | `WorkflowDefinition`, `WorkflowScreenField` | Paralleli a `PostDefinition` e `PostFieldDefinition`; non collidono con `WorkflowScreen` e `WorkflowOperationResult` già pubblici |
| Workflow assente o non oggetto → `None`; `empty` vero → facciata | Sempre una facciata | Distingue "nessun workflow" da "workflow vuoto" senza un controllo in più |
| Elementi non oggetto saltati | Errore di validazione | Come `workflow_permitted_operations`; una definizione parziale resta leggibile |
| CLI: un comando nuovo `communities workflow` con `--show` | Opzione su `post-definition`; tre comandi | Un solo comando, un solo elenco per volta come vuole il rendering comune; `post-definition` non cambia |
| Colonne CLI minime, nomi degli stati nelle transizioni | Id degli stati | Leggibili a colpo d'occhio; il resto con `--full` |
| MCP: solo `workflow_screen_fields` in più | Anche le transizioni | Le transizioni eseguibili le dà già `get_post_capabilities`; risultato ridotto (RF-027b) |
| La correzione della convalida dei filtri sui campi delle schermate entra in questa spec | Un bugfix separato; lasciarla | La nuova facciata è proprio ciò che serve per correggerla; un solo rilascio |
| Documentazione: API, CLI e guida MCP, in inglese e italiano | Solo API | Il sito è bilingue e i tre punti cambiano |

## Verifica manuale

Nessuna: tutti i criteri si dimostrano con test automatici (unit con dati finti, `respx` e
snapshot `syrupy`). La forma del workflow su un tenant reale si può osservare con i test di
integrazione opt-in, che non sono un criterio.

## Domande aperte

Nessuna.
