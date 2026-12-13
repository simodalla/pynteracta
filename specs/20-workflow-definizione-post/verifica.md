# Verifica 20 – Workflow nella definizione dei post

Data: 2026-12-13
Commit verificato: `1f76427` su `m44_workflow_definizione_post`, da `main` `a856641`.

**Esito: nessun problema aperto, spec chiusa.**

## Task

T01–T08 spuntati; nessun task `manuale`.

| Task | Commit |
|---|---|
| T01 – Fixture del workflow e caratterizzazione della convalida | `e604aa8` |
| T02 – Facciate di campo delle schermate, stato e transizione | `ead2d0d` |
| T03 – `PostWorkflowDefinition` e proprietà di `PostDefinition` | `9b2b865` |
| T04 – Convalida dei filtri sui campi delle schermate | `9f54ec2` |
| T05 – Comando `communities workflow` | `4059c2d` |
| T06 – Campi delle schermate in `get_post_definition` | `e68d476` |
| T07 – Documentazione del sito | `78f77b8` |
| T08 – Chiusura: PRD | `1f76427` |

## Tracciabilità

Ogni criterio ha almeno un test con `# criterio: 20-Cmm`; nessun marker cita un criterio
inesistente. Tutti i test passano.

| Criterio | Test | Esito |
|---|---|---|
| 20-C01 | `test_facade_communities.py::TestPostWorkflowDefinition::test_workflow_from_definition` | ✅ |
| 20-C02 | `test_facade_communities.py::TestWorkflowScreenFieldDefinition` (`test_known_type_and_enum_values`, `test_unknown_type_keeps_raw_value`, `test_missing_type`) | ✅ |
| 20-C03 | `test_facade_communities.py::TestWorkflowState` (`test_all_properties`, `test_minimal_state`) | ✅ |
| 20-C04 | `test_facade_communities.py::TestWorkflowTransition` (`test_with_states_and_screen`, `test_without_from_state_and_null_screen`, `test_without_screen_key`) | ✅ |
| 20-C05 | `test_facade_communities.py::TestPostDefinitionWorkflow::test_screen_fields_shortcut`, `test_screen_fields_shortcut_without_workflow` | ✅ |
| 20-C06 | `test_facade_communities.py::TestPostDefinitionWorkflow::test_no_workflow` (assente, `None`, `"x"`, `[1]`), `test_empty_workflow` | ✅ |
| 20-C07 | `test_facade_communities.py::TestPostWorkflowDefinition::test_non_object_items_skipped` | ✅ |
| 20-C08 | `test_facade_communities.py::TestPostDefinitionMapWorkflow::test_map_exposes_workflow` | ✅ |
| 20-C09 | `test_facade_communities.py::TestWorkflowExports::test_importable` (4 nomi × 2 pacchetti) | ✅ |
| 20-C10 | `test_cli_communities.py::TestCommunitiesWorkflow::test_fields_table` (snapshot), `test_fields_json` | ✅ |
| 20-C11 | `test_cli_communities.py::TestCommunitiesWorkflow::test_states_and_transitions_table` (snapshot, 2 viste), `test_states_and_transitions_json` | ✅ |
| 20-C12 | `test_cli_communities.py::TestCommunitiesWorkflow::test_invalid_show_is_usage_error` | ✅ |
| 20-C13 | `test_cli_communities.py::TestCommunitiesWorkflow::test_without_workflow` (3 viste) | ✅ |
| 20-C14 | `test_cli_communities.py::TestCommunitiesWorkflow::test_fields_json`, `test_fields_option`, `test_full_option`, `test_export_json` | ✅ |
| 20-C15 | `test_mcp_server_read.py::TestCommunities::test_get_post_definition_screen_fields` | ✅ |
| 20-C16 | `test_mcp_server_read.py::TestCommunities::test_get_post_definition_without_workflow_screen_fields` | ✅ |
| 20-C17 | `test_facade_post_filters.py::TestValidateScreenFieldFilters` (`test_screen_field_accepted`, `test_custom_only_field_rejected`, `test_definition_without_workflow_rejects`); `test_api_posts.py::TestListInCommunityFilters::test_validate_with_screen_filters_use_screen_fields` | ✅ |
| 20-C18 | `test_facade_post_filters.py::TestValidateScreenFieldFilters` (`test_type_mismatch_rejected`, `test_unknown_enum_value_rejected`, `test_deleted_enum_value_needs_flag`) | ✅ |
| 20-C19 | `test_cli_posts.py::TestPostsListFilters::test_validate_screen_filter_on_custom_field_exits_validation`, `test_validate_screen_filter_on_screen_field_sends_list` | ✅ |
| 20-C20 | `test_facade_post_filters.py::TestValidateCustomFieldFiltersUnchanged` (`test_custom_field_accepted`, `test_screen_only_field_rejected`) | ✅ |

