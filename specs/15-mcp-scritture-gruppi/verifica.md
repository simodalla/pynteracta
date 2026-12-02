# Verifica 15 – Scritture del server MCP accese a gruppi

Data: 2026-12-02
Commit verificato: `9f3a10f` sul branch `m39_mcp_scritture_gruppi` (da `main` `69d3828`;
spec `2a4752c`, `c34d0fd`; piano `0729ca5`; task `ccc9414`; T01 `dcf52c9`, `948f2c6`, T02
`2b5cca9`, T03 `abb57e8`, T04 `c5f1335`, T05 `f3e83f3`, T06 `fc23023`, T07 `53d996a`, correzioni
della revisione `8c08ddb`, T08 `3e9af1a`, T09 `01f7993`, T10 `6724e2b`, T11 `a8214e5`, T12
`701cd7f`, T13 `7cb8d0c`, T14 `c91dd1f`, T15 `30640fa`, T16 `856d314`, T17 `73bb5c4`, T18
`45bc096`, T19 `3b1c23f`, T20 `ac56acf`, T21 `9f3a10f`)
Esito: **nessun problema bloccante**. Spec chiusa.

## Task

21 su 21 spuntati, compreso T01 (`manuale`) con l'esito compilato.

- T01, verifiche sul campo del 2026-12-02 sulla community di prova con un utente ordinario
  (`specs/bozze/verifiche-spec-15.md`): le 12 conclusioni hanno fatto precisare la spec prima
  di T04 (`948f2c6`).

## Tracciabilità criteri → test

48 criteri: 47 con almeno un test automatico, 15-C40 in "Verifica manuale" con l'esito
registrato in T01. Nessun riferimento a criteri inesistenti. Per i criteri con molti test la
tabella ne mostra quattro.

