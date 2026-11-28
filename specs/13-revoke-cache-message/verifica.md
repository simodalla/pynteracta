# Verifica 13 – Messaggio sulla cache con revoca fallita

Data: 2026-11-28
Commit verificato: `bdf0593` su `bugfix_revoke_cache_message` (da `main` `ac3a7d6`, v0.17.0).

## Task

T01 spuntato; T02 è questa chiusura. Nessun task manuale.

## Criteri → test

| Criterio | Test | Esito |
|---|---|---|
| 13-C01 | `tests/unit/test_cli_auth.py::TestAuthLogoutGoogle::test_revoke_failure_without_cached_token` | verde (rosso prima di T01: "Token cache cleared" stampato senza token) |
| 13-C02 | `tests/unit/test_cli_auth.py::TestAuthLogoutGoogle::test_revoke_failure_with_cached_token` | verde (caratterizzazione) |

Nessun riferimento a criteri inesistenti.

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (161 file) |
| `uv run mypy src` | verde (77 file) |
| `uv run pytest -m "not integration and not contract"` | verde (2090 test, 108 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Nessun controllo a cricchetto.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 96,66 % (7995/8271) | 96,66 % (7996/8272) | ≥ 85 % e non sotto la partenza: rispettata |
| `cli` | 95,88 % | 95,88 % (3000/3129) | – |
| `cli/auth.py` (unico file di codice toccato) | 95,89 % | 95,91 % (211/220) | ≥ 85 %: rispettata |

Righe scoperte di `cli/auth.py`, tutte fuori dal codice della spec: 152-153, 179-181, 365,
377-381, 437.

## Regole non negoziabili

- Token e segreti mai nei log: nessun log nuovo; i messaggi citano solo il nome del profilo.
- Cache del token con permessi stretti: invariata; la pulizia avviene prima della revoca, come
  prima.
- Portachiavi, segreti fuori dal repository, dati personali fuori dai log: non toccati.
- Soglie che non scendono: copertura invariata, nessuna regola allentata.
- Nessuna operazione ripetuta verso Interacta: nessuna chiamata nuova; la seconda pulizia è
  locale e non trova nulla.
- Canale stdio del server MCP: non toccato.

## Coerenza

Il codice fa ciò che dicono spec e piano: la CLI elimina la cache prima del logout di libreria e
usa il proprio esito in ogni ramo; `google_login.logout()` è invariata. RF-026e (precisato dalla
spec 12) dice già che "Token cache cleared" compare solo se un token è stato eliminato, e
`docs/cli.md` lo dice senza eccezioni: ora vale anche con la revoca fallita, senza modifiche a
PRD o docs. Nessun requisito nuovo.

## Debiti aperti della linea di partenza

Nessuna violazione `P-<mm>` aperta; nessun controllo a cricchetto.

## Problemi trovati

Nessuno.
