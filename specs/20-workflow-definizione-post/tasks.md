# Task 20 – Workflow nella definizione dei post

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: un test nuovo si scrive prima del codice e fallisce per il motivo giusto; i test
di caratterizzazione (T01) nascono verdi sul codice di oggi e restano verdi fino alla fine.
Ogni test porta `# criterio: 20-Cmm` sulla riga sopra. Si committa con i cinque controlli
bloccanti verdi e la copertura ≥ 85 %, totale e per file toccato. Messaggi Conventional Commits
in italiano, con l'id del task: `feat(<ambito>):` per i task che aggiungono interfaccia
pubblica (la spec esce come minor, 0.21.0), `fix(posts):` per la correzione della convalida,
`test:` per i task di soli test, `docs:` per i soli documenti. Fixture e test solo con dati
finti e generici, nessun dato reale di un ente.

## Elenco

### [x] T01 – Fixture del workflow e caratterizzazione della convalida

- Criteri: 20-C20; prepara 20-C17
- Dipende da: nessuno
- Test:
  - `tests/fixtures/payloads/post_definition_workflow.json` (nuovo, finto, come da piano:
    campi custom, workflow con tre campi delle schermate, tre stati, due transizioni e un
    elemento non oggetto per lista; gli id dei campi delle schermate diversi da quelli custom);
  - `tests/unit/test_facade_post_filters.py`: 20-C20 (`screen=False` sul fixture: id custom
    accettato, id che esiste solo tra le schermate rifiutato con il messaggio di oggi);
  - `tests/unit/test_api_posts.py`: caratterizzazione di `list_in_community(validate_with=…)`
    sui campi custom (filtro non valido → `ValidationError` e nessuna richiesta; valido → nel
    body in `postFieldFilters`)
- Passi:
  1. scrivere il fixture e i test sul codice di oggi: verdi senza modifiche a `src/`;
  2. commit `test: fixture del workflow e caratterizzazione della convalida dei filtri (20-T01)`.

### [x] T02 – Facciate di campo delle schermate, stato e transizione

- Criteri: 20-C02, 20-C03, 20-C04
- Dipende da: T01 (fixture)
- Test: `tests/unit/test_facade_communities.py`, classi `TestWorkflowScreenFieldDefinition`
  (tipo noto, sconosciuto, assente; `enum_values` come `FieldEnumValue`; lista vuota),
  `TestWorkflowState` (tutte le proprietà; stato minimo con `None`), `TestWorkflowTransition`
  (stati come facciate o `None`; `has_screen` con screen, screen nullo, chiave assente)
- Passi:
  1. scrivere i test (rossi: i nomi non esistono);
  2. in `models/facade/communities.py` aggiungere `WorkflowState`, `WorkflowTransition`,
     `WorkflowScreenFieldDefinition` con `raw` tipizzato e `from_raw`, docstring in italiano;
  3. commit `feat(models): facciate dei campi delle schermate, degli stati e delle transizioni
     del workflow (20-T02)`.

### [x] T03 – `PostWorkflowDefinition` e proprietà di `PostDefinition`

- Criteri: 20-C01, 20-C05, 20-C06, 20-C07, 20-C08, 20-C09
- Dipende da: T02
- Test: `tests/unit/test_facade_communities.py`, classi `TestPostWorkflowDefinition` (C01,
  C07), `TestPostDefinitionWorkflow` (C05, C06 parametrizzato su assente, `None`, `"x"`, `[1]`,
  `{"empty": true}`), `TestPostDefinitionMap` (C08); test di import dai due pacchetti (C09)
- Passi:
  1. scrivere i test (rossi);
  2. aggiungere l'helper interno `_typed_items`, `PostWorkflowDefinition` e le proprietà
     `PostDefinition.workflow` e `workflow_screen_fields`;
  3. esportare i quattro nomi da `models/facade/__init__.py` e `models/__init__.py`;
  4. commit `feat(models): workflow tipizzato nella definizione dei post (20-T03)`.

### [x] T04 – Convalida dei filtri sui campi delle schermate

- Criteri: 20-C17, 20-C18, 20-C19; 20-C20 resta verde
- Dipende da: T01, T03
- Test: `tests/unit/test_facade_post_filters.py` (C17: id delle schermate accettato, id solo
  custom e definizione senza workflow rifiutati con "workflow screen fields"; C18: `type_id`,
  enumerativi, eliminati con e senza flag); `tests/unit/test_api_posts.py` (C17 attraverso
  `list_in_community`); `tests/unit/test_cli_posts.py` (C19: codice 6 senza elenco, filtro
  valido nel body)
