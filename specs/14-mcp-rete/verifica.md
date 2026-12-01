# Verifica 14 – Server MCP di rete in sola lettura, con il ponte locale

Data: 2026-12-01
Commit verificato: `003df04` sul branch `m38_mcp_rete` (da `main`; ADR 0004 `6f86552`, spec
`9b7e5da`, piano `0f6c8ab`, task `c6c320e`; T01 `6d87e5c`, T02 `79931b8`, T03 `b426458`, T04
`d5778eb`, T05 `e7ec331`, T06 `830909d`, T07 `ce0047c`, T08 `de24906`, T09 `5685224`, T10
`64cab53`, T11 `01cf0a6`, T12 `46deb9b`, T13 `663d776`, T14 `8c2e649`, T15 `057cdd0`, T16
`8f0fc75`, T17 `ff675da`, T18 `5a0d485`, T19 `1bd953a`, T20 `903b2a8`, `b3cf98c`, `76648c4`,
T21 `39f639a`, T22 `d886aaf`, T23 `b61ab29`, T24 `9891d1d`, T25 `b3a63e6`, T26 `3a016cf`, T27
`2992c2f`, T28 `815b855`, T29 `8dfee37`, T30 `88d3039`; precisazioni della spec `bf6444e`,
`66dc0d6`, in T27–T29; guida sul rischio dei contenuti `003df04`)
Esito: **nessun problema bloccante**. Spec chiusa.

## Task

30 su 30 spuntati, compreso T20 (`manuale`) con l'esito compilato.

- T20, prove sul campo del 2026-12-01 (`specs/bozze/verifiche-spec-14.md`): prove 1, 2 e 3
  riuscite; la 3 dopo T22 (voce del portachiavi oltre il limite di Windows), T23 (timeout della
  verifica presso Google trattato come `401`) e T24 (arresto bloccato dagli stream aperti),
  emersi durante la prova. Prova 4, informativa: il connettore diretto di Claude Desktop non
  raggiunge un nome interno, il ponte è necessario.
- T25–T28 vengono dalla revisione del codice del 2026-12-01 (dieci risultati, tutti chiusi);
  T29 e T30 dalla revisione di sicurezza delle spec 11, 12 e 13, fatti qui per scelta del
  maintainer.
- La revisione di sicurezza dei commit della spec non ha trovato vulnerabilità di gravità alta
  o media.

## Tracciabilità criteri → test

55 criteri, tutti con almeno un test automatico; nessun riferimento a criteri inesistenti. La
"Verifica manuale" della spec ha l'esito registrato in T20.

