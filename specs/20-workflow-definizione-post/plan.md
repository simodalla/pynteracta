# Piano 20 – Workflow nella definizione dei post

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Il lavoro sta quasi tutto in `models/facade/communities.py`: quattro facciate nuove, scritte
come quelle esistenti (`raw` tipizzato, proprietà di sola lettura, `from_raw`), costruite dai
modelli generati che esistono già (`PostWorkflowDefinitionDTO1`,
`PostWorkflowDefinitionScreenFieldDTO1`, `PostWorkflowDefinitionStateDTO1`,
`PostWorkflowDefinitionTransitionDTO1`). Gli elementi delle liste arrivano dal modello generato
come `RootModel[Any]`: ognuno si legge dalla sua `root`, si salta se non è un dizionario e si
valida nel modello tipizzato, lo stesso schema di `PostFieldDefinition.enum_values` e di
`PostCapabilities.workflow_permitted_operations`. `PostDefinition` riceve `workflow` e
`workflow_screen_fields`; `PostDefinitionMap` le eredita senza modifiche. Sopra la facciata si
costruiscono le tre esposizioni: `validate_field_filters` sceglie l'elenco dei campi (custom o
delle schermate) secondo `screen`, con un protocollo interno che descrive ciò che la convalida
legge; la CLI riceve il comando `communities workflow` sul rendering comune; il server MCP
aggiunge `workflow_screen_fields` e legge gli stati dalla facciata. Nessuna richiesta nuova:
tutto viene dalla stessa lettura della definizione dei post. Test prima del codice, con un
fixture nuovo di dati finti; i test di caratterizzazione fissano prima ciò che non deve
cambiare.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/models/facade/communities.py` | modificato | nuove `WorkflowState`, `WorkflowTransition`, `WorkflowScreenFieldDefinition`, `PostWorkflowDefinition`; helper interno `_typed_items(items, model)` (salta le `root` che non sono dizionari, valida le altre); `PostDefinition.workflow` e `PostDefinition.workflow_screen_fields`. Docstring nuove in italiano |
| `src/pynteracta/models/facade/__init__.py`, `src/pynteracta/models/__init__.py` | modificati | import ed `__all__` dei quattro nomi nuovi |
| `src/pynteracta/models/facade/post_filters.py` | modificato | protocollo interno `_FilterableField` (`id`, `label`, `type`, `type_raw`, `enum_values`); `validate_field_filters` costruisce la mappa da `post_definition.workflow_screen_fields` quando `screen=True`, da `field_definitions` altrimenti; messaggio di colonna inesistente distinto per i campi delle schermate. Docstring aggiornata |
| `src/pynteracta/cli/communities.py` | modificato | `WorkflowView(StrEnum)` (`fields`, `states`, `transitions`); comando `workflow` con argomento `COMMUNITY_ID`, opzione `--show` (predefinito `fields`, `case_sensitive=False`) e le opzioni comuni di rendering; tre funzioni di riga curata; help in inglese. Docstring del modulo aggiornata |
| `src/pynteracta/mcp_server/results.py` | modificato | `post_definition()` legge `workflow_states` da `definition.workflow.states` e aggiunge `workflow_screen_fields`; `_field_type` generalizzato a ogni oggetto con `type` e `type_raw` |
| `src/pynteracta/mcp_server/tools_read.py` | modificato | descrizione `_GET_POST_DEFINITION` con i campi delle schermate (id, label, tipo) e il loro uso in `screen_field_filters` dove c'è; il nome e le annotazioni dello strumento non cambiano |
| `tests/fixtures/payloads/post_definition_workflow.json` | nuovo | definizione dei post finta con workflow: id, titolo, `empty` falso, tre campi delle schermate (tipo noto con valori enumerativi uno dei quali eliminato, tipo sconosciuto 99, tipo `DATE`), tre stati (iniziale, intermedio, terminale), due transizioni (una con screen, una senza e senza stato di partenza), più un elemento non oggetto in ogni lista. Etichette generiche ("Esito", "Note", "Bozza"…), nessun dato di un ente |
| `tests/unit/test_facade_communities.py` | modificato | criteri 20-C01…20-C09 |
| `tests/unit/test_facade_post_filters.py` | modificato | caratterizzazione di `screen=False`, criteri 20-C17, 20-C18, 20-C20 |
| `tests/unit/test_api_posts.py` | modificato | caratterizzazione di `list_in_community(validate_with=…)` sui campi custom; 20-C17 attraverso l'API |
| `tests/unit/test_cli_communities.py`, `tests/unit/__snapshots__/test_cli_communities.ambr` | modificati | criteri 20-C10…20-C14, snapshot nuovi; quelli di `post-definition` e `post-definitions` non cambiano |
| `tests/unit/test_cli_posts.py` | modificato | 20-C19 |
| `tests/unit/test_mcp_server_read.py` | modificato | 20-C15, 20-C16 (il test 11-C15 esistente si aggiorna solo per la chiave nuova) |
| `docs/api/communities.md` | modificato | sezione "Workflow of the post definition" con un esempio; le quattro facciate tra i "Facade models" |
| `docs/cli.md`, `docs/cli.it.md` | modificati | sezione `communities workflow` dopo `communities post-definitions`; nota in `--validate` che i filtri sui campi delle schermate si controllano sui campi delle schermate del workflow |
| `docs/guides/mcp-server.md`, `docs/guides/mcp-server.it.md` | modificati | riga di `get_post_definition` nella tabella degli strumenti |

PRD (RF-007b, RF-007c, RF-006e, precisazione di RF-027b), PROGRESS (M44) e ROADMAP (riga ✅)
si aggiornano nel task di chiusura e in `/sddpa:verifica`; `CLAUDE.md` non cambia (la mappa dei
moduli non nomina le singole facciate). README e `docs/index*.md` non cambiano (decisione della
spec).

## Modello dati e migrazioni

Nessuna modifica di dati o di modelli generati: lo swagger pinnato non cambia. Le facciate
nuove:

```text
PostWorkflowDefinition(raw: generated.PostWorkflowDefinitionDTO1)
  id: int | None            title: str | None          empty: bool | None
  screen_fields: list[WorkflowScreenFieldDefinition]
  states: list[WorkflowState]
  transitions: list[WorkflowTransition]

