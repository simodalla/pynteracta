# Verifica 11 – Server MCP locale su stdio

Data: 2026-11-28
Commit verificato: `1204cd9` sul branch `m37_mcp_server`, più la correzione della spec in questo
commit (spec `f49cca3`, piano `8c91b47`, task
`4ddc9a8`; T01 `6d85c64`, T02 `c411210`, T03 `9dea64f`, T04 `c1a6a58`, T05 `7e7b32b`, T06
`91ca4c0`, T07 `0b272ef`, T08 `917b155`, T09 `60e2a19`, T10 `09b7f52`, T11 `d2451b7`, T12
`3c73e5b`, T13 `326186d`, T14 `a285276`, T15 `01635a6`, T16 `3bd30e3`, T17 `fd66e58`,
`c5eb285`, `5980e58`, `f5888eb`, T18 `1204cd9`; revisione della conferma delle scritture
`9aa6b66`; regola `ask` del progetto `e3b3a6c`)
Esito: **nessun problema** dopo la correzione della spec (P1, sotto). Spec chiusa.

## Task

18 su 18 spuntati, compreso T17 (`manuale`) con l'esito compilato.

- T05: tutte le ipotesi del piano su fastmcp 4.2.4 hanno retto; nessuna alternativa dei "Rischi"
  applicata. Le tracce delle eccezioni che fastmcp manda sullo standard error anche con il suo
  logging disattivato sono tolte dal server (T06).
- T17, prova reale: in Claude Code riusciti elenco degli strumenti (12 e 15), caso d'uso guida,
  sessione revocata; la conferma prima di `delete_task` è arrivata solo con una regola `ask`,
  perché in modalità dei permessi `auto` Claude Code non la chiede e `destructiveHint` non la
  impone. Spec, guida e passo 4 corretti su decisione del maintainer (`9aa6b66`); passo
  ripetuto con esito positivo. Prova in Claude Desktop riuscita.
- T17 ha trovato un bug della spec 10, fuori da questa spec: sul profilo `google_oauth2` con una
  `service_account_key` residua, `auth logout` non cancella il token Interacta in cache.
  Corretto dalla spec 12, sul branch `bugfix_logout_cache_key`.

## Tracciabilità criteri → test

38 criteri, tutti con almeno un test automatico; nessun riferimento a criteri inesistenti. La
"Verifica manuale" della spec ha l'esito registrato in T17.

