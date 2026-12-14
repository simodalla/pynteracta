# Task 21 – Facciate del workflow in capabilities e risultati

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: un test nuovo si scrive prima del codice e fallisce per il motivo giusto; i test
di caratterizzazione (T01) nascono verdi sul codice di oggi e restano verdi, senza modifiche,
fino alla fine. Ogni test porta `# criterio: 21-Cmm` sulla riga sopra. Si committa con i cinque
controlli bloccanti verdi e la copertura ≥ 85 %, totale e per file toccato. Messaggi
Conventional Commits in italiano, con l'id del task: `feat(models):` per i task che aggiungono
le proprietà nuove (la spec esce come minor, 0.22.0, senza `BREAKING CHANGE`), `fix(mcp):` per
T06, che salta negli strumenti MCP gli elementi non oggetto delle transizioni (21-C10),
`refactor(…):` per i cambi interni senza effetti visibili, `test:` per i task di soli test, `docs:` per i soli
documenti. Dopo T02 il filtro di pytest è attivo: un task che depreca una proprietà migra nello
stesso commit ogni lettura di quella proprietà in `src/` e nei test, altrimenti la suite fallisce.

## Elenco

### [x] T01 – Caratterizzazione di CLI e server MCP

- Criteri: prepara 21-C06, 21-C07
- Dipende da: nessuno
- Test:
  - `tests/unit/test_cli_posts_write.py`: `test_execute_table_snapshot` e
    `test_execute_full_snapshot` (tabella e `--full` di `posts workflow-execute` sul fixture
    `execute_workflow_operation_response.json`), snapshot nuovi in
    `__snapshots__/test_cli_posts_write.ambr`;
  - `tests/unit/test_mcp_server_read.py`: `test_capabilities_edge_states` (transizione con
    `toState` `{}`, una senza `toState`, una con `screen` nullo, un elemento non oggetto);
  - `tests/unit/test_mcp_server_posts.py`: `test_execute_edge_states` (`newCurrentState` `{}`
    e assente, transizioni con `toState` `{}`) e `test_screen_edge_states`
    (`currentWorkflowState` `{}` e assente)