| Criterio | Test | Esito |
|---|---|---|
| 15-C01 | `test_mcp_http_tools.py::TestToolList::test_network_list_matches_stdio_without_writes`<br>`test_mcp_http_tools.py::TestWriteParity::test_lists_match_stdio`<br>`test_mcp_server_startup.py::TestToolList::test_read_tools_without_the_flag`<br>`test_mcp_write_groups.py::TestRegistration::test_no_groups_only_reads` | verde |
| 15-C02 | `test_mcp_write_groups.py::TestCombinations::test_listing_snapshot` | verde |
| 15-C03 | `test_mcp_write_groups.py::TestRegistration::test_task_flag_and_tasks_group_are_the_same` | verde |
| 15-C04 | `test_cli_mcp.py::TestMcpServeWriteGroups::test_write_options_reach_serve`<br>`test_cli_mcp.py::TestMcpServeWriteGroups::test_invalid_write_options_exit_2`<br>`test_cli_mcp.py::TestMcpServeWriteGroups::test_help_lists_the_write_options`<br>`test_mcp_writes.py::test_groups_from_commas_and_repetitions`<br>e altri 12 | verde |
| 15-C05 | `test_cli_mcp.py::TestMcpServeNetwork::test_network_refusals_exit_2`<br>`test_cli_mcp.py::TestMcpServeWriteGroups::test_invalid_write_options_exit_2`<br>`test_mcp_http_startup.py::TestServe::test_groups_without_allowlist_are_rejected`<br>`test_mcp_http_startup.py::TestWriteSettings::test_groups_beyond_tasks_need_the_allowlist`<br>e altri 4 | verde |
| 15-C06 | `test_mcp_write_groups.py::TestCombinations::test_no_forbidden_tool_names`<br>`test_mcp_write_groups.py::TestCombinations::test_no_request_to_forbidden_paths` | verde |
| 15-C07 | `test_mcp_write_groups.py::TestRegistration::test_environment_and_files_do_not_enable_writes_on_stdio` | verde |
| 15-C08 | `test_mcp_http_startup.py::TestServe::test_arguments_win_over_the_table`<br>`test_mcp_http_startup.py::TestWriteSettings::test_precedence`<br>`test_mcp_http_startup.py::TestWriteSettings::test_defaults`<br>`test_mcp_http_startup.py::TestWriteSettings::test_policy`<br>e altri 2 | verde |
| 15-C09 | `test_mcp_http_startup.py::TestServe::test_task_writes_start`<br>`test_mcp_http_startup.py::TestServe::test_write_groups_start` | verde |
| 15-C10 | `test_mcp_http_tools.py::TestWriteParity::test_lists_match_stdio`<br>`test_mcp_http_tools.py::TestWriteParity::test_write_tools_same_results` | verde |
| 15-C11 | `test_mcp_server_posts.py::TestWriteLimit::test_limit_counts_sent_writes`<br>`test_mcp_server_read.py::TestIdentity::test_personal_identity`<br>`test_mcp_write_groups.py::TestIdentity::test_without_groups`<br>`test_mcp_write_groups.py::TestIdentity::test_only_tasks_have_no_remaining_writes`<br>e altri 2 | verde |
| 15-C12 | `test_mcp_http_tools.py::TestWriteParity::test_instructions_differ_only_in_the_identity`<br>`test_mcp_write_groups.py::TestInstructions::test_without_groups_read_only`<br>`test_mcp_write_groups.py::TestInstructions::test_with_groups`<br>`test_mcp_write_groups.py::TestInstructions::test_same_text_in_both_transports_but_the_identity`<br>e altri 1 | verde |
| 15-C13 | `test_mcp_server_posts.py::TestAddComment::test_community_outside_the_allowlist`<br>`test_mcp_server_posts.py::TestCreatePost::test_community_outside_the_allowlist`<br>`test_mcp_server_posts.py::TestEditPost::test_community_outside_the_allowlist`<br>`test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_community_outside_the_allowlist`<br>e altri 2 | verde |
| 15-C14 | `test_mcp_server_write.py::TestTaskAllowlist::test_post_outside_the_allowlist_is_refused`<br>`test_mcp_server_write.py::TestTaskAllowlist::test_post_inside_the_allowlist_is_written`<br>`test_mcp_server_write.py::TestTaskAllowlist::test_without_allowlist_the_post_is_not_read`<br>`test_mcp_server_write.py::TestTaskAllowlist::test_missing_post_is_a_read_error`<br>e altri 1 | verde |
| 15-C15 | `test_mcp_server_posts.py::TestWriteLimit::test_limit_counts_sent_writes`<br>`test_mcp_server_posts.py::TestWriteLimit::test_allowlist_refusal_does_not_count`<br>`test_mcp_write_groups.py::TestContext::test_dry_run_with_the_limit_reached_is_refused` | verde |
| 15-C16 | `test_mcp_http_sessions.py::TestPersonSessions::test_budget_key_is_the_person_of_the_request`<br>`test_mcp_http_writes.py::TestPersonBudget::test_people_have_separate_counters`<br>`test_mcp_http_writes.py::TestPersonBudget::test_any_call_postpones_the_reset`<br>`test_mcp_http_writes.py::TestPersonBudget::test_closing_the_session_keeps_the_counter`<br>e altri 9 | verde |
| 15-C17 | `test_mcp_server_posts.py::TestAddComment::test_dry_run`<br>`test_mcp_server_posts.py::TestCreatePost::test_dry_run`<br>`test_mcp_server_write.py::TestTaskDryRun::test_create_task`<br>`test_mcp_server_write.py::TestTaskDryRun::test_edit_task_reads_but_does_not_write`<br>e altri 4 | verde |
| 15-C18 | `test_mcp_fields.py::TestValidate::test_wrong_type_names_the_field_without_the_value`<br>`test_mcp_fields.py::TestValidate::test_entry_not_in_the_enum_values`<br>`test_mcp_fields.py::TestValidate::test_feedback_and_unknown_types_are_not_writable`<br>`test_mcp_fields.py::TestValidate::test_unknown_field`<br>e altri 11 | verde |
| 15-C19 | `test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_screen_validation` | verde |
| 15-C20 | `test_mcp_server_write.py::TestTaskDescriptions::test_people_sources`<br>`test_mcp_write_groups.py::TestDescriptions::test_confirmation_outcome_and_people` | verde |
| 15-C21 | `test_mcp_server_write.py::TestTaskDescriptions::test_people_sources`<br>`test_mcp_write_groups.py::TestDescriptions::test_confirmation_outcome_and_people` | verde |
| 15-C22 | `test_mcp_server_posts.py::TestAddComment::test_body_and_result`<br>`test_mcp_server_posts.py::TestAddComment::test_empty_text_is_refused` | verde |
| 15-C23 | `test_mcp_server_posts.py::TestCreatePost::test_body_and_result`<br>`test_mcp_server_posts.py::TestCreatePost::test_empty_title` | verde |
| 15-C24 | `test_mcp_server_posts.py::TestFindPostByClientUid::test_found`<br>`test_mcp_server_posts.py::TestFindPostByClientUid::test_not_found` | verde |
| 15-C25 | `test_mcp_server_posts.py::TestGetPostForEdit::test_editable_data`<br>`test_mcp_server_posts.py::TestGetPostForEdit::test_published_without_lost_formatting` | verde |
| 15-C26 | `test_mcp_server_posts.py::TestEditPost::test_title_only_published`<br>`test_mcp_server_posts.py::TestEditPost::test_draft_stays_draft_and_skips_required` | verde |
| 15-C27 | `test_mcp_server_posts.py::TestEditPost::test_new_description`<br>`test_mcp_server_posts.py::TestEditPost::test_nothing_to_change` | verde |
| 15-C28 | `test_mcp_server_posts.py::TestEditPost::test_custom_fields_merged_key_by_key`<br>`test_mcp_server_posts.py::TestEditPost::test_null_on_required_of_published_post` | verde |
| 15-C29 | `test_mcp_server_read.py::TestPostCapabilities::test_capabilities`<br>`test_mcp_server_read.py::TestPostCapabilities::test_capabilities_without_transitions` | verde |
| 15-C30 | `test_mcp_server_posts.py::TestGetWorkflowScreen::test_current_screen`<br>`test_mcp_server_posts.py::TestGetWorkflowScreen::test_operation_screen`<br>`test_mcp_server_posts.py::TestGetWorkflowScreen::test_screen_without_fields` | verde |
| 15-C31 | `test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_not_permitted`<br>`test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_without_screen`<br>`test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_screen_fields_on_an_operation_without_screen` | verde |
| 15-C32 | `test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_with_screen`<br>`test_mcp_server_posts.py::TestExecuteWorkflowOperation::test_screen_without_token` | verde |
| 15-C33 | `test_mcp_server_posts.py::TestEditWorkflowScreen::test_patch`<br>`test_mcp_server_posts.py::TestEditWorkflowScreen::test_not_editable`<br>`test_mcp_server_posts.py::TestEditWorkflowScreen::test_screen_without_fields`<br>`test_mcp_server_posts.py::TestEditWorkflowScreen::test_no_fields_passed` | verde |
| 15-C34 | `test_mcp_server_errors.py::TestWriteGroupErrors::test_write_not_allowed`<br>`test_mcp_server_errors.py::TestWriteGroupErrors::test_write_limit_reached_on_stdio`<br>`test_mcp_server_errors.py::TestWriteGroupErrors::test_write_limit_reached_in_the_network_names_the_pause`<br>`test_mcp_server_errors.py::TestWriteGroupErrors::test_policy_refusals_are_never_unknown_outcome`<br>e altri 8 | verde |
| 15-C35 | `test_mcp_server_errors.py::TestWriteGroupErrors::test_conflict_uses_the_hint_of_the_phase`<br>`test_mcp_server_errors.py::TestWriteGroupErrors::test_unknown_outcome_uses_the_hint_of_the_phase`<br>`test_mcp_server_errors.py::TestWriteGroupErrors::test_phase_takes_the_request_when_none_is_given`<br>`test_mcp_server_errors.py::TestWriteGroupErrors::test_default_hints_of_the_phase_are_those_of_the_tasks`<br>e altri 7 | verde |
| 15-C36 | `test_mcp_delta.py::test_subset_becomes_the_expected_delta`<br>`test_mcp_delta.py::test_unsupported_markdown_stays_literal`<br>`test_mcp_delta.py::test_empty_text_is_a_single_newline`<br>`test_mcp_delta.py::test_result_is_a_json_string_ending_with_a_newline`<br>e altri 3 | verde |
| 15-C37 | `test_mcp_delta.py::test_round_trip_of_the_subset`<br>`test_mcp_delta.py::test_round_trip_of_the_whole_sample`<br>`test_mcp_delta.py::test_formatting_outside_the_subset_is_lost`<br>`test_mcp_delta.py::test_description_of_the_fixture_loses_nothing`<br>e altri 12 | verde |
| 15-C38 | `test_mcp_fields.py::TestValidate::test_delta_area_becomes_delta`<br>`test_mcp_fields.py::TestInputValue::test_delta_to_markdown`<br>`test_mcp_fields.py::TestInputValue::test_delta_with_lost_formatting_and_plain_strings`<br>`test_mcp_server_posts.py::TestEditPost::test_custom_fields_merged_key_by_key`<br>e altri 2 | verde |
| 15-C39 | `test_mcp_http_startup.py::TestServe::test_audit_with_bodies_stays_rejected_with_groups`<br>`test_mcp_http_writes.py::TestLogs::test_network_logs_carry_no_content_and_no_sub`<br>`test_mcp_write_groups.py::TestLogs::test_debug_logs_carry_no_written_content` | verde |
| 15-C40 | Verifica manuale: T01, esiti in `specs/bozze/verifiche-spec-15.md` | eseguita |
| 15-C41 | `test_mcp_server_startup.py::TestServe::test_service_account_warning_names_the_groups_on_stderr`<br>`test_mcp_write_groups.py::TestIdentity::test_service_account_warning_names_the_groups` | verde |
| 15-C42 | `test_post_patch.py::test_to_write_value_reduces_references_to_ids`<br>`test_post_patch.py::test_edit_base_resends_the_read_content`<br>`test_post_patch.py::test_copy_base_adds_the_announcement`<br>`test_post_patch.py::test_screen_base_translates_references`<br>e altri 3 | verde |
| 15-C43 | `test_mcp_http_startup.py::TestServe::test_write_groups_start`<br>`test_mcp_write_groups.py::TestRegistration::test_groups_beyond_tasks_register_without_errors`<br>`test_mcp_write_groups.py::TestArguments::test_invalid_arguments_are_configuration_errors`<br>`test_mcp_write_groups.py::TestArguments::test_serve_passes_the_policy`<br>e altri 9 | verde |
| 15-C44 | `test_docs_snippets.py::test_mcp_write_groups_pages` | verde |
| 15-C45 | `test_mcp_fields.py::TestValidate::test_valid_values_are_converted`<br>`test_mcp_fields.py::TestInputValue::test_datetime_epoch_to_local_iso`<br>`test_mcp_fields.py::TestInputValue::test_link_object_to_url_or_object`<br>`test_mcp_fields.py::TestInputValue::test_references_become_ids`<br>e altri 6 | verde |
| 15-C46 | `test_mcp_fields.py::TestValidate::test_required_fields`<br>`test_mcp_server_posts.py::TestCreatePost::test_draft_skips_required_fields_only`<br>`test_mcp_server_posts.py::TestEditPost::test_draft_stays_draft_and_skips_required`<br>`test_mcp_server_posts.py::TestEditPost::test_draft_still_validates` | verde |
| 15-C47 | `test_mcp_server_posts.py::TestGetWorkflowScreen::test_current_state_not_editable`<br>`test_mcp_server_posts.py::TestEditWorkflowScreen::test_not_editable` | verde |
| 15-C48 | `test_mcp_fields.py::TestFieldSpec::test_from_definition`<br>`test_mcp_fields.py::TestFieldSpec::test_from_screen`<br>`test_mcp_fields.py::TestFieldSpec::test_fixture_of_the_existing_definition`<br>`test_mcp_server_posts.py::TestGetPostForEdit::test_editable_data`<br>e altri 2 | verde |

