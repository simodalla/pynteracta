# Verifica 16 – ty al posto di mypy come verificatore dei tipi

Data: 2026-12-05
Commit verificato: `80a95c6` sul branch `m40_ty` (gli 11 task fatti, dopo il merge di `main`
`23fee5c`)
Esito: **nessun problema**; la run della CI su `main` dopo il merge è verde (vedi "Verifica
manuale", registrata il 2026-12-07)

## Task

11 su 11 spuntati, nessun task `manuale`.

| Task | Commit |
|---|---|
| T01 – Caratterizzazione di `--token-cache` | `d622a42` |
| T02 – ty nel gruppo dev e configurazione `[tool.ty]` | `a9905cf` |
| T03 – Regola `ANN` di ruff su `src/` | `1f0aeae` |
| T04 – Generici con i parametri | `62c7b79` |
| T05 – Annotazioni `list` ambigue e `@contextmanager` | `37ed019` |
| T06 – Punti zittiti per mypy e override del listener | `0ad048f` |
| T07 – Ritorni `Any` tipati | `d276def` |
| T08 – Sostituzione: ty controllo bloccante, mypy fuori | `8465ea1` |
| T09 – Pre-commit e CI con ty | `456b156` |
| T10 – Documentazione per chi contribuisce | `63fb8e4` |
| T11 – Chiusura: PRD e ROADMAP | `80a95c6` |

Segnalazioni di `uv run ty check` durante le correzioni, come chiede `tasks.md`: 71 (T02) →
71 (T03) → 30 (T04, −41 `missing-type-argument`) → 21 (T05, −6 `invalid-type-form`,
−3 `deprecated`) → 14 (T06, −3 `invalid-argument-type`, −3 `invalid-assignment`,
−1 `incompatible-mutable-override`) → 2 (T07, −12 `unsound-return`) → 0 (T08, −2
`redundant-cast`). Ogni task ha fatto calare solo le sue categorie.

## Tracciabilità

Marker `# criterio: 16-Cmm` sulla riga sopra il test, sopra i decoratori dove ci sono. Nessun
marker cita un criterio inesistente.

| Criterio | Test | Esito |
|---|---|---|
| 16-C01 | `tests/unit/test_type_checking.py::test_repository_is_clean` (senza `--python-version`, poi 3.12, 3.13, 3.14, 3.15) | ✅ |
| 16-C02 | `tests/unit/test_type_checking.py::test_bare_generic_fails_with_missing_type_argument` | ✅ |
| 16-C03 | `tests/unit/test_type_checking.py::test_any_return_from_precise_function_fails_with_unsound_return` | ✅ |
| 16-C04 | `tests/unit/test_type_checking.py::test_decorator_returning_any_fails` | ✅ |
| 16-C05 | `tests/unit/test_type_checking.py::test_single_warning_fails_the_check` | ✅ |
| 16-C06 | `tests/unit/test_type_checking.py::test_unused_suppression_comment_fails` (`ty: ignore` e `type: ignore`) | ✅ |
| 16-C07 | `tests/unit/test_type_checking.py::test_unannotated_function_under_src_fails_with_ann`, `test_explicit_any_under_src_passes`, `test_unannotated_function_under_tests_passes` | ✅ |
| 16-C08 | `tests/unit/test_type_checking.py::test_type_error_in_generated_models_is_ignored`, `test_unresolved_pyarrow_import_is_allowed`, `test_same_type_error_outside_generated_models_fails` | ✅ |
| 16-C09 | `tests/unit/test_tooling_config.py::test_no_type_ignore_comment_in_checked_sources`, `test_every_ty_ignore_names_at_least_one_rule` | ✅ |
| 16-C10 | `tests/unit/test_tooling_config.py::test_mypy_is_not_mentioned_in_tooling_files` (`pyproject.toml`, `.pre-commit-config.yaml`, `.github/workflows/*.yml`), `test_mypy_package_is_not_in_the_lock` | ✅ |
| 16-C11 | `tests/unit/test_tooling_config.py::test_dev_group_pins_ty_minor`, `test_pre_commit_runs_official_ty_hook_on_the_same_minor`, `test_ci_runs_ty_on_every_supported_python` | ✅ |
| 16-C12 | `tests/unit/test_cli_token_cache.py` (caratterizzazione: `test_valid_value_reaches_state_and_resolved_profile`, `test_option_absent_leaves_state_unset`, `test_invalid_value_exits_with_code_2`); suite unit e contract verdi; `git diff --name-status main...m40_ty -- tests/` dà solo `A` (i tre file nuovi della spec); copertura 96,89 % ≥ 96,85 % | ✅ |
| 16-C13 | `tests/unit/test_tooling_config.py::test_contributor_docs_do_not_name_the_mypy_check`; `uv run mkdocs build --strict` verde | ✅ |

Prove di "rosso per il motivo giusto", annotate durante i task:

- T02: prima `ModuleNotFoundError: No module named 'ty'` su tutti e 9 i test. Poi, con ty
  installato ma senza `[tool.ty]`, falliscono 16-C02, C03, C04 e le due prove di C08 che
  devono passare (generati, `pyarrow`). 16-C05 e 16-C06 passano già con le regole predefinite:
  in ty 1.x un avviso fa uscire con codice 1 anche senza `error-on-warning`, e
  `unused-ignore-comment` e `unused-type-ignore-comment` sono avvisi di default. Il criterio
  è rispettato; quei due test non proteggono però da soli le righe `error-on-warning = true` e
  i livelli `error` delle due regole.
- T03: fallisce solo la funzione senza annotazioni sotto `src/` (`ANN` non selezionata).
- T08: falliscono 16-C01 (le 2 `redundant-cast`) e il test sui `type: ignore` (5 righe); il
  test sulla forma dei `ty: ignore` passa già, perché i due commenti di `ServerContext` sono
  scritti bene.
- T09: falliscono il testo di `.pre-commit-config.yaml` e di `ci.yml`, l'hook di ty e il job
  della CI; il lock e `pyproject.toml` sono già puliti da T08.
- T10: falliscono `CONTRIBUTING.md`, `WORKFLOW.md` e `docs/development-workflow.md`.

## Controlli automatici

Sul commit verificato:

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde ("All checks passed!", con `ANN` su `src/`) |
| `uv run ruff format --check .` | verde (198 file) |
| `uv run ty check` | verde ("All checks passed!"), anche con `--python-version` 3.12, 3.13, 3.14 e 3.15 (test di 16-C01) |
| `uv run pytest -m "not integration and not contract"` | verde (2945 test, 115 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde, con l'hook `ty` nuovo (`astral-sh/ty-pre-commit` v1.2.0) |

Controlli a cricchetto: nessuno.

Tempo di `uv run ty check` su questa macchina: 0,3–0,4 s (tre misure), contro i 9,6 s di
`uv run mypy src` misurati all'inizio della sessione e i circa 13 s della spec.

## Copertura

`uv run pytest -m "not integration and not contract" --cov --cov-report=term-missing`.

- Totale: **96,89 %** (10206/10534), contro la linea di partenza 96,85 % e la soglia 85 %. Il
  criterio 16-C12 cita 96,81 %, la linea di partenza all'apertura della spec; nel frattempo la
  spec 17 l'ha portata a 96,85 %, ed è con questa che si confronta.
- Per modulo: `cli` 95,90 % → 96,02 %, `models/facade` 96,44 % → 96,45 %, `google_oauth.py`
  98,64 % → 98,65 %; gli altri invariati.

File di `src/` toccati dalla spec (soglia 85 %):

| File | Copertura |
|---|---|
| `api/catalogs.py`, `api/communities.py`, `api/users.py` | 100 % |
| `auth.py` | 95 % |
| `cli/__init__.py` | 97 % |
| `cli/_common.py` | 95 % |
| `cli/_write.py` | 100 % |
| `cli/auth.py` | 96 % |
| `cli/posts_event.py` | 97 % |
| `cli/posts_write.py` | 96 % |
| `cli/users.py` | 94 % |
| `google_oauth.py` | 99 % |
| `mcp_server/bridge_client.py` | 97 % |
| `mcp_server/fields.py` | 99 % |
| `mcp_server/server.py` | 98 % |
| `mcp_server/sources.py` | 99 % |
| `models/facade/admin_manage.py`, `attachments.py`, `auth.py`, `catalogs.py`, `communities.py`, `groups.py`, `hashtags.py`, `posts.py`, `posts_write.py`, `tasks.py`, `users.py` | dal 92 % (`hashtags.py`) al 100 % (`users.py`) |

Nessuna riga aggiunta o modificata dalla spec è tra quelle scoperte (incrocio di
`git diff -U0 main...m40_ty -- src/` con le righe mancanti del rapporto). Le righe scoperte dei
file toccati sono rami esistenti, non toccati.

## Regole non negoziabili

| Regola | Esito |
|---|---|
| Token e segreti mai nei log | Rispettata: nessun log, audit o messaggio nuovo. `google_oauth.py` cambia solo il modo di leggere il server tipato; `log_message` resta muto. La redazione del transport non è toccata |
| Cache del token con permessi stretti | Non toccata |
| Segreti di lunga durata solo nel portachiavi | Non toccata: in `bridge_client.py` cambiano solo un `cast` e due commenti di soppressione |
| Segreti e log del server MCP di rete | Non toccata |
| Segreti fuori dal repository | Rispettata: i campioni dei test sono codice sintetico, senza credenziali |
| Soglie che non scendono | Rispettata: il verificatore cambia per ADR 0006, con regole in più (`ANN`, generici, ritorni `Any`, decoratori, avvisi e soppressioni inutili come errori), protette dai test di 16-C02…C08; la copertura resta ≥ 85 % e sale |
| Dati personali fuori dai log | Rispettata: nessun log nuovo |
| Nessuna operazione ripetuta in automatico | Non toccata |
| Canale stdio del server MCP riservato al protocollo | Rispettata: `_NoTracebackHandler` cambia solo l'annotazione della classe base (`StreamHandler[TextIO]`) |
| Scritture via MCP a gruppi, difese sul server | Non toccata |

## Coerenza

- Il codice fa ciò che dicono spec e piano: annotazioni, `cast` motivati, restringimenti con
  `bool()`/`str()` e attributi annotati. Nessun ramo nuovo, nessun cambiamento visibile; i test
  esistenti passano senza modifiche, compresi quelli del listener di loopback (RF-026a).
- PRD: RNF-003 e RNF-006 riscritti come in "Requisiti nuovi" della spec, riga nella storia del
  documento (T11). ADR 0006 resta invariato; le sue conseguenze sono coperte: `pyproject.toml`,
  `.pre-commit-config.yaml`, `ci.yml`, `CLAUDE.md`, `CONTRIBUTING.md`, `WORKFLOW.md`,
  `docs/development-workflow.md`, la linea di partenza. `README.md` e `docs/index.md` non citano
  mypy e non cambiano.
- Scostamenti dai documenti approvati, tutti decisi con il maintainer e registrati nelle
  Decisioni della spec o in `tasks.md`:
  - **ty 1.2 al posto di 1.1.** `ty~=1.1` per PEP 440 vuol dire `>=1.1,<2` e non blocca la
    minore: `uv add` ha preso la 1.2.0, uscita il 2026-12-04, con le stesse 71 segnalazioni
    della 1.1.0 su tutte le versioni di Python. Vincolo `ty~=1.2.0` e hook a `v1.2.0`; ADR 0006
    resta invariato, perché la decisione 5 prevede il passaggio deliberato a una minore nuova.
  - **16-C10 sul lock.** `mypy-extensions` resta in `uv.lock` come dipendenza di black (da
    `datamodel-code-generator`): il criterio vieta il pacchetto `mypy`, non la parola.
  - **T07, `posts_write.py`.** La segnalazione era su `parent_comment_id` (`_parent_id` letto
    da un dict non tipizzato), non su `creationTimestamp`, già `int | None` nel DTO: si annota
    `_parent_id`.
  - **T07, `fields._flag`.** L'espressione resta una sola, dentro `bool()`, invece di separare
    il ramo `value is True`: stesso comportamento, nessuna riga scoperta nuova.

## Verifica manuale

- **Job ty della CI su GitHub Actions** (16-C01, 16-C11): verde. Run
  [47570358581](https://github.com/simodalla/pynteracta/actions/runs/47570358581) sul merge
  `abb5c15` in `main`, dopo il push del 2026-12-05: `Type check` su 3.12, 3.13, 3.14 e 3.15
  con esito positivo, come gli altri job (lint, unit test sulle quattro versioni, contract test,
  sito, distribuzione). Registrata il 2026-12-07.
- **Velocità:** 0,3–0,4 s (vedi "Controlli automatici").

## Debiti aperti della linea di partenza

Nessun errore di cricchetto, nessuna violazione `P-<mm>` aperta.

## Osservazioni

- In questo repository gli hook pre-commit non sono installati (`.git/hooks` senza
  `pre-commit`): i commit della spec non li hanno eseguiti. `uv run pre-commit run --all-files`
  è verde sul commit verificato.
- Per proteggere esplicitamente `error-on-warning` e i livelli `error` delle regole sulle
  soppressioni (vedi la nota su T02), una spec futura potrebbe controllare anche il livello
  della segnalazione nei test di 16-C05 e 16-C06.

## Problemi

Nessuno.