| Criterio | Test | Esito |
|---|---|---|
| 11-C01 | `test_cli_mcp.py::TestMcpServeErrors::test_without_the_extra_exits_2_and_names_it` | verde |
| 11-C02 | `test_cli_mcp.py::TestMcpServeErrors::test_unknown_profile_exits_2`<br>`test_cli_mcp.py::TestMcpServeErrors::test_global_profile_option_is_checked_too`<br>`test_cli_mcp.py::TestMcpServeErrors::test_profile_without_tenant_address_exits_2`<br>`test_cli_mcp.py::TestMcpServeErrors::test_missing_configuration_exits_2` | verde |
| 11-C03 | `test_mcp_server_stdio.py::test_stdout_carries_only_the_protocol` | verde |
| 11-C04 | `test_mcp_server_startup.py::TestStartup::test_no_request_no_browser_until_first_tool_call` | verde |
| 11-C05 | `test_mcp_server_startup.py::TestToolList::test_read_tools_without_the_flag` | verde |
| 11-C06 | `test_mcp_server_startup.py::TestToolList::test_write_tools_with_the_flag`<br>`test_mcp_server_write.py::TestWritesDisabled::test_write_tools_do_not_exist_without_the_flag` | verde |
| 11-C07 | `test_mcp_server_startup.py::TestToolList::test_read_tools_are_read_only`<br>`test_mcp_server_startup.py::TestToolList::test_only_delete_task_is_destructive` | verde |
| 11-C08 | `test_mcp_server_startup.py::TestToolList::test_third_party_content_notice` | verde |
| 11-C09 | `test_mcp_server_errors.py::TestGoogleSession::test_no_saved_session_invites_to_login` | verde |
| 11-C10 | `test_mcp_server_errors.py::TestGoogleSession::test_keychain_unavailable_says_so` | verde |
| 11-C11 | `test_mcp_server_read.py::TestIdentity::test_service_account_identity_carries_warnings`<br>`test_mcp_server_startup.py::TestServe::test_service_account_warnings_on_stderr`<br>`test_mcp_server_startup.py::TestServe::test_personal_identity_has_no_warning` | verde |
| 11-C12 | `test_mcp_server_read.py::TestIdentity::test_personal_identity` | verde |
| 11-C13 | `test_mcp_server_read.py::TestCommunities::test_list_uses_view_post_capability` | verde |
| 11-C14 | `test_mcp_server_read.py::TestCommunities::test_get_community` | verde |
| 11-C15 | `test_mcp_server_read.py::TestCommunities::test_get_post_definition` | verde |
| 11-C16 | `test_mcp_server_read.py::TestSearchPosts::test_all_filters_in_one_request`<br>`test_mcp_server_read.py::TestSearchPosts::test_defaults_page_size_cursor_and_last_page`<br>`test_mcp_server_read.py::TestSearchPosts::test_field_filters_are_validated_then_sent` | verde |
| 11-C17 | `test_mcp_server_read.py::TestSearchPosts::test_wrong_argument_type_is_a_validation_error` | verde |
| 11-C18 | `test_mcp_server_read.py::TestStreamAndDetail::test_list_global_stream` | verde |
| 11-C19 | `test_mcp_server_read.py::TestStreamAndDetail::test_get_post`<br>`test_mcp_server_read.py::TestStreamAndDetail::test_get_post_without_custom_fields_skips_the_definition` | verde |
| 11-C20 | `test_mcp_server_read.py::TestPostLists::test_list_post_history` | verde |
| 11-C21 | `test_mcp_server_read.py::TestPostLists::test_list_post_comments` | verde |
| 11-C22 | `test_mcp_server_read.py::TestPostLists::test_list_post_attachments_has_metadata_only` | verde |
| 11-C23 | `test_mcp_server_read.py::TestPostLists::test_list_catalog_entries` | verde |
| 11-C24 | `test_mcp_server_read.py::TestPostLists::test_get_task`<br>`test_mcp_server_read.py::TestPostLists::test_get_task_assigned_to_a_group` | verde |
| 11-C25 | `test_mcp_server_errors.py::TestPerimeter::test_no_tool_reaches_admin_or_user_and_group_lists`<br>`test_mcp_server_errors.py::TestPerimeter::test_server_modules_do_not_use_out_of_scope_apis` | verde |
| 11-C26 | `test_mcp_server_read.py::TestPostLists::test_one_list_request_even_with_a_next_page` (6 strumenti) | verde |
| 11-C27 | `test_mcp_server_write.py::TestCreateTask::test_minimal_body_has_only_the_given_fields`<br>`test_mcp_server_write.py::TestCreateTask::test_all_fields_with_a_group_assignee` | verde |
| 11-C28 | `test_mcp_server_write.py::TestEditTask::test_title_only_resends_the_rest_as_read`<br>`test_mcp_server_write.py::TestEditTask::test_watchers_description_and_group_assignee` | verde |
| 11-C29 | `test_mcp_server_write.py::TestEditTask::test_conflict_is_reported_without_rereading` | verde |
| 11-C30 | `test_mcp_server_write.py::TestUnknownOutcome::test_token_failure_before_the_write_is_a_network_error` | verde |
| 11-C31 | `test_mcp_server_write.py::TestDeleteTask::test_one_delete_request` | verde |
| 11-C32 | `test_mcp_server_errors.py::TestReadErrors::test_timeout_and_network_in_a_read`<br>`test_mcp_server_errors.py::TestReadErrors::test_empty_204_is_not_found`<br>`test_mcp_server_write.py::TestEditTask::test_failed_reread_is_a_read_error_and_nothing_is_written` | verde |
| 11-C33 | `test_mcp_server_errors.py::TestReadErrors::test_error_text_has_no_body_url_token_or_traceback`<br>`test_mcp_server_errors.py::TestReadErrors::test_unexpected_exception_is_masked` | verde |
| 11-C34 | `test_mcp_server_errors.py::TestOneCallAtATime::test_concurrent_calls_do_not_overlap` | verde |
| 11-C35 | `test_api_posts.py::TestListInCommunityFilters::test_to_manage_standard_tasks_and_processes_sent`<br>`test_api_posts.py::TestListInCommunityFilters::test_iterate_forwards_to_manage_standard_tasks_and_processes`<br>`test_cli_posts.py::TestPostsListFilters::test_to_manage_standard_tasks_and_processes_flags` | verde |
| 11-C36 | `test_facade_posts.py::TestPostHashtags::test_hashtags_expose_id_and_name`<br>`test_facade_posts.py::TestPostHashtags::test_hashtags_empty_when_absent_or_empty` | verde |
| 11-C37 | `test_mcp_server_startup.py::TestServe::test_logs_go_to_stderr_before_any_line`<br>`test_mcp_server_startup.py::TestServe::test_without_fastmcp_names_the_extra`<br>`test_mcp_server_startup.py::test_import_without_fastmcp_has_no_logging_side_effects` | verde |
| 11-C38 | `test_mcp_server_errors.py::TestLogsWithoutContent::test_debug_logs_carry_no_content_or_personal_data` | verde |

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (161 file) |
| `uv run mypy src` | verde (77 file) |
| `uv run pytest -m "not integration and not contract"` | verde (2077 test, 108 snapshot; 1869 alla partenza) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde; all'hook mypy è stato aggiunto `fastmcp` (T16) |

