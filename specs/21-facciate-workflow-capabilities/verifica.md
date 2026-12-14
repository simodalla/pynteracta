# Verifica 21 – Facciate del workflow in capabilities e risultati

Data: 2026-12-14
Commit verificato: `f8b777b` su `m45_capabilities_workflow_facciata`, da `main` `bf9cee0`.

**Esito: nessun problema aperto, spec chiusa.**

## Task

T01–T08 spuntati; nessun task `manuale`.

| Task | Commit |
|---|---|
| T01 – Caratterizzazione di CLI e server MCP | `c146842` |
| T02 – Helper di deprecazione e filtro di pytest | `db0ac93` |
| T03 – `PostCapabilities.workflow_transitions` | `005d838` |
| T04 – `WorkflowOperationResult.new_state` e `new_transitions` | `2a15b7f` |
| T05 – `workflow_state` di `PostForEdit` e `WorkflowScreen` | `ad77c76` |
| T06 – Transizioni dalle facciate nel server MCP | `12337d9` |
| T07 – Chiusura: documentazione e PRD | `0556e98` |
| T08 – Test della documentazione del workflow | `f8b777b` |

Durante l'implementazione, prima di T01, spec, piano e task sono stati corretti (`ab9d1a3`):
il test di caratterizzazione ha mostrato che oggi gli strumenti MCP rendono gli elementi non
oggetto delle transizioni come voci con tutti i campi nulli, mentre le facciate li saltano;
nuovo criterio 21-C10, approvato dal maintainer. T08 è stato aggiunto da una prima passata di
questa verifica, che aveva trovato 21-C09 senza un test con il marker.

## Tracciabilità

Ogni criterio ha almeno un test con `# criterio: 21-Cmm`; nessun marker cita un criterio
inesistente. Tutti i test passano.

| Criterio | Test | Esito |
|---|---|---|
| 21-C01 | `test_facade_posts.py::TestPostCapabilitiesTransitions` (`test_transitions_as_facades`, `test_without_transitions` su assente e `null`) | ✅ |
| 21-C02 | `test_facade_posts_write.py::TestWorkflowOperationResultFacades` (`test_new_state_and_transitions`, `test_without_state_and_transitions`) | ✅ |
| 21-C03 | `test_facade_posts_write.py::TestWorkflowStateFacades` (`test_workflow_state`, `test_without_state`, per `PostForEdit` e `WorkflowScreen`) | ✅ |
| 21-C04 | `test_facade_deprecation.py::TestWarnDeprecated::test_message_category_and_caller`; `test_facade_posts.py::TestPostCapabilitiesTransitions::test_old_property_warns_and_keeps_dtos`; `test_facade_posts_write.py` (`test_old_state_warns_and_keeps_dto`, `test_old_transitions_warn_and_keep_dtos`, `TestWorkflowStateFacades::test_old_state_warns_and_keeps_dto`): le cinque proprietà vecchie, messaggio, tipo e posizione | ✅ |
| 21-C05 | `test_facade_posts.py::TestPostCapabilitiesTransitions::test_new_property_matches_old_without_warning`; `test_facade_posts_write.py` (`TestWorkflowOperationResultFacades::test_new_properties_match_old_without_warning`, `TestWorkflowStateFacades::test_new_state_matches_old_without_warning`) | ✅ |
| 21-C06 | `test_cli_posts_write.py::TestPostsWorkflow::test_execute_output_snapshot` (tabella e `--full`); snapshot esistenti di `posts capabilities`, `get-for-edit` e `workflow-screen` invariati; nessun avviso grazie al filtro di pytest | ✅ |
| 21-C07 | `test_mcp_server_read.py::TestPostCapabilities::test_capabilities_edge_states`; `test_mcp_server_posts.py` (`test_screen_edge_states`, `test_execute_edge_states`); test esistenti di `get_post_capabilities`, `execute_workflow_operation`, `get_workflow_screen` e `get_post_for_edit` invariati | ✅ |
| 21-C08 | `test_facade_deprecation.py::TestWarnDeprecated` (`test_configured_filter_turns_it_into_an_error`, `test_filter_applies_only_to_pynteracta`); `test_facade_posts.py::TestPostCapabilitiesTransitions::test_old_property_without_warns_is_an_error` | ✅ |
| 21-C09 | `test_docs_snippets.py::test_posts_page_documents_workflow_facades` (rosso sulla pagina precedente a T07); `uv run mkdocs build --strict` verde | ✅ |
| 21-C10 | `test_mcp_server_read.py::TestPostCapabilities::test_capabilities_edge_states`, `test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_execute_edge_states` (rossi prima di T06) | ✅ |

