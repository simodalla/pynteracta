# Verifica 18 – Difese del server MCP

Data: 2026-12-07
Commit verificato: `aabfd61` su `m42_mcp_difese`, da `main` `022aa8a`.

## Task

T01–T12 spuntati, nessun task manuale.

| Task | Commit |
|---|---|
| T01 – Caratterizzazione del ponte e dello stato del server di rete | `6eec775` |
| T02 – Contratti su fastmcp e py-key-value | `6ebbe02` |
| T03 – Le scritture dei task contano nel tetto | `978a1de` |
| T04 – Descrizioni dei task con il limite, tetto per persona in rete | `70e0569` |
| T05 – Fase di scrittura con strumento, gruppo e id; modulo della traccia | `d88c5f7` |
| T06 – Traccia delle scritture su stdio | `b88ddd0` |
| T07 – Traccia in rete e assenza di contenuti | `2055807` |
| T08 – Scadenza delle registrazioni dei client | `a8767be` |
| T09 – Pulizia delle voci scadute | `f1e1ab3` |
| T10 – Scadenza alle registrazioni già salvate | `9876374` |
| T11 – Documentazione del sito | `2e35615` |
| T12 – Chiusura: PRD e CLAUDE.md | `aabfd61` |

## Criteri → test

I file sono in `tests/unit/`. Tutti i test citati sono verdi sul commit verificato.