Test di caratterizzazione (T01): `test_api_posts.py::TestListInCommunityFilters::test_validate_with_rejects_invalid_custom_filter_before_request`
e `test_validate_with_sends_valid_custom_filter`, verdi prima e dopo; restano verdi anche
`test_validate_covers_screen_filters` (CLI) e i test 11-C15 di `get_post_definition`, questi
ultimi aggiornati solo per la chiave nuova `workflow_screen_fields`.

## Controlli automatici

| Controllo | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (207 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde: 3453 test, 120 snapshot |
| `uv run pytest -m contract` | verde: 238 test |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Controlli a cricchetto: nessuno nella configurazione.

Snapshot cambiati di proposito: la descrizione di `get_post_definition` nelle liste degli
strumenti (`test_mcp_server_startup.ambr`, `test_mcp_write_groups.ambr`,
`test_mcp_http_tools.ambr`); il test 14-C01 la esclude con `_SPEC_20_DESCRIPTIONS`, come per le
spec 15 e 18. Nessun altro snapshot esistente è cambiato; quattro snapshot nuovi per
`communities workflow`.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 97,03 % | 97,08 % (10754/11078) | ≥ 85 %, mai sotto la partenza ✅ |
| `cli` | 96,02 % | 96,04 % | — |
| `models/facade` | 96,45 % | 96,65 % | — |
| `mcp_server` | 97,35 % | 97,38 % | — |

File toccati dalla spec (soglia 85 %):

| File | Copertura | Righe scoperte nuove |
|---|---|---|
| `models/facade/communities.py` | 97 % | 529 (`PostWorkflowDefinition.from_raw`, non usato dai test) |
| `models/facade/post_filters.py` | 93 % | nessuna (le scoperte sono di `PostFieldFilterBuilder`, preesistenti) |
| `models/facade/__init__.py`, `models/__init__.py` | 100 % | — |
| `cli/communities.py` | 99 % | 435 (ramo `InteractaError` di `communities workflow`, lo stesso `handle_error` degli altri comandi) |
| `mcp_server/results.py` | 96 % | nessuna |
| `mcp_server/tools_read.py` | 98 % | nessuna |

La linea di partenza è aggiornata (copertura e conteggi dei test).

## Regole non negoziabili

- **Token e segreti mai nei log**: nessuna richiesta nuova; la lettura della definizione dei
  post passa dal transport di oggi. Il diff non aggiunge log, `print` né messaggi con segreti. ✅
- **Cache del token, portachiavi, segreti e log del server di rete, segreti fuori dal
  repository**: non toccati; il fixture nuovo è finto. ✅
- **Soglie che non scendono**: copertura e regole di ruff e ty invariate o migliori. ✅
- **Dati personali fuori dai log**: le facciate e il comando non loggano; etichette e nomi di
  stati sono configurazione. Fixture con etichette generiche, nessun dato di un ente. ✅
- **Nessuna operazione ripetuta in automatico**: solo letture, nessun retry nuovo. ✅
- **Canale stdio del server MCP**: `get_post_definition` restituisce solo il risultato; nessuna
  scrittura su stdout. ✅
- **Scritture via MCP a gruppi**: lo strumento resta di sola lettura, nessun gruppo né
  strumento nuovo (13 letture). ✅

## Coerenza

- Il codice fa ciò che dicono spec e piano: quattro facciate, due proprietà di
  `PostDefinition`, convalida dei filtri sulle schermate corretta, comando CLI, chiave MCP,
  documentazione in inglese e italiano. README e home del sito invariati (decisione della spec).
- Requisiti nuovi nel PRD (T08): RF-007b, RF-007c, RF-006e; RF-027b precisato; voce nella
  storia del documento. Nessun ADR necessario: RF-006e realizza ciò che RF-006 prometteva.
- Scelta del piano confermata nel codice: un oggetto malformato dentro il workflow (per esempio
  un id non numerico) solleva l'errore di validazione di pydantic, come `field_definitions`;
  solo gli elementi che non sono oggetti sono saltati.
- `ROADMAP.md` ha la riga ⏳ 0.21.0 / M44 dalla spec; passa a ✅ con il rilascio. `PROGRESS.md`
  ha la sezione M44.

## Debiti aperti della linea di partenza

Nessuna violazione `P-<mm>` aperta; nessun controllo a cricchetto; copertura misurata.

## Problemi trovati

Nessuno.