WorkflowScreenFieldDefinition(raw: generated.PostWorkflowDefinitionScreenFieldDTO1)
  id, label, type: FieldType | None, type_raw: int | None, enum_values: list[FieldEnumValue]

WorkflowState(raw: generated.PostWorkflowDefinitionStateDTO1)
  id, name, external_id, initial (initState), terminal, deleted, metadata

WorkflowTransition(raw: generated.PostWorkflowDefinitionTransitionDTO1)
  id, name, external_id, from_state / to_state: WorkflowState | None, has_screen: bool

PostDefinition
  workflow: PostWorkflowDefinition | None
  workflow_screen_fields: list[WorkflowScreenFieldDefinition]
```

`FieldEnumValue` resta com'è: i valori enumerativi dei campi delle schermate hanno le stesse
chiavi di `PostFieldConfigEnumValueDTO` (id, label, externalId, parentIds, deleted) e si
validano in quel modello, come fa `PostFieldDefinition.enum_values`.

## Flussi

Lettura del workflow:

```text
PostDefinition.workflow
  root = raw.workflowDefinition.root se c'è, altrimenti None
  root non è un dict          → None
  altrimenti                  → PostWorkflowDefinition(PostWorkflowDefinitionDTO1.model_validate(root))

PostWorkflowDefinition.screen_fields / states / transitions
  per ogni elemento della lista del raw (RootModel[Any]):
    root non è un dict → saltato
    altrimenti         → facciata(DTO1.model_validate(root))

WorkflowTransition.from_state / to_state
  raw.fromState / toState è None o la sua root non è un dict → None
  altrimenti → WorkflowState(PostWorkflowDefinitionStateDTO1.model_validate(root))
WorkflowTransition.has_screen = raw.screen non è None e la sua root non è None