| Criterio | Test | Esito |
|---|---|---|
| 18-C01 | `test_mcp_write_groups.py::TestTaskCap::test_third_task_write_is_refused_without_a_request` (3 casi) | verde |
| 18-C02 | `test_mcp_write_groups.py::TestTaskCap` (contatore unico tra gruppi), `::TestContext::test_send_write_of_tasks_is_counted` | verde |
| 18-C03 | `test_mcp_write_groups.py::TestTaskCap` (che cosa conta), `test_mcp_writes.py` (ogni gruppo conta) | verde |
| 18-C04 | `test_mcp_write_groups.py::TestTaskCap` (`writes_remaining` con i soli task, in prova) | verde |
| 18-C05 | `test_mcp_http_writes.py::TestPersonBudget::test_task_writes_count_per_person` | verde |
| 18-C06 | `test_mcp_server_write.py` (la frase del limite nelle tre descrizioni), snapshot dell'elenco degli strumenti | verde |
| 18-C07 | `test_mcp_write_trace.py::TestTraceOnStdio::test_one_ok_line_per_write` (8 strumenti) | verde |
| 18-C08 | `test_mcp_write_trace.py::TestTraceOnStdio::test_failed_write_has_its_outcome` (8 strumenti × `409`, timeout, `403`), `::test_unreadable_answer_is_unknown_outcome` | verde |
| 18-C09 | `test_mcp_write_trace.py::TestTraceOnStdio::test_allowlist_refusal`, `::test_limit_refusal` (8 strumenti ciascuno) | verde |
| 18-C10 | `test_mcp_write_trace.py::TestTraceOnStdio::test_dry_run` (8 strumenti) | verde |
| 18-C11 | `test_mcp_write_trace.py::TestTraceOnStdio::test_reads_and_caller_errors_leave_no_line` | verde |
| 18-C12 | `test_mcp_http_logs.py::TestWriteTrace::test_trace_person_is_the_one_of_the_access_line`, `test_mcp_write_trace.py::TestNoContentOnStdio`, `test_mcp_http_sessions.py::…::test_trace_person_is_the_opaque_id_of_the_request`, `test_mcp_write_groups.py::…::test_trace_person_on_stdio_is_nobody` | verde |
| 18-C13 | `test_mcp_http_logs.py::TestWriteTrace::test_logs_carry_no_content_no_sub_and_no_token` (invio, prova), `test_mcp_write_trace.py::TestNoContentOnStdio::test_trace_has_no_person_and_logs_no_content` (invio, prova), `::TestLogWrite` (elenco chiuso dei campi) | verde |
| 18-C14 | `test_mcp_server_stdio.py::test_write_trace_goes_to_stderr` (processo vero) | verde |
| 18-C15 | `test_mcp_http_state.py::TestRegistrationExpiry::test_registration_without_tokens_expires` (durata predefinita e impostata) | verde |
| 18-C16 | `test_mcp_http_state.py::TestRegistrationExpiry::test_tokens_obtained_postpone_the_expiry` (scambio, rinnovo), `::test_without_new_tokens_the_expiry_stays` | verde |
| 18-C17 | `test_mcp_http_startup.py::TestSettings::test_precedence[client_registration_ttl…]`, `::test_client_registration_ttl_defaults_to_thirty_days`, `::test_invalid_client_registration_ttl_is_named` (24 casi); `test_cli_mcp.py::…::test_client_registration_ttl_reaches_serve`, `::test_client_registration_ttl_must_be_a_whole_number`, `::test_network_refusals_exit_2[ttl_zero, ttl_negative]` | verde |
| 18-C18 | `test_mcp_http_state.py::TestCleanupOfTheServer::test_startup_removes_only_expired_entries`, `::TestStateCleaner::test_cleans_once_at_startup_and_stops_at_shutdown` | verde |
| 18-C19 | `test_mcp_http_state.py::TestCleanupOfTheServer::test_running_server_removes_entries_as_they_expire`, `::TestStateCleaner::test_cleans_again_at_every_interval` | verde |
| 18-C20 | `test_mcp_http_state.py::TestCleanupOfTheServer::test_failing_cleanup_does_not_stop_the_server`, `::TestStateCleaner::test_an_error_is_a_warning_with_its_type_only`, `::TestStoreLogger::test_key_value_logger_is_quieted_and_redacted`, `::TestLegacyRegistrations::test_failure_of_the_whole_step_does_not_stop_the_server` | verde |
| 18-C21 | `test_mcp_http_state.py::TestLegacyRegistrations` (scadenza all'avvio e token senza nuova registrazione, scadenza contata da quell'avvio, secondo avvio, voce di un'altra chiave byte per byte, file non capito in 4 forme, voci con scadenza non riscritte) | verde |
| 18-C22 | `test_mcp_bridge.py::TestRegistrationExpired::test_bridge_registers_and_signs_in_again` | verde |
| 18-C23 | nessun test con marker: come approvato in `tasks.md` (T11) si verifica con `uv run mkdocs build --strict` (verde) e rileggendo le quattro pagine | verde |

22 criteri su 23 hanno almeno un test con il marker `# criterio: 18-Cmm`. 18-C23 riguarda la
documentazione: `mkdocs build --strict` passa e le pagine contengono ciò che il criterio
chiede (`docs/guides/mcp-server.md`: tetto per tutti i gruppi, avviso per chi usa i soli task,
sezione "Keep a trace: the write trace" con i campi; `docs/guides/mcp-network-server.md`:
`client_registration_ttl` nella tabella, `person` nella traccia, sezione "Client registrations
and state cleanup"; `docs/cli.md`: `--client-registration-ttl` e `--max-writes`;
`docs/logging.md`: evento `mcp.write`). Nessun riferimento a criteri inesistenti.

## Prova del test prima del codice

I test marcati sono stati rieseguiti su una copia di `src/` senza la correzione
(`PYTHONPATH` sulla copia; `pynteracta.__file__` punta alla copia).

| `src/` | Test | Esito |
|---|---|---|
| `d88c5f7` (prima di T06) | `TestTraceOnStdio`, `test_write_trace_goes_to_stderr` | 58 rossi, 1 verde (18-C11: nessuna riga, vero anche prima) |
| `b88ddd0` (prima di T07) | `TestWriteTrace` in rete | 3 rossi su 3 |
| attuale, con il tetto che salta il gruppo `tasks` | `TestTaskCap`, tetto per persona, `test_send_write_of_tasks_is_counted` | 14 rossi, 6 verdi (i casi che non dipendono dai task) |
| attuale, senza la durata passata al provider | `TestRegistrationExpiry`, pulizia del server, ponte | 6 rossi, 2 verdi (il rinvio della scadenza, vero anche senza scadenza) |
| attuale, senza il `lifespan` della pulizia | `TestCleanupOfTheServer`, `TestLegacyRegistrations` | 12 rossi, 1 verde (voci con scadenza non riscritte) |

I test di T01 e T02 sono caratterizzazioni e contratti: verdi prima e dopo, come previsto.
Per i due gruppi dove il `src/` di prima non si importa con i test di oggi (simboli nuovi), la
prova toglie dal codice attuale la sola correzione.

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (202 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde (3113 test, 115 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Nessun controllo a cricchetto.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 96,89 % (10206/10534) | 96,91 % (10380/10711) | ≥ 85 % e non sotto la partenza: rispettata |
| `mcp_server` | 97,28 % | 97,34 % (2888/2967) | – |
| `cli` | 96,02 % | 96,02 % (3019/3144) | – |

File di codice toccati dalla spec, tutti ≥ 85 %:

| File | Copertura | Righe scoperte |
|---|---|---|
| `mcp_server/trace.py` (nuovo) | 100 % | – |
| `mcp_server/state_cleanup.py` (nuovo) | 97 % (86/89) | 74-75 (file di informazioni illeggibile), 95 (`client_id` non testuale) |
| `mcp_server/server.py` | 98 % (225/229) | 224-225, 341, 438: non della spec |
| `mcp_server/sources.py` | 99 % | 130: non della spec |
| `mcp_server/errors.py` | 99 % | 371: non della spec |
| `mcp_server/writes.py` | 100 % | – |
| `mcp_server/tools_write.py` | 96 % | 247-250: non della spec |
| `mcp_server/tools_posts.py` | 100 % | – |
| `mcp_server/http_server.py` | 93 % | 155, 181, 186-190, 195, 334: non della spec |
| `mcp_server/http_settings.py` | 98 % | 209, 321, 401-402, 412: non della spec |
| `mcp_server/__init__.py`, `cli/mcp.py` | 100 % | – |

## Regole non negoziabili

- **Token e segreti mai nei log**: i log nuovi sono quattro. `mcp.write` porta solo campi di
  un elenco chiuso (`tool`, `group`, `outcome`, `category`, quattro id, `person`);
  `mcp.state_cleanup_failed` il solo tipo dell'errore; `mcp.state_registrations_expiring` e
  `mcp.state_registrations_unreadable` un conteggio. I test 18-C13 cercano bearer, token e
  refresh token Google, client secret e chiave del server in tutti i log e non li trovano. Il
  logger `key_value` passa dal gestore che toglie tracce e argomenti.
- **Dati personali fuori dai log**: nessun titolo, testo, valore di campo, nome o email nei
  log, su stdio e in rete (18-C13, con valori riconoscibili). Gli id di utenti e gruppi non
  hanno un nome ammesso nella riga.
- **Segreti e log del server MCP di rete**: le persone compaiono con l'identificativo opaco,
  lo stesso della riga di accesso (18-C12); il `sub` non esce da `PersonSessions`. La scadenza
  delle registrazioni già salvate decifra in memoria e riscrive attraverso l'archivio cifrato:
  niente in chiaro su disco. La durata è un numero, non un segreto.
- **Canale stdio**: la traccia esce sullo standard error, lo standard output resta solo
  protocollo (18-C14, processo vero).
- **Nessuna operazione ripetuta verso Interacta**: nessun ritentativo nuovo; il tetto conta le
  scritture partite; la pulizia non tocca Interacta.
- **Scritture via MCP a gruppi, difese sul server**: nessuno strumento nuovo; il tetto ora
  copre anche i task (ADR 0008).
- **Soglie che non scendono**: copertura in aumento, nessuna regola di ruff o ty allentata
  (un `PLR0911` in `trace.py` è stato risolto dividendo la funzione, non con un `noqa`).
- **Cache del token, portachiavi, segreti fuori dal repository**: non toccati; chiavi e
  segreti dei test sono finti.

## Coerenza

Il codice fa ciò che dicono spec e piano. Scostamenti dal piano, senza effetto sul
comportamento:

- `trace.py` importa `mcp_server.errors`, che importa fastmcp: il piano diceva "non importa
  fastmcp". Il modulo è usato solo da `server.py`, che fastmcp lo importa già.
- La durata arriva a `serve()` dentro le impostazioni `http`, come le altre impostazioni di
  rete, non come argomento a sé.
- La durata si imposta sul provider con l'attributo `_client_registration_ttl_seconds`:
  `GoogleProvider` non accetta l'argomento di `OAuthProxy`. Il contratto è fissato in
  `test_mcp_fastmcp_contract.py` (T02).
- Il ponte riconosceva già una registrazione sparita (T01): nessuna modifica a
  `bridge_client.py`.
- Oltre a quanto elencato nel piano, la riga porta `comment_id` per `add_comment` (l'id di ciò
  che è stato creato, 18-C07) e due eventi di log con il solo conteggio per le registrazioni
  già salvate.

PRD aggiornato in T12: nuovi RNF-014c e RNF-014d (i "Requisiti nuovi" della spec, con gli
stessi id); RF-027b, RF-028a e RNF-014b precisati; RF-031 e RF-031b realizzati nella parte di
ADR 0008; §1, §6 e storia. `CLAUDE.md`: sintesi e tabella dei moduli. ADR 0008 è l'ADR della
modifica al tetto.

`ROADMAP.md`: riga 0.19.3 ⏳, M42 (resta ⏳ fino al rilascio). `PROGRESS.md`: sezione M42.

## Linea di partenza

Aggiornata:

- totale 96,89 % → 96,91 %;
- `mcp_server` 97,28 % → 97,34 %;
- unit test 2945 → 3113; file formattati 198 → 202.

Debiti aperti della linea di partenza: nessuna violazione `P-<mm>` aperta, nessun controllo "da
preparare".

## Problemi

Nessuno.
