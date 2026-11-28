# Verifica 12 – Chiave di cache coerente al logout

Data: 2026-11-28
Commit verificato: `c2a24a6` su `bugfix_logout_cache_key`, portato in avanti su `main`. Il branch
era già unito con `cfce7a9` (commit della spec `a53b629`, `525b097`, `dbd3e25`); dopo è entrata
anche la spec 11, quindi la verifica copre il codice attuale con le due spec insieme.

## Task

T01 e T02 spuntati; T03 è questa chiusura. Nessun task manuale.

## Criteri → test

| Criterio | Test | Esito |
|---|---|---|
| 12-C01 | `tests/unit/test_auth.py::TestClearCachedToken::test_google_profile_with_leftover_sa_key_clears_profile_entry`; `tests/unit/test_cli_auth.py::TestAuthLogoutGoogle::test_google_profile_with_leftover_sa_key`; `tests/unit/test_google_login.py::TestLogout::test_leftover_sa_key_clears_profile_entry` | verde (rossi prima di T01) |
| 12-C02 | `tests/unit/test_auth.py::TestClearCachedToken::test_service_account_profile_clears_client_id_entry` | verde (caratterizzazione) |
| 12-C03 | `tests/unit/test_google_login.py::TestLogin::test_success_from_service_account_clears_both_entries` | verde (rosso prima di T01) |
| 12-C04 | `tests/unit/test_auth.py::TestClearCachedToken::test_reports_whether_a_token_was_removed`, `::test_legacy_entry_alone_counts_as_removed`, `::test_memory_cache_reports_nothing_removed`; `tests/unit/test_cli_auth.py::TestAuthLogoutGoogle::test_service_account_profile_output_unchanged`, `::test_service_account_profile_with_cached_token`, `::test_google_profile_without_cached_token`; `TestAuthLogoutNothingToDo::test_revoke_on_service_account_profile`, `::test_no_note_when_there_is_something_to_do`, `::test_no_note_without_flags`; `tests/unit/test_google_login.py::TestLogout::test_cache_cleared_false_without_cached_token`, `::test_without_keychain_clears_cache_and_reports` | verde (sette rossi sul codice di T01, prima di T02) |

Nessun riferimento a criteri inesistenti.

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (161 file) |
| `uv run mypy src` | verde (77 file) |
| `uv run pytest -m "not integration and not contract"` | verde (2088 test, 108 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Nessun controllo a cricchetto.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 96,64 % (7985/8263) | 96,66 % (7995/8271) | ≥ 85 % e non sotto la partenza: rispettata |
| `auth.py` | 94,04 % | 94,81 % (274/289) | ≥ 85 %: rispettata |
| `google_login.py` | 95,56 % | 95,58 % (216/226) | ≥ 85 %: rispettata |
| `cli` (`cli/auth.py`) | 95,87 % | 95,88 % (`cli/auth.py` 95,89 %, 210/219) | ≥ 85 %: rispettata |

Righe scoperte nei file toccati, tutte fuori dal codice della spec: `auth.py` 51-58, 63, 79, 104,
324-326, 408, 438-439, 453, 562-563, 571; `google_login.py` 69-70, 72, 158-160, 171-172, 180, 211;
`cli/auth.py` 152-153, 179-181, 365, 377-381, 437.

## Regole non negoziabili

- Token e segreti mai nei log: nessun log nuovo; i messaggi nuovi citano solo il nome del
  profilo, mai token, percorso della chiave o `client_id`. La spec rafforza la regola di fatto: il
  logout non lascia più un token valido su disco.
- Cache del token con permessi stretti: invariata; la spec cambia solo quale file si elimina.
- Segreti di lunga durata solo nel portachiavi, segreti fuori dal repository: non toccati; nei
  test solo la chiave finta di `tests/fixtures/sa_key.json`.
- Soglie che non scendono: copertura migliorata, nessuna regola allentata.
- Dati personali fuori dai log: nessun dato personale nuovo nei messaggi.
- Nessuna operazione ripetuta verso Interacta: il logout non fa chiamate nuove.
- Canale stdio del server MCP: non toccato.

## Coerenza

Il codice fa ciò che dicono spec e piano: voce scelta da `auth_method`, login che elimina la voce
vecchia e quella nuova, `clear` che restituisce `bool` con il protocollo `TokenCache` a
`bool | None`, nota della CLI e `cache_cleared` veritieri, `docs/cli.md` aggiornato. Nessun
requisito nuovo; RF-026e precisato nel PRD con la chiusura, senza contraddire PRD né ADR.

## Debiti aperti della linea di partenza

Nessuna violazione `P-<mm>` aperta; nessun controllo a cricchetto.

## Problemi trovati

Nessuno.
