# 21 – Facciate del workflow in capabilities e risultati

Stato: approvata
Branch: `m45_capabilities_workflow_facciata`
Requisiti del PRD: RF-021, RF-007, RF-027b, RNF-003
Dipende da: spec 03 (chiusa): capabilities del post, letture propedeutiche e transizioni di
workflow; spec 20 (chiusa): facciate `WorkflowState` e `WorkflowTransition`. Chiude il
follow-up della M44 (`PROGRESS.md`)

## Scopo

Chi usa la libreria legge le transizioni permesse e lo stato del workflow di un post con le
facciate della spec 20, le stesse di `PostWorkflowDefinition`, invece che con i DTO generati.
Le proprietà di oggi restano e funzionano come prima, con un avviso di deprecazione che indica
il nome nuovo: chi aggiorna la libreria non si rompe, e ha il tempo di migrare.

## Comportamento attuale

- `PostCapabilities.workflow_permitted_operations` (capabilities di un post) restituisce le
  transizioni permesse come DTO generati (`PostWorkflowDefinitionTransitionDTO1`), con gli
  attributi in camelCase di Interacta (`toState`, `fromState`, `externalId`, `screen`).
- Il risultato di una transizione (`WorkflowOperationResult`) restituisce con
  `new_permitted_operations` le transizioni ora permesse (DTO generati) e con
  `new_current_state` il nuovo stato (`PostWorkflowDefinitionStateDTO1`).
- I dati per la modifica di un post (`PostForEdit`) e i dati dello screen di una transizione
  (`WorkflowScreen`) restituiscono con `current_workflow_state` lo stato corrente come DTO
  generato.
- La spec 20 ha introdotto le facciate `WorkflowState` (`id`, `name`, `external_id`,
  `initial`, `terminal`, `deleted`, `metadata`, `raw`) e `WorkflowTransition` (`id`, `name`,
  `external_id`, `from_state`, `to_state`, `has_screen`, `raw`), usate solo dalla definizione
  dei post.
- La CLI legge da queste proprietà solo id e nome; il server MCP legge transizioni e stati in
  parte dal DTO grezzo (`raw`) e in parte da `current_workflow_state`.
- Nella libreria non esiste ancora nessuna proprietà deprecata.

## Comportamento

### Proprietà nuove

| Facciata | Proprietà nuova | Restituisce | Affianca |
|---|---|---|---|
| `PostCapabilities` | `workflow_transitions` | `list[WorkflowTransition]` | `workflow_permitted_operations` |
| `WorkflowOperationResult` | `new_transitions` | `list[WorkflowTransition]` | `new_permitted_operations` |
| `WorkflowOperationResult` | `new_state` | `WorkflowState \| None` | `new_current_state` |
| `PostForEdit` | `workflow_state` | `WorkflowState \| None` | `current_workflow_state` |
| `WorkflowScreen` | `workflow_state` | `WorkflowState \| None` | `current_workflow_state` |

Le liste contengono le transizioni nell'ordine di Interacta; un elemento che non è un oggetto è
saltato, senza errore, esattamente come lo saltano oggi le proprietà vecchie. Una lista assente
o nulla dà una lista vuota; uno stato assente, nullo o che non è un oggetto dà `None`. Il `raw`
di ogni facciata è il DTO generato che la proprietà vecchia restituisce per lo stesso elemento.
Le proprietà nuove non emettono avvisi.

### Proprietà deprecate

Le cinque proprietà della colonna "Affianca" restano: restituiscono lo stesso tipo e gli stessi
valori di oggi. A ogni lettura emettono un `DeprecationWarning` che nomina la proprietà vecchia
e la nuova (per esempio: `workflow_permitted_operations` è deprecata, usare
`workflow_transitions`) e dice che sarà rimossa in una versione futura, senza promettere quale.
L'avviso punta alla riga di chi chiama, non all'interno della libreria. Le docstring delle
proprietà vecchie lo dicono con `.. deprecated::` e il nome nuovo.

La rimozione delle proprietà vecchie è fuori ambito: la fa una spec a parte, non prima della
minore successiva a quella che rilascia questa spec.

### Chiamanti interni

- **CLI**: i comandi `posts capabilities`, `posts get-for-edit`, `posts workflow-screen` e
  `posts workflow-execute` leggono transizioni e stati dalle proprietà nuove. Il loro output
  (tabella, `--output`, `--full`, `--fields`, `--export`) non cambia.
