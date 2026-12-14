# Piano 21 – Facciate del workflow in capabilities e risultati

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Le cinque proprietà nuove nascono nelle facciate che già esistono (`PostCapabilities` in
`models/facade/posts.py`; `PostForEdit`, `WorkflowScreen` e `WorkflowOperationResult` in
`models/facade/posts_write.py`) e avvolgono negli oggetti della spec 20 (`WorkflowState`,
`WorkflowTransition`, da `models/facade/communities.py`, che importa solo i modelli generati:
nessun ciclo di import) gli stessi DTO che le proprietà vecchie restituiscono già: la proprietà
nuova legge la vecchia senza avviso, così elementi, ordine e scarti coincidono per costruzione e
il `raw` di ogni facciata è proprio il DTO di prima. Le proprietà vecchie restano con il loro
corpo di oggi, preceduto da una riga che chiama un helper privato nuovo,
`warn_deprecated(old, new)`, che emette il `DeprecationWarning` con un messaggio in inglese che
comincia con `pynteracta: ` e punta a chi chiama. La CLI cambia solo i nomi letti; il server MCP
smette di leggere i dizionari grezzi e legge le facciate, con due piccoli helper che riproducono
alla lettera le regole di oggi sugli stati vuoti; l'unica differenza visibile è che gli
elementi delle transizioni che non sono oggetti, oggi resi come voci con tutti i campi nulli,
sono saltati (21-C10). La configurazione di pytest trasforma in errore
ogni `DeprecationWarning` il cui messaggio comincia con `pynteracta`. Prima di toccare il codice,
test di caratterizzazione fissano l'output di CLI e server MCP nei casi che oggi non sono coperti.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/models/facade/_deprecation.py` | nuovo | `warn_deprecated(old: str, new: str) -> None`: `warnings.warn(f"pynteracta: {old} is deprecated, use {new}; it will be removed in a future release", DeprecationWarning, stacklevel=3)` (livello 1 l'helper, 2 la proprietà, 3 chi la legge). Privato, fuori da `__all__`; docstring in italiano |
| `src/pynteracta/models/facade/posts.py` | modificato | `PostCapabilities.workflow_transitions` (nuova, `list[WorkflowTransition]`); il corpo di oggi di `workflow_permitted_operations` passa in un metodo privato `_permitted_operations()`, usato dalla nuova senza avviso e dalla vecchia dopo `warn_deprecated("PostCapabilities.workflow_permitted_operations", "PostCapabilities.workflow_transitions")`; docstring della vecchia con `.. deprecated::` |
| `src/pynteracta/models/facade/posts_write.py` | modificato | `PostForEdit.workflow_state`, `WorkflowScreen.workflow_state`, `WorkflowOperationResult.new_state` (da `self._state`, `None` se manca) e `WorkflowOperationResult.new_transitions` (da un `_permitted_operations()` privato con il corpo di oggi); le quattro vecchie chiamano `warn_deprecated` e poi restituiscono come oggi; docstring con `.. deprecated::`; docstring del modulo aggiornata |
| `src/pynteracta/api/posts_write.py` | modificato | docstring di `execute_workflow_operation`: gli `operation_id` si leggono da `PostCapabilities.workflow_transitions` |
| `src/pynteracta/cli/posts.py` | modificato | `posts capabilities`: `workflow_operations` letto da `workflow_transitions` (`id`, `name`) |
| `src/pynteracta/cli/posts_write.py` | modificato | righe di `get-for-edit` e `workflow-screen` da `workflow_state`, riga di `workflow-execute` da `new_state` e `new_transitions`; `_state_name()` legge già `name` da un oggetto qualsiasi e non cambia |
| `src/pynteracta/mcp_server/results.py` | modificato | `_operation(transition: WorkflowTransition)` (id, name, `to_state`, `has_screen`) al posto della lettura da dizionario; `_transition_state(state)` (stato di una transizione: `None` se manca o se l'oggetto arrivato non ha nessun campo, letto con `raw.model_dump(exclude_unset=True)`) e `state_entry(state)` (stato corrente o nuovo: `None` se manca, altrimenti `workflow_state(state.raw)`, come oggi); `post_capabilities()` da `capabilities.workflow_transitions`, `workflow_operation()` da `done.new_state` e `done.new_transitions`. `workflow_state(value)` resta per gli altri usi (post, task) |
| `src/pynteracta/mcp_server/tools_posts.py` | modificato | `get_workflow_screen`: `"state": results.state_entry(screen.workflow_state)` |
| `pyproject.toml` | modificato | `[tool.pytest.ini_options]`: `filterwarnings = ["error:pynteracta:DeprecationWarning"]` (la parte del messaggio è un'espressione regolare ancorata all'inizio; il filtro per modulo non serve, perché l'avviso è attribuito al file di chi chiama) |
| `tests/unit/test_facade_posts.py` | modificato | 21-C01, 21-C04, 21-C05, 21-C08 per `PostCapabilities`; il test 03-C15 passa a `workflow_transitions` (`to_state` al posto di `toState`) e un test nuovo fissa la vecchia con `pytest.warns` |
| `tests/unit/test_facade_posts_write.py` | modificato | 21-C02, 21-C03, 21-C04, 21-C05 per le altre tre facciate; i test esistenti delle proprietà vecchie passano alle nuove o, dove fissano la vecchia, si avvolgono in `pytest.warns` |
| `tests/unit/test_facade_deprecation.py` | nuovo | messaggio, categoria e posizione (`filename` uguale al file del test) dell'avviso; 21-C04, 21-C08 |
| `tests/unit/test_api_posts_write.py` | modificato | le asserzioni su `current_workflow_state`, `new_current_state`, `new_permitted_operations` passano ai nomi nuovi |
| `tests/unit/test_cli_posts_write.py`, `tests/unit/__snapshots__/test_cli_posts_write.ambr` | modificati | caratterizzazione: snapshot della tabella di `workflow-execute` e del suo `--full` (oggi solo "Approvato" nell'output); 21-C06 |
| `tests/unit/test_cli_posts.py` | modificato | 21-C06 su `posts capabilities` (snapshot esistenti invariati) |
| `tests/unit/test_mcp_server_read.py`, `tests/unit/test_mcp_server_posts.py` | modificati | caratterizzazione dei casi limite degli stati e delle transizioni, poi 21-C07 e 21-C10 |
| `tests/integration/test_posts_integration.py` | modificato | riga 183: `screen.workflow_state` (altrimenti con il filtro nuovo il test opt-in fallirebbe) |
| `docs/api/posts.md` | modificato | sezione "Workflow" con `workflow_transitions`, `from_state`, `to_state`, `new_state`, `new_transitions`; nota "Deprecated" (admonition `!!! warning "Deprecated"`) con la tabella dei cinque nomi vecchi e nuovi |

PRD (RNF-N1 diventa un RNF definitivo, precisazione di RF-021), PROGRESS (M45) e ROADMAP (riga)
si aggiornano nel task di chiusura e in `/sddpa:verifica`. `CLAUDE.md`, `README.md`,
`docs/index*.md` e `docs/api/tasks.md` (che documenta `Task.current_workflow_state`, fuori
ambito) non cambiano; `docs/cli*.md` non cambia perché l'output della CLI non cambia.

## Modello dati e migrazioni

Nessuna modifica di dati né di modelli generati: lo swagger pinnato non cambia. Superficie
delle facciate dopo la spec:

```text
PostCapabilities
  workflow_transitions: list[WorkflowTransition]                         nuova
  workflow_permitted_operations: list[PostWorkflowDefinitionTransitionDTO1]   deprecata

WorkflowOperationResult
  new_state: WorkflowState | None                                        nuova
  new_transitions: list[WorkflowTransition]                              nuova
  new_current_state: PostWorkflowDefinitionStateDTO1 | None              deprecata
  new_permitted_operations: list[PostWorkflowDefinitionTransitionDTO1]   deprecata

PostForEdit, WorkflowScreen
  workflow_state: WorkflowState | None                                   nuova
  current_workflow_state: PostWorkflowDefinitionStateDTO1 | None         deprecata
```

## Flussi

```text
caps.workflow_transitions
  └─ [WorkflowTransition(dto) for dto in caps._permitted_operations()]   nessun avviso

caps.workflow_permitted_operations
  ├─ warn_deprecated("PostCapabilities.workflow_permitted_operations",
  │                  "PostCapabilities.workflow_transitions")
  │     └─ warnings.warn("pynteracta: ... is deprecated, use ...; it will be removed
  │                       in a future release", DeprecationWarning, stacklevel=3)
  └─ caps._permitted_operations()                                        come oggi

server MCP, get_post_capabilities
  └─ results.post_capabilities(post_id, caps)
       └─ [_operation(t) for t in caps.workflow_transitions]
            └─ {"id", "name", "to_state": _transition_state(t.to_state), "has_screen"}
```

Stati vuoti nel server MCP, oggi e dopo:

| Dove | Oggi | Dopo (stesso output) |
|---|---|---|
| `to_state` di una transizione (capabilities, risultato) | letto dal dizionario grezzo: `{}` o assente → `null` | `_transition_state`: `None` se manca o se `raw.model_dump(exclude_unset=True)` è vuoto, altrimenti `{"id", "name"}` |
| `state` del risultato e dello screen | letto dal DTO tipizzato: assente → `null`, `{}` → `{"id": null, "name": null}` | `state_entry`: `None` se manca, altrimenti `workflow_state(state.raw)` |

Nessun flusso di errore nuovo: le proprietà non fanno richieste e non sollevano eccezioni nuove.

## Interfaccia

Nessuna interfaccia utente nuova: comandi della CLI e strumenti MCP invariati (nomi, opzioni,
descrizioni, output). L'unico testo nuovo è il messaggio dell'avviso, in inglese come i messaggi
delle eccezioni della libreria, per esempio:

```text
pynteracta: PostCapabilities.workflow_permitted_operations is deprecated, use
PostCapabilities.workflow_transitions; it will be removed in a future release
```

## Configurazione

Nessuna variabile d'ambiente nuova. Solo il filtro degli avvisi di pytest in `pyproject.toml`.

## Sicurezza e dati personali

Nessun dato nuovo passa né si salva. Il messaggio dell'avviso contiene solo nomi di classi e di
proprietà, mai dati di Interacta. Non tocca log, transport, token o portachiavi; nessuna regola
non negoziabile è coinvolta.

## Test di caratterizzazione

Scritti e verdi prima di modificare il codice, sul comportamento di oggi.

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| CLI `posts workflow-execute` (`operation_result_row`) | la tabella completa (nuovo stato, transizioni permesse, `can_edit_screen_data`, `post_data_has_changed`, dati di screen) e l'output `--full`; oggi un test controlla solo che compaia "Approvato" | `test_execute_table_snapshot`, `test_execute_full_snapshot` con `syrupy`, in `test_cli_posts_write.py` |
| MCP `get_post_capabilities` (`results.post_capabilities`) | con una transizione il cui `toState` è `{}`, una senza `toState`, una con `screen` nullo e un elemento non oggetto (`null`): `to_state` `null` nei primi due casi, `has_screen` falso, e per l'elemento non oggetto una voce con tutti i campi nulli (comportamento di oggi, che 21-C10 cambia in T06) | `test_capabilities_edge_states` in `test_mcp_server_read.py` |
| MCP `execute_workflow_operation` (`results.workflow_operation`) | con `newCurrentState` `{}`: `state` è `{"id": null, "name": null}`; con `newCurrentState` assente: `state` `null`; transizioni con `toState` `{}` → `to_state` `null`, elemento non oggetto → voce con tutti i campi nulli (cambiato da 21-C10 in T06) | `test_execute_edge_states` in `test_mcp_server_posts.py` |
| MCP `get_workflow_screen` | con `currentWorkflowState` `{}`: `state` `{"id": null, "name": null}`; assente: `null` | `test_screen_edge_states` in `test_mcp_server_posts.py` |

Le facciate (`PostCapabilities`, `PostForEdit`, `WorkflowScreen`, `WorkflowOperationResult`), le
righe della CLI di `posts capabilities`, `get-for-edit` e `workflow-screen` (snapshot) e i casi
ordinari degli strumenti MCP hanno già test che ne fissano il comportamento: restano invariati
salvo il passaggio ai nomi nuovi dove leggono le proprietà deprecate.

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 21-C01 | `PostCapabilities.from_dict` sul fixture `get_post_capabilities_response.json`: `workflow_transitions` dà due `WorkflowTransition` (12 "Approva", 13 "Rifiuta") con `from_state`, `to_state` e `has_screen` uguali ai dati; senza `workflowPermittedOperations` e con `null` lista vuota | unitario |
| 21-C02 | `WorkflowOperationResult` sul fixture `execute_workflow_operation_response.json`: `new_state` è un `WorkflowState` (id, "Approvato"), `new_transitions` le transizioni nell'ordine; senza stato `None`, senza transizioni lista vuota | unitario |
| 21-C03 | `PostForEdit` (`post_for_edit_response.json`) e `WorkflowScreen` (risposta dello screen): `workflow_state` con id e "In revisione"; senza `currentWorkflowState` `None` | unitario |
| 21-C04 | per ognuna delle cinque proprietà vecchie, `pytest.warns(DeprecationWarning, match=<nome nuovo>)`: valore uguale a prima (tipo DTO generato, stessi id), `record[0].filename` uguale al file del test | unitario |
| 21-C05 | per ognuna delle cinque proprietà nuove, `warnings.catch_warnings(record=True)` con `simplefilter("always")`: nessun avviso; con una lista che contiene `null` e un numero, ids della nuova uguali a quelli della vecchia e `facade.raw == dto` elemento per elemento | unitario |
| 21-C06 | snapshot esistenti di `posts capabilities`, `get-for-edit`, `workflow-screen` e quelli nuovi di caratterizzazione di `workflow-execute` invariati dopo la modifica; il filtro di pytest (21-C08) fa fallire i test se un comando legge una proprietà deprecata | unitario (CLI) |
| 21-C07 | test esistenti e di caratterizzazione di `get_post_capabilities`, `execute_workflow_operation`, `get_workflow_screen` e `get_post_for_edit` invariati; il filtro di pytest copre l'assenza di avvisi | unitario (MCP) |
| 21-C08 | `pytest.raises(DeprecationWarning)` attorno alla lettura di `workflow_permitted_operations` senza `pytest.warns`: con il filtro della configurazione l'avviso diventa un'eccezione; un secondo test controlla che un `DeprecationWarning` con un messaggio che non comincia con `pynteracta` resti un avviso | unitario |
| 21-C09 | `uv run mkdocs build --strict` verde; `grep` in `docs/api/posts.md`: i nomi vecchi compaiono solo nella nota "Deprecated" | controllo di verifica (comando del progetto) |
| 21-C10 | i test di caratterizzazione di T01 su capabilities e risultato si aggiornano in T06: l'elemento non oggetto sparisce da `workflow_operations`, le altre voci restano uguali e nell'ordine | unitario (MCP) |

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Helper privato `warn_deprecated(old, new)` in `models/facade/_deprecation.py` | decoratore `typing_extensions.deprecated` (`warnings.deprecated` esiste solo da Python 3.13); `warnings.warn` ripetuto in ogni proprietà | Una riga per proprietà e un solo messaggio; nessuna dipendenza nuova da dichiarare; il decoratore sulle `property` è meno lineare (decisione del maintainer) |
| `stacklevel=3` fisso nell'helper | `stacklevel` passato da ogni proprietà | L'helper è chiamato solo dal corpo di una proprietà: la profondità è sempre la stessa, e 21-C04 la verifica |
| Proprietà nuove costruite dai DTO delle vecchie (metodo privato condiviso) | Costruirle dal `raw` con `_typed_items` di `communities.py` | Elementi, ordine, scarti e `raw` coincidono per costruzione (21-C05); un solo punto di rivalidazione per facciata |
| Messaggio in inglese con prefisso `pynteracta: ` e filtro `error:pynteracta:DeprecationWarning` | Messaggio in italiano; filtro per modulo | Come i messaggi delle eccezioni della libreria; il filtro per modulo non funziona perché l'avviso è attribuito a chi chiama, e i `:` del filtro separano i campi, quindi la regex si limita al prefisso `pynteracta` (decisione del maintainer) |
| Server MCP con due helper (`_transition_state`, `state_entry`) che riproducono le due regole di oggi sugli stati vuoti | Una sola regola (`null` per ogni stato vuoto) | La spec promette output identico; le due regole sono fissate dai test di caratterizzazione (decisione del maintainer) |
| Admonition `!!! warning "Deprecated"` in `docs/api/posts.md` | Sezione separata o pagina di migrazione | Cinque nomi, una sola pagina che li usa: la nota sta accanto agli esempi |

## Rischi

- Un avviso attribuito alla riga sbagliata (stacklevel) → 21-C04 controlla `filename` del
  record; un futuro chiamante indiretto dell'helper è escluso dalla sua docstring.
- Il filtro di pytest trasforma in errore anche gli avvisi di pynteracta provocati da test che
  leggono di proposito le proprietà vecchie → quei test usano `pytest.warns`, che ha la
  precedenza sul filtro.
- Una lettura delle proprietà deprecate dimenticata nella CLI o nel server MCP → il filtro di
  pytest fa fallire i test dei comandi e degli strumenti che la attraversano; `grep` dei cinque
  nomi vecchi in `src/` dopo il lavoro: devono comparire solo nelle loro definizioni.
- Output MCP diverso nei casi limite degli stati vuoti → test di caratterizzazione scritti prima.
- Il salto degli elementi non oggetto cambia l'output MCP in un caso limite → è l'unica
  differenza dichiarata (21-C10), con un commit `fix(mcp)` che la rende visibile nel CHANGELOG.
- Il test di integrazione opt-in che legge `current_workflow_state` fallirebbe con il filtro →
  aggiornato nello stesso task; si esegue solo con le credenziali del tenant.