- Passi:
  1. scrivere i test (rossi sul codice di oggi: l'id delle schermate è rifiutato);
  2. in `post_filters.py` aggiungere il protocollo `_FilterableField`, scegliere i campi secondo
     `screen`, messaggio di colonna inesistente per le schermate; docstring aggiornata;
  3. controllare che `test_validate_covers_screen_filters` e i test esistenti restino verdi;
  4. commit `fix(posts): la convalida dei filtri sulle schermate usa i campi delle schermate
     del workflow (20-T04)`.

### [x] T05 – Comando `communities workflow`

- Criteri: 20-C10, 20-C11, 20-C12, 20-C13, 20-C14
- Dipende da: T03
- Test: `tests/unit/test_cli_communities.py`, classe `TestCommunitiesWorkflow` con snapshot
  nuovi in `__snapshots__/test_cli_communities.ambr` (tabella e JSON delle tre viste, `--show`
  non valido senza richieste, community senza workflow per le tre viste, `--fields`, `--full`,
  `--export`); gli snapshot esistenti non cambiano
- Passi:
  1. scrivere i test (rossi: il comando non esiste);
  2. in `cli/communities.py` aggiungere `WorkflowView(StrEnum)`, il comando `workflow` con
     `--show` e le opzioni comuni, le tre righe curate; help in inglese;
  3. generare gli snapshot nuovi con `--snapshot-update` e rileggerli;
  4. commit `feat(cli): comando communities workflow (20-T05)`.

### [x] T06 – Campi delle schermate in `get_post_definition`

- Criteri: 20-C15, 20-C16
- Dipende da: T03
- Test: `tests/unit/test_mcp_server_read.py` (C15 con il fixture; C16 senza workflow e
  descrizione dello strumento); il test 11-C15 si aggiorna solo per la chiave nuova
- Passi:
  1. scrivere i test (rossi);
  2. in `mcp_server/results.py` leggere `workflow_states` dalla facciata, aggiungere
     `workflow_screen_fields`, generalizzare `_field_type`;
  3. aggiornare `_GET_POST_DEFINITION` in `mcp_server/tools_read.py`;
  4. commit `feat(mcp): campi delle schermate del workflow in get_post_definition (20-T06)`.

### [x] T07 – Documentazione del sito

- Criteri: nessuno nuovo (documenta 20-C01…20-C19)
- Dipende da: T04, T05, T06
- Test: `uv run mkdocs build --strict` senza errori né avvisi; rilettura delle pagine
- Passi:
  1. `docs/api/communities.md`: sezione "Workflow of the post definition" con un esempio
     (`workflow_screen_fields`, `workflow.states`, `workflow.transitions`) e le quattro facciate
     tra i "Facade models";
  2. `docs/cli.md` e `docs/cli.it.md`: sezione `communities workflow` dopo
     `communities post-definitions`; nota in `--validate` sui filtri delle schermate;
  3. `docs/guides/mcp-server.md` e `.it.md`: riga di `get_post_definition`;
  4. commit `docs: workflow nella definizione dei post nel sito (20-T07)`.

### [x] T08 – Chiusura: PRD

- Criteri: nessuno nuovo (porta nel PRD i requisiti nuovi della spec)
- Dipende da: T07
- Test: rilettura; `uv run pre-commit run --all-files`
- Passi:
  1. PRD: RF-007b, RF-007c, RF-006e (con "*(Spec 20, <data>.)*"), precisazione di RF-027b
     (`workflow_screen_fields`), voce nella "Storia del documento";
  2. controllare che `CLAUDE.md`, README e `docs/index*.md` non richiedano modifiche (decisione
     della spec e del piano);
  3. commit `docs: chiusura della spec 20, PRD (20-T08)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 20-C01 | T03 |
| 20-C02 | T02 |
| 20-C03 | T02 |
| 20-C04 | T02 |
| 20-C05 | T03 |
| 20-C06 | T03 |
| 20-C07 | T03 |
| 20-C08 | T03 |
| 20-C09 | T03 |
| 20-C10 | T05 |
| 20-C11 | T05 |
| 20-C12 | T05 |
| 20-C13 | T05 |
| 20-C14 | T05 |
| 20-C15 | T06 |
| 20-C16 | T06 |
| 20-C17 | T04 |
| 20-C18 | T04 |
| 20-C19 | T04 |
| 20-C20 | T01 (resta verde in T04) |