- **Server MCP**: gli strumenti `get_post_capabilities`, `execute_workflow_operation`,
  `get_workflow_screen` e `get_post_for_edit` leggono transizioni e
  stati dalle facciate (proprietà nuove), non più dal DTO grezzo né dalle proprietà deprecate.
  Il loro output non cambia: stesse chiavi, stessi valori, con una sola eccezione. Oggi un
  elemento delle transizioni che non è un oggetto (per esempio `null` o un numero), in
  `get_post_capabilities` e in `execute_workflow_operation`, diventa una voce con tutti i campi
  nulli (`id`, `name`, `to_state` nulli, `has_screen` falso), che non si può eseguire; dopo la
  spec quell'elemento è saltato, come lo saltano le facciate, e le altre voci restano
  nell'ordine.
- **Test**: un `DeprecationWarning` emesso da pynteracta fuori da un `pytest.warns` fa fallire
  la suite. I test delle proprietà vecchie attendono l'avviso.

### Documentazione

`docs/api/posts.md` usa i nomi nuovi negli esempi e nel testo (attributi `from_state`,
`to_state` al posto di `fromState`, `toState`) e ha una nota "Deprecated" con la
corrispondenza tra nomi vecchi e nuovi. Il cambiamento è un `feat` senza `BREAKING CHANGE`:
il CHANGELOG generato riporta la deprecazione.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 21-C01 | Quando le capabilities di un post portano delle transizioni permesse, `workflow_transitions` restituisce una `WorkflowTransition` per ciascuna, nell'ordine di Interacta, con `id`, `name`, `from_state`, `to_state` e `has_screen` uguali ai dati della risposta; senza transizioni (assenti o nulle) restituisce una lista vuota. | RF-021, RNF-003 |
| 21-C02 | Quando il risultato di una transizione porta il nuovo stato e le transizioni ora permesse, `new_state` restituisce un `WorkflowState` con `id` e `name` della risposta e `new_transitions` una `WorkflowTransition` per transizione, nell'ordine di Interacta; senza stato `new_state` è `None`, senza transizioni `new_transitions` è una lista vuota. | RF-021, RNF-003 |
| 21-C03 | Quando i dati per la modifica di un post o i dati dello screen portano lo stato corrente, `workflow_state` restituisce un `WorkflowState` con `id` e `name` della risposta; senza stato restituisce `None`. | RF-021, RNF-003 |
| 21-C04 | Per ciascuna delle cinque proprietà deprecate, la lettura restituisce lo stesso tipo e gli stessi valori di prima (DTO generati) ed emette un `DeprecationWarning` il cui messaggio nomina la proprietà nuova e la cui posizione è il file di chi chiama. | RF-021, RNF-N1 |
| 21-C05 | Le cinque proprietà nuove non emettono avvisi; con una lista che contiene elementi che non sono oggetti, proprietà nuova e vecchia restituiscono gli stessi elementi nello stesso ordine, e il `raw` di ogni facciata è uguale al DTO della proprietà vecchia. | RNF-003 |
| 21-C06 | L'output di `posts capabilities`, `posts get-for-edit`, `posts workflow-screen` e `posts workflow-execute`, in tabella e con `--full`, è uguale a prima (snapshot e test esistenti invariati) e nessuno dei quattro comandi emette un `DeprecationWarning`. | RF-021 |
| 21-C07 | L'output degli strumenti MCP `get_post_capabilities`, `execute_workflow_operation`, `get_workflow_screen` e `get_post_for_edit` è uguale a prima (test esistenti e di caratterizzazione invariati, salvo il caso di 21-C10) e nessuno emette un `DeprecationWarning`. | RF-027b |
| 21-C08 | Un test che legge una proprietà deprecata senza `pytest.warns` fallisce per il `DeprecationWarning` emesso da pynteracta (configurazione di pytest). | RNF-N1 |
| 21-C09 | `uv run mkdocs build --strict` passa; `docs/api/posts.md` non nomina più le proprietà deprecate negli esempi e riporta la corrispondenza tra nomi vecchi e nuovi in una nota "Deprecated". | RNF-N1 |
| 21-C10 | Quando le transizioni lette da Interacta (capabilities o risultato di una transizione) contengono elementi che non sono oggetti, `get_post_capabilities` ed `execute_workflow_operation` li saltano: `workflow_operations` contiene solo le transizioni che sono oggetti, nell'ordine di Interacta, e nessuna voce con `id` nullo nata da un elemento non oggetto. | RF-027b |

## Casi limite

- Capabilities senza `workflowPermittedOperations` o con `null` → lista vuota da entrambe le
  proprietà (21-C01, 21-C04).