- Passi:
  1. scrivere i test sul codice di oggi, con i valori del piano ("Stati vuoti nel server
     MCP"): verdi senza modifiche a `src/`;
  2. commit `test: caratterizzazione di workflow-execute e degli stati vuoti negli strumenti
     MCP (21-T01)`.

### [x] T02 – Helper di deprecazione e filtro di pytest

- Criteri: 21-C04 (messaggio, categoria, posizione), 21-C08 (filtro)
- Dipende da: nessuno
- Test: `tests/unit/test_facade_deprecation.py` (nuovo): una classe di prova con una proprietà
  che chiama `warn_deprecated("Old.name", "Old.new_name")`; letta dentro `pytest.warns`:
  categoria `DeprecationWarning`, messaggio uguale a quello del piano, `filename` del record
  uguale al file del test; letta senza `pytest.warns`: `pytest.raises(DeprecationWarning)` (il
  filtro della configurazione); `warnings.warn("other", DeprecationWarning)` resta un avviso
  (`pytest.warns` lo cattura, nessuna eccezione con `catch_warnings` e il filtro attivo)
- Passi:
  1. scrivere i test (rossi: il modulo non esiste);
  2. creare `src/pynteracta/models/facade/_deprecation.py` con `warn_deprecated` (privato,
     `stacklevel=3`, docstring in italiano che lo riserva al corpo di una proprietà);
  3. aggiungere `filterwarnings = ["error:pynteracta:DeprecationWarning"]` a
     `[tool.pytest.ini_options]` in `pyproject.toml`;
  4. commit `refactor(models): helper dei DeprecationWarning e filtro di pytest (21-T02)`.

### [x] T03 – `PostCapabilities.workflow_transitions`

- Criteri: 21-C01, 21-C04, 21-C05, 21-C06 (`posts capabilities`), 21-C08
- Dipende da: T02
- Test: `tests/unit/test_facade_posts.py`: 21-C01 (fixture: 12 "Approva", 13 "Rifiuta" con
  `from_state`, `to_state`, `has_screen`; assente e `null` → lista vuota); 21-C04 (la vecchia
  dentro `pytest.warns(match="PostCapabilities.workflow_transitions")`, stessi DTO di prima);
  21-C05 (nessun avviso dalla nuova; con `null` e un numero nella lista stessi id della vecchia
  e `raw` uguale al DTO); 21-C08 (lettura della vecchia senza `pytest.warns` →
  `pytest.raises(DeprecationWarning)`); il test 03-C15 passa a `workflow_transitions`
  (`to_state` al posto di `toState`); snapshot di `posts capabilities` invariati
- Passi:
  1. scrivere i test (rossi);
  2. in `models/facade/posts.py`: `_permitted_operations()` privato con il corpo di oggi,
     `workflow_transitions`, la vecchia con `warn_deprecated` e `.. deprecated::`;
  3. `cli/posts.py` (`posts capabilities`) legge `workflow_transitions`; docstring di
     `execute_workflow_operation` in `api/posts_write.py` con il nome nuovo;
  4. commit `feat(models): PostCapabilities.workflow_transitions con WorkflowTransition,
     workflow_permitted_operations deprecata (21-T03)`.

### [x] T04 – `WorkflowOperationResult.new_state` e `new_transitions`

- Criteri: 21-C02, 21-C04, 21-C05, 21-C06 (`posts workflow-execute`), 21-C07
  (`execute_workflow_operation`, stato)
- Dipende da: T01 (snapshot e casi limite), T02
- Test: `tests/unit/test_facade_posts_write.py`: 21-C02 (fixture: `new_state` "Approvato",
  `new_transitions` nell'ordine; senza stato `None`, senza transizioni lista vuota); 21-C04 per
  `new_current_state` e `new_permitted_operations`; 21-C05 per le due nuove; le asserzioni
  esistenti su `new_current_state` e `new_permitted_operations` in
  `test_facade_posts_write.py` e `test_api_posts_write.py` passano ai nomi nuovi; snapshot e
  casi limite di T01 invariati
- Passi:
  1. scrivere i test (rossi);
  2. in `models/facade/posts_write.py`: `new_state`, `new_transitions` (da un
     `_permitted_operations()` privato), le due vecchie con `warn_deprecated` e
     `.. deprecated::`;
  3. `cli/posts_write.py` (`operation_result_row`) legge `new_state` e `new_transitions`;
     `mcp_server/results.py`: helper `state_entry(state)` e `workflow_operation()` legge
     `done.new_state` (le transizioni restano lette dal `raw` fino a T06);
  4. commit `feat(models): WorkflowOperationResult.new_state e new_transitions con le facciate,
     new_current_state e new_permitted_operations deprecate (21-T04)`.

### [x] T05 – `workflow_state` di `PostForEdit` e `WorkflowScreen`

- Criteri: 21-C03, 21-C04, 21-C05, 21-C06 (`posts get-for-edit`, `posts workflow-screen`),
  21-C07 (`get_workflow_screen`)
- Dipende da: T01, T02, T04 (`state_entry`)
- Test: `tests/unit/test_facade_posts_write.py`: 21-C03 ("In revisione" per entrambe; senza
  `currentWorkflowState` `None`); 21-C04 per le due `current_workflow_state`; 21-C05 per le due
  nuove; le asserzioni esistenti su `current_workflow_state` in `test_facade_posts_write.py` e
  `test_api_posts_write.py` passano a `workflow_state`; snapshot di `get-for-edit` e
  `workflow-screen` e casi limite di `get_workflow_screen` (T01) invariati
- Passi:
  1. scrivere i test (rossi);
  2. in `models/facade/posts_write.py`: `workflow_state` in `PostForEdit` e `WorkflowScreen`,
     le due `current_workflow_state` con `warn_deprecated` e `.. deprecated::`; docstring del
     modulo aggiornata;
  3. `cli/posts_write.py` (righe di `get-for-edit` e `workflow-screen`) legge
     `workflow_state`; `mcp_server/tools_posts.py` (`get_workflow_screen`) usa
     `results.state_entry(screen.workflow_state)`;
     `tests/integration/test_posts_integration.py` riga 183 passa a `workflow_state`;
  4. commit `feat(models): workflow_state di PostForEdit e WorkflowScreen con WorkflowState,
     current_workflow_state deprecata (21-T05)`.

### [x] T06 – Transizioni dalle facciate nel server MCP

- Criteri: 21-C07, 21-C10
- Dipende da: T01, T03, T04
- Test: i test di caratterizzazione di T01 su capabilities e risultato si aggiornano per 21-C10
  (l'elemento non oggetto sparisce, le altre voci uguali e nell'ordine): rossi prima della
  modifica; gli altri test di `get_post_capabilities` ed `execute_workflow_operation`
  invariati; `get_post_for_edit` invariato (non legge le proprietà toccate); `grep` dei cinque
  nomi deprecati in `src/`: solo nelle loro definizioni
- Passi:
  1. in `mcp_server/results.py`: `_operation(transition: WorkflowTransition)` e
     `_transition_state(state)` come da piano; `post_capabilities()` da
     `capabilities.workflow_transitions`, `workflow_operation()` da `done.new_transitions`;
  2. eseguire i test MCP: verdi, con i soli aggiornamenti di 21-C10;
  3. commit `fix(mcp): transizioni dalle facciate del workflow, elementi non oggetto saltati
     (21-T06)`.

### [x] T07 – Chiusura: documentazione e PRD

- Criteri: 21-C09
- Dipende da: T03, T04, T05, T06
- Test: `uv run mkdocs build --strict` verde; `grep` in `docs/api/posts.md`: i cinque nomi
  vecchi compaiono solo nella nota "Deprecated"
- Passi:
  1. `docs/api/posts.md`, sezione "Workflow": esempio e testo con `workflow_transitions`,
     `from_state`, `to_state`, `new_state`, `new_transitions`; admonition
     `!!! warning "Deprecated"` con la tabella dei cinque nomi vecchi e nuovi;
  2. PRD: RNF-N1 entra come RNF-015 (politica di deprecazione); RF-021 precisato (stati e
     transizioni dei post letti con `WorkflowState` e `WorkflowTransition`, nomi vecchi
     deprecati); riga nella "Storia del documento";
  3. commit `docs: facciate del workflow nella documentazione e RNF-015 nel PRD (21-T07)`.

### [x] T08 – Test della documentazione del workflow

- Criteri: 21-C09
- Dipende da: T07
- Test: `tests/unit/test_docs_snippets.py`, `test_posts_page_documents_workflow_facades`: in
  `docs/api/posts.md` compaiono `workflow_transitions`, `new_state`, `new_transitions`,
  `workflow_state` e la nota `!!! warning "Deprecated"`; i cinque nomi vecchi compaiono solo
  dentro la nota. Aggiunto dalla verifica: 21-C09 non aveva un test con il marker. Poiché la
  pagina è già aggiornata da T07, il test si dimostra rosso sulla versione di
  `docs/api/posts.md` precedente a T07
- Passi:
  1. scrivere il test e controllarne la logica sulla pagina precedente a T07 (rossa);
  2. commit `test: documentazione delle facciate del workflow (21-T08)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 21-C01 | T03 |
| 21-C02 | T04 |
| 21-C03 | T05 |
| 21-C04 | T02, T03, T04, T05 |
| 21-C05 | T03, T04, T05 |
| 21-C06 | T01, T03, T04, T05 |
| 21-C07 | T01, T04, T05, T06 |
| 21-C08 | T02, T03 |
| 21-C09 | T07, T08 |
| 21-C10 | T06 |