| Criterio | Test | Esito |
|---|---|---|
| 14-C01 | `test_mcp_http_startup.py::TestServeStdio::test_stdio_is_the_default`<br>`test_mcp_server_startup.py::TestToolListSinceSpec11::test_only_identity_description_changed` | verde |
| 14-C02 | `test_mcp_http_tools.py::TestToolList::test_network_list_matches_stdio_without_writes` | verde |
| 14-C03 | `test_cli_mcp.py::TestMcpBridge::test_without_the_extra_exits_2`<br>`test_cli_mcp.py::TestMcpServeNetwork::test_without_the_extra_exits_2` | verde |
| 14-C04 | `test_cli_mcp.py::TestMcpServeNetwork::test_network_option_with_stdio_exits_2` | verde |
| 14-C05 | `test_cli_mcp.py::TestMcpServeNetwork::test_network_refusals_exit_2`<br>`test_mcp_http_startup.py::TestServe::test_service_account_profile_is_rejected` | verde |
| 14-C06 | `test_cli_mcp.py::TestMcpServeNetwork::test_network_refusals_exit_2`<br>`test_mcp_http_startup.py::TestServe::test_task_writes_are_rejected` | verde |
| 14-C07 | `test_mcp_http_startup.py::TestServe::test_audit_with_bodies_or_raw_is_rejected` | verde |
| 14-C08 | `test_mcp_http_startup.py::TestServe::test_valid_settings_reach_the_listener`<br>`test_mcp_http_startup.py::TestSettings::test_https_and_loopback_public_url_are_accepted`<br>`test_mcp_http_startup.py::TestSettings::test_plain_http_public_url_is_rejected` | verde |
| 14-C09 | `test_cli_mcp.py::TestMcpServeNetwork::test_network_refusals_exit_2`<br>`test_mcp_http_startup.py::TestSettings::test_missing_required_setting_is_named` | verde |
| 14-C10 | `test_mcp_http_startup.py::TestSecrets::test_bad_secret_file_is_named_without_its_content`<br>`test_mcp_http_startup.py::TestSecrets::test_short_server_key_is_rejected` | verde |
| 14-C11 | `test_mcp_http_startup.py::TestStateDir::test_missing_state_dir_is_created_private`<br>`test_mcp_http_startup.py::TestStateDir::test_open_state_dir_is_rejected` | verde |
| 14-C12 | `test_mcp_http_startup.py::TestSettings::test_tls_needs_both_files`<br>`test_mcp_http_tls.py::test_server_answers_over_https_with_certificate_and_key` | verde |
| 14-C13 | `test_mcp_http_startup.py::TestSettings::test_defaults`<br>`test_mcp_http_startup.py::TestSettings::test_precedence` | verde |
| 14-C14 | `test_cli_mcp.py::TestMcpServeNetwork::test_no_option_takes_a_secret_value`<br>`test_mcp_http_startup.py::TestSettings::test_no_setting_takes_a_secret_value`<br>`test_mcp_http_startup.py::TestSettings::test_unknown_option_is_rejected`<br>`test_mcp_http_startup.py::TestSettings::test_unknown_table_key_is_named_without_its_value` | verde |
| 14-C15 | `test_mcp_http_auth.py::TestStartup::test_no_request_and_no_browser_until_the_first_request` | verde |
| 14-C16 | `test_mcp_http_auth.py::TestProtectedResource::test_metadata_declare_openid_and_email`<br>`test_mcp_http_auth.py::TestProtectedResource::test_request_without_valid_bearer_gets_401` | verde |
| 14-C17 | `test_mcp_http_sessions.py::TestPersonPerRequest::test_each_person_gets_their_own_identity` | verde |
| 14-C18 | `test_mcp_http_sessions.py::TestPersonPerRequest::test_slow_call_of_one_person_does_not_block_the_others` | verde |
| 14-C19 | `test_mcp_http_sessions.py::TestPersonPerRequest::test_renewed_google_token_is_used_for_the_next_exchange` | verde |
| 14-C20 | `test_mcp_http_sessions.py::TestPersonPerRequest::test_rejected_exchange_asks_to_sign_in_again`<br>`test_mcp_http_sessions.py::TestPersonPerRequest::test_token_rejected_by_google_gets_401_before_the_tool`<br>`test_mcp_server_errors.py::TestFormat::test_network_authentication_hint`<br>`test_mcp_server_errors.py::TestFormat::test_session_in_network_mode_uses_the_network_hint` | verde |
| 14-C21 | `test_mcp_http_sessions.py::TestPersonSessions::test_idle_session_is_closed_and_rebuilt`<br>`test_mcp_http_sessions.py::TestPersonSessions::test_least_recently_used_session_is_closed_over_the_cap`<br>`test_mcp_http_sessions.py::TestPersonSessions::test_session_in_use_is_not_closed`<br>`test_mcp_http_sessions.py::TestPersonSessions::test_session_within_idle_timeout_is_kept` | verde |
| 14-C22 | `test_mcp_http_sessions.py::TestRateLimit::test_third_call_in_a_minute_is_rate_limited` | verde |
| 14-C23 | `test_mcp_http_tools.py::TestIdentity::test_network_identity_is_personal` | verde |
| 14-C24 | `test_mcp_http_tools.py::TestParity::test_errors_have_the_same_text`<br>`test_mcp_http_tools.py::TestParity::test_read_tools_return_the_same_results` | verde |
| 14-C25 | `test_mcp_http_auth.py::TestRegistration::test_claude_code_metadata_document_is_accepted`<br>`test_mcp_http_auth.py::TestRegistration::test_only_loopback_redirects_register` | verde |
| 14-C26 | `test_mcp_http_auth.py::TestConsent::test_consent_page_first_then_remembered` | verde |
| 14-C27 | `test_mcp_http_auth.py::TestState::test_state_files_hold_no_clear_secret` | verde |
| 14-C28 | `test_mcp_http_auth.py::TestState::test_restart_with_the_same_key_keeps_the_login`<br>`test_mcp_http_auth.py::TestState::test_unreadable_state_means_signing_in_again` | verde |
| 14-C29 | `test_mcp_http_auth.py::TestState::test_new_client_secret_keeps_the_state_readable`<br>`test_mcp_http_logs.py::TestServerKeys::test_derived_keys_are_distinct` | verde |
| 14-C30 | `test_mcp_http_logs.py::TestAccessLog::test_access_line_has_no_query`<br>`test_mcp_http_tls.py::test_uvicorn_access_log_is_off` | verde |
| 14-C31 | `test_mcp_http_logs.py::TestAccessLog::test_full_flow_logs_no_secret_and_no_personal_data` | verde |
| 14-C32 | `test_mcp_http_logs.py::TestAccessLog::test_full_flow_logs_no_secret_and_no_personal_data`<br>`test_mcp_http_logs.py::TestServerKeys::test_opaque_id_is_stable_and_keyed` | verde |
| 14-C33 | `test_mcp_http_logs.py::TestHealth::test_health_is_minimal_and_unauthenticated` | verde |
| 14-C34 | `test_mcp_bridge_stdio.py::test_bridge_stdout_carries_only_the_protocol` | verde |
| 14-C35 | `test_mcp_bridge.py::TestForwarding::test_first_start_signs_in_and_later_starts_reuse_the_tokens`<br>`test_mcp_bridge.py::TestForwarding::test_rejected_renewal_opens_the_browser_again`<br>`test_mcp_bridge.py::TestStore::test_large_values_are_split_within_the_windows_limit`<br>`test_mcp_bridge.py::TestWindowsLimit::test_damaged_part_reads_as_no_saved_sign_in`<br>`test_mcp_bridge.py::TestWindowsLimit::test_login_is_kept_across_starts_within_the_windows_limit`<br>`test_mcp_bridge.py::TestWindowsLimit::test_previous_single_entry_format_is_still_read`<br>`test_mcp_bridge.py::TestWindowsLimit::test_rejected_write_warns_and_the_bridge_keeps_working`<br>`test_mcp_bridge.py::TestWindowsLimit::test_shorter_write_removes_the_extra_parts` | verde |
| 14-C36 | `test_mcp_bridge.py::TestTwoBridges::test_two_bridges_started_together_sign_in_once` | verde |
| 14-C37 | `test_cli_mcp.py::TestMcpBridge::test_without_keychain_exits_2`<br>`test_mcp_bridge.py::TestKeychainRequired::test_bridge_refuses_to_start_without_a_system_keychain` | verde |
| 14-C38 | `test_mcp_bridge.py::TestBridgeErrors::test_sign_in_cancelled_or_expired`<br>`test_mcp_bridge.py::TestBridgeErrors::test_unreachable_server` | verde |
| 14-C39 | `test_cli_mcp.py::TestMcpBridge::test_logout`<br>`test_mcp_bridge.py::TestLogout::test_logout_removes_the_entry_without_network`<br>`test_mcp_bridge.py::TestLogout::test_logout_removes_the_index_and_every_part`<br>`test_mcp_bridge.py::TestLogout::test_logout_without_entry_reports_nothing_removed` | verde |
| 14-C40 | `test_mcp_http_auth.py::TestNoBrowser::test_server_modules_do_not_use_the_browser`<br>`test_mcp_http_auth.py::TestNoBrowser::test_server_never_opens_the_browser` | verde |
| 14-C41 | `test_mcp_bridge.py::TestLogout::test_public_logout_has_the_same_effect`<br>`test_mcp_bridge.py::TestPublicBridge::test_bridge_opens_the_keychain_then_starts_the_proxy`<br>`test_mcp_http_startup.py::TestServeStdio::test_stdio_is_the_default` | verde |
| 14-C42 | `test_mcp_http_auth.py::TestGoogleVerification::test_a_token_expiring_sooner_is_verified_again_at_its_expiry`<br>`test_mcp_http_auth.py::TestGoogleVerification::test_a_verification_is_remembered_for_five_minutes` | verde |
| 14-C43 | `test_mcp_bridge.py::TestGoogleUnavailable::test_bridge_reports_503_without_opening_the_browser`<br>`test_mcp_http_auth.py::TestGoogleVerification::test_google_not_answering_gives_503_not_401`<br>`test_mcp_http_auth.py::TestGoogleVerification::test_token_rejected_by_google_still_gets_401` | verde |
| 14-C44 | `test_mcp_http_tls.py::test_stop_with_an_open_stream_ends_within_five_seconds` | verde |
| 14-C45 | `test_mcp_bridge.py::TestLiveBridges::test_second_live_bridge_uses_the_tokens_renewed_by_the_first` | verde |
| 14-C46 | `test_mcp_http_auth.py::TestGoogleProxyAndRenewal::test_verification_goes_through_the_environment_proxy` | verde |
| 14-C47 | `test_mcp_bridge.py::TestLiveBridges::test_failed_renewal_on_the_server_keeps_the_tokens_and_the_browser_closed`<br>`test_mcp_http_auth.py::TestGoogleProxyAndRenewal::test_google_not_answering_the_renewal_gives_503_and_keeps_the_refresh_token` | verde |
| 14-C48 | `test_mcp_http_sessions.py::TestPersonPerRequest::test_queued_calls_of_one_person_do_not_use_up_the_thread_pool` | verde |
| 14-C49 | `test_mcp_http_startup.py::TestReviewFixes::test_missing_tls_certificate_is_named`<br>`test_mcp_http_startup.py::TestReviewFixes::test_unreadable_file_is_named_without_its_content` | verde |
| 14-C50 | `test_mcp_server_startup.py::TestServe::test_third_party_messages_keep_numbers_and_never_break` | verde |
| 14-C51 | `test_mcp_bridge.py::TestLockHeldElsewhere::test_lock_held_by_another_bridge_gives_a_readable_error` | verde |
| 14-C52 | `test_mcp_http_sessions.py::TestPersonSessions::test_failing_close_of_an_evicted_session_does_not_leak` | verde |
| 14-C53 | `test_mcp_http_startup.py::TestReviewFixes::test_invalid_numbers_are_rejected`<br>`test_mcp_http_startup.py::TestReviewFixes::test_whole_decimal_is_accepted` | verde |
| 14-C54 | `test_mcp_server_write.py::TestUnknownOutcome::test_unreadable_response_to_a_write_is_an_unknown_outcome` | verde |
| 14-C55 | `test_cli_auth.py::TestAuthLogoutGoogle::test_keychain_failure_never_claims_the_session_removed` | verde |

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (182 file) |
| `uv run mypy src` | verde (85 file) |
| `uv run pytest -m "not integration and not contract"` | verde (2325 test, 109 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Controlli a cricchetto: nessuno nella configurazione.

## Copertura

Totale **96,75 %** (8960/9261 righe), sopra la soglia dell'85 % e sopra la linea di partenza
(96,66 %).

| File toccato dalla spec | Copertura | Righe scoperte |
|---|---|---|
| `auth.py` | 94,83 % | 53-60, 65, 81, 106, 326-328, 410, 440-441, 455, 564-565, 573 |
| `cli/auth.py` | 95,98 % | 152-153, 179-181, 365, 377-381, 437 |
| `cli/mcp.py` | 100 % | – |
| `config.py` | 100 % | – |
| `mcp_server/__init__.py` | 100 % | – |
| `mcp_server/access_log.py` | 100 % | – |
| `mcp_server/bridge_client.py` | 96,83 % | 114, 140, 158, 210-211, 351, 529-531 |
| `mcp_server/errors.py` | 99,12 % | 236 |
| `mcp_server/google_check.py` | 100 % | – |
| `mcp_server/http_server.py` | 92,31 % | 138, 164, 169-173, 178, 299 |
| `mcp_server/http_settings.py` | 97,58 % | 224, 304-305, 315 |
| `mcp_server/keys.py` | 100 % | – |
| `mcp_server/rate_limit.py` | 98,04 % | 81 |
| `mcp_server/results.py` | 92,74 % | 44-45, 59, 65-66, 128-129, 136, 203 |
| `mcp_server/server.py` | 98,00 % | 163-164, 191 |
| `mcp_server/sources.py` | 99,01 % | 115 |
| `mcp_server/tools_read.py` | 98,06 % | 147-148 |

Tutti sopra la soglia dell'85 %. Le righe scoperte di `http_server.py` sono il caso di una
richiesta senza persona (che fastmcp ferma prima con `401`), i metodi `get_many`, `ttl` e
`ttl_many` del wrapper dell'archivio, che fastmcp non usa in questi percorsi, e `run_http()`,
sostituita nei test dal server uvicorn costruito con `make_uvicorn_server()`; quelle di
`auth.py` e `cli/auth.py` sono di codice che la spec non ha cambiato.

## Regole non negoziabili

| Regola | Controllo |
|---|---|
| Token e segreti mai nei log | Log di accesso senza query (14-C30); bearer, token Google, codici, `state`, refresh token, client secret assenti da tutti i log di un flusso completo (14-C31); argomenti testuali dei log di terze parti mascherati e testo redatto, numeri conservati (14-C50); `503` senza token nel corpo né nei log (14-C43, 14-C47) |
| Cache del token con permessi stretti | Le sessioni per persona usano una `MemoryTokenCache` propria; la cache su file non è toccata; logout invariato salvo il messaggio di T30 |
| Segreti di lunga durata nel portachiavi | Il ponte conserva token e registrazione solo nel portachiavi, divisi in parti entro il limite di Windows; senza portachiavi o con un backend in chiaro esce con `2` e non scrive file (14-C35, 14-C37) |
| Segreti e log del server di rete | Archivio cifrato con chiave derivata dalla chiave del server, mai dal client secret (14-C27, 14-C29); segreti solo da file `0o600` (14-C10, 14-C49); `audit_log_bodies` e `audit_log_raw` rifiutati (14-C07); persone con id opaco (14-C32); service account rifiutato (14-C05); il token di una persona non serve un'altra (14-C17) |
| Segreti fuori dal repository | Valori finti e riconoscibili nei test; nessun segreto nel diff. La scheda delle prove riporta il nome del server e identificativi opachi, nessuna email né token |
| Soglie che non scendono | Copertura 96,75 % ≥ 96,66 %; soglie e regole di ruff e mypy invariate |
| Dati personali fuori dai log | Persone solo con id opaco (14-C32); prova 2 sul campo: 0 occorrenze di email, domini e cognomi nel journal |
| Nessuna operazione ripetuta | Il server non ritenta verso Google né Interacta (14-C43, 14-C47); un esito incerto di una scrittura MCP è `unknown_outcome`, anche con una risposta illeggibile (14-C54) |
| Canale stdio riservato al protocollo | Ponte come sottoprocesso: solo JSON-RPC su stdout (14-C34); il server non apre mai il browser (14-C40) |
| Scritture via MCP a gruppi | In rete `--enable-task-writes` è rifiutato all'avvio (14-C06): il server di rete è in sola lettura |

## Debiti della linea di partenza

Nessun debito aperto: nessuna violazione `P-<mm>` aperta, nessun controllo a cricchetto, copertura
misurata.

## Coerenza

- Il codice realizza spec e piano, comprese le precisazioni del 2026-12-01 (14-C42…14-C55),
  ciascuna con la sua riga nelle "Decisioni" e i suoi task.
- I requisiti nuovi della spec (RF-028a…g, RF-029a, RF-029b, RNF-014a, RNF-014b) sono nel PRD
  (T21), aggiornati con le precisazioni successive (RF-027c, RF-028a, RF-028c, RF-028d,
  RF-029a, RF-029b). Le decisioni che cambiano il PRD hanno l'ADR 0003 e l'ADR 0004.
- `CLAUDE.md`: introduzione, mappa dei moduli e Stack aggiornati (T21, T27).
- T29 e T30 correggono comportamenti delle spec 11 e 10/13: sono nella spec 14 per scelta del
  maintainer, dichiarata in testa alla spec.

## Problemi trovati

Nessun problema bloccante. Osservazioni:

- **O1, prova sul campo delle correzioni successive.** Il server `custom-app-1` e la postazione
  Windows hanno il codice di T24; T25–T30 sono coperti dai test automatici ma non provati sul
  campo. La prova più utile è T25: Claude Desktop aperto per più di un'ora, senza che il browser
  si riapra.
- **O2, nome del server nella scheda delle prove.** `specs/bozze/verifiche-spec-14.md` riporta il
  nome DNS interno del server. Non è un segreto né un dato personale, ma finisce nel repository
  pubblico: va bene così solo se l'ente lo accetta.

## Linea di partenza

Migliorata: copertura totale 96,66 % → 96,75 %, `mcp_server` 96,94 % → 97,09 %, `cli` 95,88 % →
95,92 %, `auth.py` 94,81 % → 94,83 %, `keychain.py` 92,98 % → 96,49 %; unit test 2090 → 2325,
snapshot 108 → 109. Aggiornata in `specs/00-partenza/partenza.md`.