- Elementi della lista che non sono oggetti (per esempio `null` o un numero) → saltati da
  entrambe le proprietà, gli altri nell'ordine (21-C05); saltati anche negli strumenti MCP,
  che oggi ne fanno voci con tutti i campi nulli (21-C10).
- Transizione senza `fromState` o `toState` → `from_state` o `to_state` `None` (21-C01).
- Risultato di transizione senza `newCurrentState` → `new_state` `None` e `new_current_state`
  `None` con avviso (21-C02, 21-C04).
- Community senza workflow: `PostForEdit` senza `currentWorkflowState` → `workflow_state`
  `None` (21-C03).
- Lettura ripetuta di una proprietà deprecata → un avviso a ogni lettura; il filtro predefinito
  di Python lo mostra una volta per riga di chi chiama (21-C04).

## Dati personali e segreti

Nessun dato nuovo: le proprietà espongono gli stessi dati di stati e transizioni che la
libreria legge già. Il messaggio dell'avviso contiene solo nomi di proprietà, mai dati di
Interacta.

## Requisiti nuovi

- **RNF-N1** (provvisorio, non funzionale). Una proprietà o un metodo pubblico della libreria
  che deve cambiare tipo o nome passa da una deprecazione: il nome nuovo arriva accanto al
  vecchio, il vecchio continua a funzionare come prima ed emette un `DeprecationWarning` che
  indica il nome nuovo, la documentazione lo segnala, e la rimozione passa da una spec non
  prima della minore successiva al rilascio della deprecazione. La suite di test fallisce se
  il codice di pynteracta usa un proprio nome deprecato.

## Fuori ambito

- La rimozione delle cinque proprietà deprecate: spec a parte, non prima della minore
  successiva.
- `Task.current_workflow_state` (facciata dei task), che restituisce un altro DTO di stato
  (`PostWorkflowDefinitionStateDTO`): da valutare in un follow-up.
- `WorkflowScreen.screen` e gli altri DTO generati restituiti dalle facciate dei post
  (`content_data`, `post`, `comment`…): restano come sono.
- Il swagger pinnato e i modelli generati: non cambiano.
- `README.md` e `docs/index.md`: la superficie (gruppi di endpoint, scritture, auth) non cambia.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Proprietà nuove accanto alle vecchie, con deprecazione delle vecchie (opzione C) | Cambio diretto del tipo in una minore pre-1.0 con `BREAKING CHANGE`; sola proprietà nuova senza deprecazione; inoltro dei nomi camelCase dalla facciata a `raw` | Nessuna rottura per chi usa la libreria, un solo nome a regime; l'inoltro è opaco e invisibile a ty |
| Ambito esteso a `PostForEdit.current_workflow_state` e `WorkflowScreen.current_workflow_state` | Lasciarle a un follow-up | Stesso problema e stessa facciata: una sola deprecazione coerente per stati e transizioni dei post |
| Nomi `workflow_transitions`, `new_transitions`, `new_state`, `workflow_state` | `permitted_transitions`, `new_permitted_transitions`, `new_workflow_state`, `current_state` | Coerenti con `PostWorkflowDefinition.transitions` e con i nomi delle facciate; brevi |
| `DeprecationWarning` | `FutureWarning` | Avviso per sviluppatori: visibile in pytest e con `-W default`, non disturba chi usa la CLI |
| Rimozione non prima della minore successiva, con una spec, senza versione nel messaggio | Rimozione alla 1.0; versione fissa (0.23.0) nel messaggio | Lascia tempo di migrare senza legarsi a un numero di versione che può cambiare |
| Il server MCP legge stati e transizioni solo dalle facciate | Migrare solo `current_workflow_state` e lasciare le letture dal `raw` | Una sola via di lettura, meno codice su dizionari grezzi; output invariato salvo gli elementi non oggetto |
| Negli strumenti MCP gli elementi non oggetto delle transizioni sono saltati (correzione decisa in implementazione, T01) | Conservare le voci con tutti i campi nulli, lasciando il server MCP sul `raw` per le transizioni | Una voce senza id non si può eseguire né mostrare in modo utile; il test di caratterizzazione ha mostrato che oggi l'output le contiene, contro quanto la spec dava per scontato |
| `DeprecationWarning` di pynteracta come errori nei test | Test mirati per ogni chiamante | Garanzia globale che CLI, server MCP ed esempi testati non usino nomi deprecati |
| Comunicazione con docstring, nota nel sito e commit `feat` senza `BREAKING CHANGE` | Solo docstring e avviso | Chi legge il sito o il CHANGELOG vede la deprecazione prima che diventi una rottura |

## Verifica manuale

Nessuna.

## Domande aperte

Nessuna.