PostDefinition.workflow_screen_fields = workflow.screen_fields se workflow, altrimenti []
```

Un oggetto con valori di tipo sbagliato (per esempio un id non numerico) solleva l'errore di
pydantic, come oggi `field_definitions`: la spec salta solo ciò che non è un oggetto.

Convalida dei filtri:

```text
validate_field_filters(filters, post_definition, screen=…)
  campi = post_definition.workflow_screen_fields se screen, altrimenti field_definitions
  mappa id → campo; per ogni filtro: colonna assente → ValidationError
    ("screenFieldFilters: column_id N not found in the workflow screen fields of the community
      post-definition (community_id=…)" / messaggio di oggi per i campi custom)
  abbinamento tipo ↔ type_id ed enumerativi: codice di oggi, sui campi scelti
```

`posts.list_in_community` / `iterate_in_community` con `validate_with` e la CLI `posts list
--validate` non cambiano: chiamano già `validate_field_filters(..., screen=True)` per i filtri
sulle schermate; la CLI fa già una sola lettura della definizione e traduce `ValidationError`
nel codice 6 senza chiamare l'elenco.

CLI:

```text
communities workflow ID [--show v] [opzioni di rendering]
  --show non valido → Typer, codice 2, nessuna richiesta
  validate_full_fields / validate_export_options (come gli altri comandi)
  client.communities.post_definition(ID)          (una GET)
  workflow = defn.workflow
  items = [] se workflow è None, altrimenti screen_fields | states | transitions
  render_output(fmt, items, curata_della_vista, full, fields, export…, title=
                "Workflow <vista> — Community <ID>")
  InteractaError → handle_error (come post-definition)
```

MCP: `get_post_definition` → `results.post_definition(defn)`: `fields` invariato,
`workflow_states` = `[{"id", "name"}]` dagli stati della facciata (o `[]`),
`workflow_screen_fields` = `[{"id", "label", "type"}]` (o `[]`).

## Interfaccia

Libreria: i quattro nomi nuovi in `pynteracta.models.facade.communities`, riesportati da
`pynteracta.models.facade` e `pynteracta.models`; due proprietà nuove di `PostDefinition`;
`validate_field_filters` con la stessa firma.

CLI (in inglese):

```text
pynteracta communities workflow COMMUNITY_ID [--show fields|states|transitions]
                                [--output …] [--full] [--fields …] [--export …] [--export-format …]

Show the workflow of a community's post definition: screen fields, states or transitions.
--show   What to list: screen fields (default), states or transitions.
```

| Vista | Colonne curate |
|---|---|
| `fields` | `id`, `label`, `type` (nome del `FieldType` o numero) |
| `states` | `id`, `name`, `initial`, `terminal` |
| `transitions` | `id`, `name`, `from_state`, `to_state` (nomi, `None` se mancano), `has_screen` |

Il titolo della tabella è `Workflow fields — Community <id>` (e `states`, `transitions`).
Con `--full` e `--fields` il rendering usa il `raw` di ogni facciata (chiavi camelCase di
Interacta), come per gli altri comandi.

MCP: chiave nuova `workflow_screen_fields` nel risultato di `get_post_definition`; descrizione
aggiornata. Nessuno strumento nuovo, conteggio invariato (13 letture).

## Configurazione

Nessuna.

## Sicurezza e dati personali

- Nessuna richiesta nuova e nessun segreto: la lettura della definizione dei post passa dal
  transport di oggi, con la redazione di oggi (regola "Token e segreti mai nei log").
- Nessun log nuovo: le facciate non loggano; il comando CLI stampa solo l'output richiesto.
  Etichette e nomi di stati sono configurazione della community, non dati personali.
- Il server MCP resta di sola lettura su questo strumento; nessuna scrittura, nessun gruppo
  toccato (regola sulle scritture a gruppi).
- Fixture e test con dati finti e generici, nessun dato reale di un ente.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `validate_field_filters` con `screen=False` | accetta un id di campo custom, rifiuta un id assente con il messaggio "not found in community post-definition"; tipo ed enumerativi come oggi | già coperto da `TestValidateFieldFilters`; si aggiunge un test sul fixture nuovo (custom accettato, id che esiste solo tra le schermate rifiutato) che diventa 20-C20 |
| `posts.list_in_community(validate_with=…)` | un filtro custom non valido solleva `ValidationError` senza richiesta; uno valido arriva nel body in `postFieldFilters` | nuovo in `test_api_posts.py`, verde prima della modifica (oggi non c'è un test di `validate_with`) |
| `results.post_definition` (MCP) | `community_id`, `fields` e `workflow_states` per una definizione con e senza workflow | già coperto dai test 11-C15 in `test_mcp_server_read.py` (righe 163 e 229): restano verdi; si aggiorna solo l'asserzione sull'intero risultato per la chiave nuova |
| CLI `communities post-definition` / `post-definitions` | output invariato | già coperto dagli snapshot esistenti, che non devono cambiare |
| CLI `posts list --screen-field-filter … --validate` con colonna inesistente | codice 6, una sola lettura della definizione | già coperto da `test_validate_covers_screen_filters`, che resta verde |

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 20-C01 | dal fixture nuovo, `PostDefinition.workflow` è un `PostWorkflowDefinition` con `id`, `title`, `empty` dati, tre campi, tre stati e due transizioni (elementi non oggetto esclusi) negli id e nell'ordine del fixture, `raw` istanza di `PostWorkflowDefinitionDTO1` | unitario |
| 20-C02 | campi del fixture: tipo 7 → `FieldType.ENUM` e `type_raw` 7; tipo 99 → `None` e 99; campo senza tipo (dict inline) → `None`, `None`; `enum_values` come `FieldEnumValue` con id, label, external id, parent ids, `deleted`; campo senza valori → `[]` | unitario |
| 20-C03 | stati del fixture: `initial`, `terminal`, `deleted`, `external_id`, `metadata`, `name`, `id` dati; stato minimo `{"id": 1}` → tutto il resto `None` | unitario |
| 20-C04 | transizione con screen e stati → `from_state`/`to_state` `WorkflowState` con id e nome, `has_screen` vero; transizione senza `fromState` e con `screen` nullo → `from_state` `None`, `has_screen` falso; senza chiave `screen` → falso | unitario |
| 20-C05 | `workflow_screen_fields` ha gli stessi id, label e `type` di `workflow.screen_fields`, nello stesso ordine; definizione senza workflow → `[]` | unitario |
| 20-C06 | parametrizzato: `workflowDefinition` assente, `None`, `"x"`, `[1]` → `workflow` `None` e `workflow_screen_fields` `[]`; `{"empty": true}` → facciata con `empty` vero e liste vuote | unitario |
| 20-C07 | liste con `"x"`, `3`, `None` mescolati ad oggetti: restano solo gli oggetti, nell'ordine | unitario |
| 20-C08 | `PostDefinitionMap.from_dict` con il workflow del fixture sotto una chiave: `definitions[id].workflow` e `workflow_screen_fields` danno gli stessi id, label e tipi della definizione singola | unitario |
| 20-C09 | import dei quattro nomi da `pynteracta.models` e `pynteracta.models.facade`, identici a quelli del modulo `communities` | unitario |
| 20-C10 | `communities workflow 79` con il fixture: una sola chiamata alla GET, uscita 0, tabella con `id`, `label`, `type` (`ENUM`, `99`, `DATE`) (snapshot) | unitario (CLI, `respx`, `syrupy`) |
| 20-C11 | `--show states` e `--show transitions` (snapshot): colonne attese, nomi degli stati nelle transizioni, `None` per lo stato mancante, `has_screen` | unitario (CLI, snapshot) |
| 20-C12 | `--show bogus`: codice 2, la route `respx` non è chiamata | unitario (CLI) |
| 20-C13 | parametrizzato sui tre `--show`, definizione senza workflow: uscita 0, in tabella il messaggio comune "No results.", con `--output json` `[]` | unitario (CLI) |
| 20-C14 | `--output json` (righe curate, snapshot), `--fields id,label` (solo quelle chiavi), `--full` (chiavi camelCase del raw, per esempio `visibleInEdit` se presente nel fixture), `--export out.json` (file con le righe curate e messaggio "Wrote 3 records") | unitario (CLI) |
| 20-C15 | `get_post_definition` con il fixture: `workflow_screen_fields` = `[{"id", "label", "type": "ENUM"}, {…, "type": "99"}, {…, "type": "DATE"}]`; `community_id`, `fields` e `workflow_states` uguali a quanto atteso dal test 11-C15 per gli stessi dati | unitario (MCP, `pytest-asyncio`) |
| 20-C16 | definizione senza workflow: `workflow_screen_fields` e `workflow_states` `[]`; la descrizione dello strumento elencata dal server contiene "screen field" | unitario (MCP) |
| 20-C17 | `validate_field_filters(screen=True)` sul fixture: id di un campo delle schermate accettato; id di un campo solo custom → `ValidationError` con "workflow screen fields"; definizione senza workflow → `ValidationError`; lo stesso attraverso `posts.list_in_community(validate_with=…, screen_field_filters=…)`, con il filtro valido nel body in `screenFieldFilters` e nessuna richiesta per quello non valido | unitario |
| 20-C18 | con `screen=True`: `type_id` sbagliato su un campo `DATE` (abbinamento confermato) → errore; parametro non ammesso su un campo `ENUM` → errore; valore eliminato → errore senza flag, accettato con `allow_deleted_enum_values=True` | unitario |
| 20-C19 | `posts list --community 79 --screen-field-filter <id custom>:1:… --validate` con il fixture → codice 6, route dell'elenco non chiamata; con un id delle schermate valido → uscita 0, body con `screenFieldFilters` | unitario (CLI) |
| 20-C20 | `screen=False` sul fixture: id custom accettato, id che esiste solo tra le schermate → `ValidationError` con il messaggio di oggi | unitario |

Ogni test porta il marker `# criterio: 20-Cnn`. Copertura: i file toccati restano sopra l'85 %
(oggi `cli/communities.py` è il più basso tra quelli toccati; i test nuovi coprono il comando
intero).

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Facciate costruite dai modelli generati `*DTO1` esistenti, validando la `root` di ogni elemento | Modelli pydantic scritti a mano; leggere i dizionari | È lo schema già usato (`field_definitions`, `enum_values`, `workflow_permitted_operations`) e dà `raw` tipizzato (RNF-003) |
| Un helper interno `_typed_items` per le tre liste | Codice ripetuto in ogni proprietà | Stessa regola (salta i non oggetti) in un punto solo |
| Proprietà calcolate a ogni accesso, senza cache | `functools.cached_property` | Come le facciate esistenti; liste piccole |
| `FieldEnumValue` riusata validando `PostFieldConfigEnumValueDTO` | Una facciata nuova per i valori delle schermate | Chiavi identiche; `validate_field_filters` legge già `FieldEnumValue` |
| Protocollo interno `_FilterableField` in `post_filters.py` | Unione `PostFieldDefinition \| WorkflowScreenFieldDefinition`; classe base comune | Descrive solo ciò che la convalida legge, senza legare le due facciate; verificato da ty |
| `WorkflowView(StrEnum)` con `case_sensitive=False` per `--show` | Stringa libera controllata a mano | Stesso schema di `ViewPostLevelChoice`: Typer rifiuta i valori non validi con codice 2 prima di ogni richiesta |
| Colonne curate con `None` per i valori assenti | Stringa vuota nella riga curata | Il rendering comune stampa `None` come cella vuota in tabella (`_compact_json`) e come `null` in JSON: la tabella mostra "vuoto" come vuole la spec, senza una riga curata diversa per formato |
| Un fixture JSON nuovo e finto | Allargare `post_definition.json` | Gli snapshot di `post-definition` restano invariati |
| MCP: `type` dei campi delle schermate con lo stesso helper dei campi custom | Helper separato | Stessa resa (`"ENUM"` o `"99"`) in un punto solo |

## Rischi

- I dati reali di Interacta potrebbero portare `type` dei campi delle schermate fuori da
  `FieldType` → `type_raw` lo conserva e CLI e MCP mostrano il numero (20-C02, 20-C10).
- Un `workflowDefinition` con un oggetto malformato (per esempio `states` non lista) solleva
  l'errore di validazione di pydantic → comportamento uguale a `field_definitions`, dichiarato
  nei Flussi; nessun dato reale noto lo fa.
- Il cambio della convalida rifiuta ora gli id dei campi custom passati come filtri delle
  schermate: chi lo faceva per errore riceve un errore → è la correzione voluta dalla spec,
  scritta nel CHANGELOG tramite il messaggio di commit `fix:`.
- `mkdocs build --strict` con i nuovi `:::` di mkdocstrings → si esegue tra i controlli di
  verifica aggiuntivi.