15-C44 ha anche una parte manuale (lettura delle pagine per percorso consigliato e avvertenze):
le pagine sono state scritte in T20 con quei contenuti; la rilettura del maintainer resta da
fare prima del rilascio.

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (195 file) |
| `uv run mypy src` | verde (90 file) |
| `uv run pytest -m "not integration and not contract"` | verde (2823 test, 115 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Controlli a cricchetto: nessuno nella configurazione.

## Copertura

Totale **96,81 %** (10097/10430 righe), sopra la soglia dell'85 % e sopra la linea di partenza
(96,75 %).

| File toccato dalla spec | Copertura | Righe scoperte |
|---|---|---|
| `_post_patch.py` | 100 % | – |
| `cli/mcp.py` | 100 % | – |
| `cli/posts_write.py` | 96 % | 248, 263, 279, 294, 308, 321, 337, 515, 550, 588, 626, 872, 884, 999, 1119 |
| `mcp_server/__init__.py` | 100 % | – |
| `mcp_server/delta.py` | 93 % | 64-67, 100, 123-124, 158, 167, 175-177, 185, 247-248, 261-262, 294-295, 309-310, 327, 335, 384, 405, 438, 448, 463 |
| `mcp_server/errors.py` | 99 % | 300 |
| `mcp_server/fields.py` | 99 % | 73, 190, 348 |
| `mcp_server/http_server.py` | 92 % | 142, 168, 173-177, 182, 306 |
| `mcp_server/http_settings.py` | 98 % | 206, 315, 395-396, 406 |
| `mcp_server/rate_limit.py` | 98 % | 102 |
| `mcp_server/results.py` | 94 % | 49-50, 64, 70-71, 135-136, 143, 211 |
| `mcp_server/server.py` | 98 % | 212-213, 300, 396 |
| `mcp_server/sources.py` | 99 % | 122 |
| `mcp_server/tools_posts.py` | 100 % | – |
| `mcp_server/tools_read.py` | 98 % | 156-157 |
| `mcp_server/tools_write.py` | 96 % | 232-235 |
| `mcp_server/writes.py` | 100 % | – |

Tutti sopra la soglia dell'85 %. Le righe scoperte di `delta.py` sono rami difensivi della
conversione (nodi di mistune e attributi del delta che il sottoinsieme non produce); quelle di
`http_server.py`, `cli/posts_write.py` e `results.py` sono in gran parte di codice che la spec
non ha cambiato.

## Regole non negoziabili

| Regola | Controllo |
|---|---|
| Token e segreti mai nei log | Nessuna chiamata di log nuova nel codice della spec; nei log `DEBUG` di un flusso completo di scritture non compaiono token né contenuti (15-C39) |
| Cache del token con permessi stretti | Non toccata |
| Segreti di lunga durata nel portachiavi | Non toccati: le scritture usano le sessioni esistenti |
| Segreti e log del server di rete | Le opzioni nuove non portano segreti; `audit_log_bodies` resta rifiutato anche con i gruppi accesi; i log di rete non hanno contenuti né il `sub` della persona (15-C39); il tetto è per persona e il token di una persona non serve un'altra (15-C16) |
| Segreti fuori dal repository | Valori finti nei test; nessun segreto nel diff; la scheda delle verifiche usa id e nomi finti |
| Soglie che non scendono | Copertura 96,81 % ≥ 96,75 %; soglie e regole di ruff e mypy invariate |
| Dati personali fuori dai log | Titoli, descrizioni, commenti, valori dei campi e corpi in prova mai nei log (15-C39) |
| Nessuna operazione ripetuta | Ogni scrittura passa da `ServerContext.send_write`; un esito incerto è `unknown_outcome` con "non ripetere"; i conflitti `409` tornano al modello senza rilettura e riprova (15-C35); `client_uid` e `find_post_by_client_uid` permettono di controllare una creazione senza ripeterla (15-C24) |
| Canale stdio riservato al protocollo | Avvisi del service account sullo standard error (15-C41); nessuna stampa nuova su stdout |
| Scritture via MCP a gruppi | Gruppi registrati solo se accesi all'avvio (15-C01…C05), mai da variabili d'ambiente o file su stdio (15-C07); allowlist, tetto e prova sul server (15-C13…C17); nessuno strumento né richiesta verso eliminazione dei post, marcatura per cancellazione, area admin o elenchi di utenti e gruppi (15-C06) |

## Debiti della linea di partenza

Nessun debito aperto: nessuna violazione `P-<mm>` aperta, nessun controllo a cricchetto, copertura
misurata.

## Coerenza

- Il codice realizza spec e piano, comprese le precisazioni dopo le verifiche sul campo
  (`948f2c6`), ciascuna con la sua riga nelle "Decisioni".
- I requisiti nuovi della spec (RF-031a…RF-031e) sono nel PRD (T21), con RF-027, RF-027b…e,
  RF-028, RF-028a, RF-028f e RF-031 aggiornati. Le decisioni che cambiano il PRD hanno l'ADR
  0003.
- `CLAUDE.md`: introduzione, mappa dei moduli (`_post_patch.py`, moduli delle scritture) e Stack
  (`mistune`) aggiornati (T21); `mistune` aggiunto anche all'hook di mypy di pre-commit.
- Oltre il piano, senza cambiare il comportamento descritto: suggerimenti di conflitto propri
  per `add_comment` (rileggere con `get_post`) e `create_post` (`find_post_by_client_uid`),
  dove prima comparivano quelli dei task (T19).

## Problemi trovati

Nessun problema bloccante. Osservazioni:

- **O1, `announcement` nel corpo di `create_post`.** Il piano (riga di 15-C23) dice "corpo senza
  `announcement`"; il server invia `announcement: false`, perché il DTO di creazione lo rende
  obbligatorio e `false` è il valore predefinito di Interacta. Il comportamento della spec
  ("senza annuncio", impostazioni predefinite) è rispettato; il test lo fissa. Si può precisare
  la frase del piano.
- **O2, copertura del modulo `cli`.** Scende da 95,92 % a 95,89 % perché T03 ha spostato codice
  coperto da `cli/posts_write.py` a `_post_patch.py` (100 %): meno righe coperte al
  denominatore, nessuna riga scoperta nuova. Non blocca (la soglia è sul totale e sui file
  toccati); il numero di `cli` nella linea di partenza non si aggiorna.
- **O3, merge con `main`.** `main` ha il fix `6d12507` (bozza conservata in `posts edit`) su
  `cli/posts_write.py`, che T03 ha cambiato: il merge dà un conflitto da risolvere a mano,
  portando la logica del fix nel codice spostato e rieseguendo i controlli.
- **O4, PRD da riconfermare.** T21 ha cambiato anche le sezioni 2, 6 e 7 del PRD (ambito, dati
  scritti a nome del modello, restrizione per persona rimandata): il maintainer le rilegga.
- **O5, post di prova sul tenant.** Le verifiche di T01 hanno lasciato quattro post nella
  community di prova, da eliminare a mano dall'interfaccia (gli id sono in
  `specs/bozze/verifiche-spec-15.md`).