Test di caratterizzazione (T01): verdi sul codice di prima; i due casi dell'elemento non
oggetto sono stati aggiornati in T06 per 21-C10, il resto è rimasto invariato fino alla fine.

## Controlli automatici

| Controllo | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (209 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde: 3485 test, 122 snapshot |
| `uv run pytest -m contract` | verde: 238 test |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Controlli a cricchetto: nessuno nella configurazione.

Snapshot: due nuovi (`workflow-execute`, tabella e `--full`); nessuno esistente cambiato.
Durante T03 `test_mcp_bridge.py::TestBridgeErrors::test_sign_in_cancelled_or_expired[deny-cancelled]`
è fallito una volta nella suite completa ed è passato rieseguito, da solo e con il suo file, e
in tutte le esecuzioni successive: test instabile per tempi, estraneo alla spec.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 97,08 % | 97,09 % (10791/11115) | ≥ 85 %, mai sotto la partenza ✅ |
| `cli` | 96,04 % | 96,04 % | — |
| `models/facade` | 96,65 % | 96,70 % | — |
| `mcp_server` | 97,38 % | 97,39 % | — |

File toccati dalla spec (soglia 85 %):

| File | Copertura | Righe scoperte nuove |
|---|---|---|
| `models/facade/_deprecation.py` | 100 % | — |
| `models/facade/posts.py` | 99 % | nessuna (209, 219, 390 preesistenti) |
| `models/facade/posts_write.py` | 99 % | nessuna (208 preesistente) |
| `api/posts_write.py` | 100 % | — |
| `cli/posts.py` | 94 % | nessuna |
| `cli/posts_write.py` | 96 % | nessuna |
| `mcp_server/results.py` | 96 % | nessuna (53–54, 68, 74–75, 141–142 preesistenti) |
| `mcp_server/tools_posts.py` | 100 % | — |

La linea di partenza è aggiornata (copertura e conteggi dei test).

## Regole non negoziabili

- **Token e segreti mai nei log**: nessuna richiesta nuova, nessun log nuovo; il messaggio
  dell'avviso contiene solo nomi di classi e proprietà. ✅
- **Cache del token, portachiavi, segreti e log del server di rete, segreti fuori dal
  repository**: non toccati. ✅
- **Soglie che non scendono**: copertura e regole di ruff e ty invariate o migliori; il filtro
  di pytest aggiunge un controllo, non ne toglie. ✅
- **Dati personali fuori dai log**: nessun log nuovo; fixture e test con dati finti. ✅
- **Nessuna operazione ripetuta in automatico**: nessuna richiesta né retry nuovi;
  `execute_workflow_operation` scrive come prima. ✅
- **Canale stdio del server MCP**: gli avvisi non arrivano dal codice del server, che usa solo
  i nomi nuovi; nessuna scrittura su stdout. ✅
- **Scritture via MCP a gruppi**: nessuno strumento né gruppo nuovo; il controllo delle
  transizioni permesse prima di `execute_workflow_operation` legge le stesse voci, meno quelle
  senza id. ✅

## Coerenza

- Il codice fa ciò che dicono spec e piano: cinque proprietà nuove con le facciate, cinque
  vecchie con `DeprecationWarning`, CLI e server MCP sui nomi nuovi con output invariato salvo
  21-C10, filtro di pytest, documentazione con la nota "Deprecated".
- Requisiti nuovi nel PRD (T07): RNF-N1 della spec entra come RNF-015; nuovo RF-021g; voce
  nella storia del documento. Nessun ADR necessario: nessuna regola non negoziabile né
  requisito esistente cambiato.
- Fuori ambito rispettato: `Task.current_workflow_state` e gli altri DTO restituiti dalle
  facciate non sono toccati; README e home del sito invariati.
- `ROADMAP.md` ha la riga ⏳ 0.22.0 / M45 dalla spec; passa a ✅ con il rilascio.
  `PROGRESS.md` ha la sezione M45.

## Debiti aperti della linea di partenza

Nessuna violazione `P-<mm>` aperta; nessun controllo a cricchetto; copertura misurata.

## Problemi trovati

Nessuno.