Controlli a cricchetto: nessuno. I test girano in locale con Python 3.15; la matrice 3.12 e 3.13
della CI non è stata eseguita in locale (Python 3.12 non disponibile su questa macchina).

## Copertura

Totale **96,64 %** (7985/8263 righe), contro **96,51 %** della linea di partenza: non scende.
File toccati dalla spec, tutti sopra la soglia dell'85 %:

| File | Copertura | Righe scoperte |
|---|---|---|
| `mcp_server/__init__.py` | 100 % | — |
| `mcp_server/_fastmcp_env.py` | 100 % | — |
| `mcp_server/server.py` | 100 % | — |
| `mcp_server/errors.py` | 99 % | 195 |
| `mcp_server/tools_read.py` | 98 % | 150-151 |
| `mcp_server/inputs.py` | 95 % | 71-72 |
| `mcp_server/tools_write.py` | 95 % | 189-192 |
| `mcp_server/results.py` | 92 % | 44-45, 59, 65-66, 128-129, 136, 203 |
| `_task_patch.py` | 100 % | — |
| `cli/mcp.py` | 100 % | — |
| `cli/__init__.py` | 90 % | 170-176, 188-192 (righe vecchie) |
| `cli/tasks.py` | 98 % | 198, 375, 394 |
| `cli/posts.py` | 94 % | righe vecchie |
| `api/posts.py` | 99 % | 343-344 |
| `models/facade/posts.py` | 99 % | 207, 217, 369 |
| `models/facade/__init__.py` | 100 % | — |

## Regole non negoziabili

| Regola | Esito |
|---|---|
| Token e segreti mai nei log | rispettata: i risultati di errore non portano body, URL completi, tracce o token (11-C33); il messaggio passa da `redact_string` e gli URL sono ridotti a schema e host |
| Cache del token con permessi stretti | non toccata dalla spec |
| Segreti di lunga durata solo nel portachiavi | rispettata: il server non legge né scrive segreti di suo; usa la sessione della spec 10 |
| Segreti fuori dal repository | rispettata: fixture con valori finti e riconoscibili |
| Soglie che non scendono | rispettata: copertura totale e dei file toccati sopra soglia, nessuna regola allentata |
| Dati personali fuori dai log | rispettata: logger di terze parti almeno a `WARNING` e senza tracce; 11-C38 cerca titoli, testi, nomi ed email nei log a `DEBUG` |
| Nessuna operazione ripetuta in automatico | rispettata: una richiesta per scrittura, `409` senza rilettura, esito sconosciuto senza nuovo tentativo (11-C29, 11-C30) |
| Canale stdio riservato al protocollo | rispettata: 11-C03 su sottoprocesso reale, 11-C04, 11-C37 |

## Debiti della linea di partenza

Nessuna violazione `P-<mm>` aperta; nessun controllo a cricchetto.

## Coerenza

- I requisiti nuovi della spec (RF-027a…e, RNF-013a, RF-006c, RF-006d) e le precisazioni (RF-027,
  RF-012, RF-026g, RNF-013, §1, §6) sono nel PRD; nota datata all'ADR 0002 (T18).
- La conferma delle scritture affidata al client è registrata nelle Decisioni della spec, nel PRD
  (RF-027) e nella nota all'ADR 0002.
- Sezione M37 in `PROGRESS.md` e linea di partenza aggiornate con questa verifica; la riga 0.17.0
  di `ROADMAP.md` resta ⏳ fino alla release.

## Problemi trovati

**P1 – Link web delle persone (risolto correggendo la spec).** La spec, in "Forma dei risultati",
diceva che ogni risultato porta il link web quando `WebUrls` lo sa costruire, citando anche gli
utenti; il codice restituisce le persone con id, nome ed email, senza link, come dice il piano.
Nessun criterio richiedeva il link. `WebUrls.user` punta alla pagina dell'area admin
(`/admin/user/{id}/`), che un utente ordinario di norma non apre. Su scelta del maintainer la
spec è stata corretta: le persone non hanno link, con il motivo nella sezione Decisioni. Nessuna
modifica al codice.

## Linea di partenza

Aggiornata: copertura totale 96,51 % → 96,64 %, `api` 98,45 % → 98,87 %, `cli` 95,79 % → 95,87 %,
`models/facade` 96,39 % → 96,44 %; nuovi `mcp_server` (96,94 %) e `_task_patch.py` (100 %); unit
test 1869 → 2077, snapshot 106 → 108; file formattati 143 → 161, file controllati da mypy 67 → 77.