## Correzioni dopo la revisione del codice

La revisione del codice del branch (2026-12-02) ha trovato due difetti da correggere prima del
merge, corretti sul branch dopo questa verifica. Per ciascuno il test nuovo o aggiornato
falliva prima della correzione.

- **Allowlist dei task senza post.** `edit_task` e `delete_task` saltavano l'allowlist quando il
  task riletto non aveva `post_id`. Ora, con l'allowlist data, un task senza post si rifiuta
  con `write_not_allowed`, come i post (15-C14,
  `test_mcp_server_write.py::TestTaskAllowlist::test_task_without_post_is_refused`).
- **`DELTA_AREA` riletti.** `edit_post`, `execute_workflow_operation` ed
  `edit_workflow_screen` rimandavano i `DELTA_AREA` nella forma riletta (sola lista `[...]`),
  senza `deltaAreaFormat`, forma non verificata sul campo. Ora ogni `DELTA_AREA` inviato, riletto
  o nuovo, è `{"ops": [...]}` con `deltaAreaFormat: 1`, la forma verificata in T01 (15-C38,
  `test_mcp_server_posts.py::TestWriteDeltaAreas`, `TestEditPost::test_title_only_published`,
  `TestEditWorkflowScreen::test_patch`).

Dopo le correzioni: controlli bloccanti e `pre-commit` verdi, 2830 unit test e 115 snapshot,
238 test di contratto; copertura totale 96,81 % (10117/10450 righe), `tools_posts.py` 100 %,
`tools_write.py` 95 %. Le altre cinque osservazioni della revisione (tetto contato prima
dell'invio, link `javascript:` nel Markdown, a capo in una voce di elenco, catalogo riletto per
ogni id mancante, `_send_create` invece di `create_raw`) sono minori e restano aperte.

## Controlli dopo l'unione con `main`

Il 2026-12-02 `main` (`7d476e3`, con il fix `6d12507`: `posts edit` lascia bozza una bozza) è
stato unito nel branch. Il conflitto in `cli/posts_write.py` (osservazione O3) è risolto: il
fix `_keep_draft` resta nella CLI, la patch dei post resta in `_post_patch.py`. Sul codice
unito i controlli del passo 1 sono stati rieseguiti: ruff, format (195 file), mypy (90 file),
`mkdocs build --strict` e `pre-commit` verdi; 2833 unit test, 115 snapshot, 238 test di
contratto; copertura totale 96,81 % (10122/10455 righe), `cli/posts_write.py` 96 %,
`_post_patch.py` e `tools_posts.py` 100 %, `tools_write.py` 95 %. La revisione di sicurezza
del branch non ha trovato vulnerabilità; restano due irrobustimenti facoltativi (schemi dei
link nel Markdown, `client_uid` validato come UUID). L'esito della verifica non cambia.

## Linea di partenza

Migliorata: copertura totale 96,75 % → 96,81 %, `mcp_server` 97,09 % → 97,15 %; nuovo
`_post_patch.py` (100 %); unit test 2325 → 2833, snapshot 109 → 115; file formattati 182 → 195,
file di mypy 85 → 90. Aggiornata in `specs/00-partenza/partenza.md`.
