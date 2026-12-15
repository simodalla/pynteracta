# Verifica 22 – Sito della documentazione con Zensical

Data: 2026-12-15
Commit verificato: `6aabe4c` su `m46_sito_zensical`, da `origin/main` `2e8211d`.

**Esito: nessun problema aperto, spec chiusa.**

## Task

T01–T09 spuntati; T08 (`manuale`) con l'esito compilato.

| Task | Commit |
|---|---|
| T01 – Caratterizzazione della build MkDocs e riga 0.22.1 in ROADMAP | `f08b721` |
| T02 – Confronto delle lingue, comando `check` | `562a6f0` |
| T03 – Ancora inglese sul titolo delle pagine italiane | `e4c31b6` |
| T04 – Sito costruito da Zensical in due lingue | `41c7f53` |
| T05 – Selettore di lingua e `hreflang` sulla pagina gemella | `23bbeee` |
| T06 – Anteprima locale delle due lingue, comando `serve` | `6ee1ff2` |
| T07 – CI e hook di pre-commit sul comando unico | `950342c` |
| T08 – Controllo a vista e prova dell'hook (manuale) | `879a742` |
| T09 – Chiusura: documenti e PRD | `9d06acf` |

Prima del piano la spec è stata corretta (`c2a7a90`): i 16 titoli di livello 1 delle pagine
italiane prendono l'ancora inglese.

Una prima passata di questa verifica ha trovato il marker di 22-C05 sopra il test dei titoli
divergenti (22-C08), messo lì per errore in T05, e nessun marker sul test del selettore. Con
l'approvazione del maintainer il marker è stato spostato sul test giusto (`6aabe4c`), senza
altre modifiche.

## Tracciabilità

Ogni criterio ha almeno un test con `# criterio: 22-Cmm`, tutti in
`tests/unit/test_docs_site.py`. Nessun marker cita un criterio inesistente. Tutti i test passano.

| Criterio | Test | Esito |
|---|---|---|
| 22-C01 | `test_site_has_the_same_pages_as_mkdocs` (63 URL fissati in T01 da MkDocs), `test_english_site_has_no_italian_source_pages` | ✅ |
| 22-C02 | `test_italian_pages_are_italian`, `test_italian_menu_matches_mkdocs` (34 titoli fissati in T01), `test_italian_text_and_english_fallback` | ✅ |
| 22-C03 | `test_italian_heading_ids_match_english`, `test_repository_translations_match_english_pages` | ✅ |
| 22-C04 | `test_italian_api_references_stay_italian` | ✅ |
| 22-C05 | `test_language_selector_and_hreflang_point_to_twin_page` (in tutte e due le direzioni, home e pagina API) | ✅ |
| 22-C06 | `test_build_fails_on_broken_english_link` (link e ancora) | ✅ |
| 22-C07 | `test_build_reports_italian_source_path`, `test_rewrite_paths_points_to_source` | ✅ |
| 22-C08 | `test_check_passes_on_matching_pages`, `test_check_fails_on_diverging_headings` (mancante, livello, ancora, ancora del titolo, ordine) | ✅ |
| 22-C09 | `test_check_fails_on_diverging_code_blocks`, `test_check_accepts_translated_code_comments` | ✅ |
| 22-C10 | `test_check_fails_on_diverging_links`, `test_check_accepts_links_in_another_order` | ✅ |
| 22-C11 | `test_check_fails_on_orphan_translation`, `test_check_accepts_untranslated_page`, `test_untranslated_page_is_english_under_it` | ✅ |
| 22-C12 | `test_check_fails_on_missing_italian_nav_title`, `test_check_accepts_italian_nav_title_equal_to_english`, `test_nav_titles_include_sections` | ✅ |
| 22-C13 | `test_pre_commit_runs_the_language_check`; prova manuale di T08: commit vero bloccato da `docs-languages` | ✅ |
| 22-C14 | `test_dependencies_and_site_config` | ✅ |
| 22-C15 | `test_workflows_build_the_site_with_the_single_command` | ✅ |
| 22-C16 | `test_serve_builds_and_serves_both_languages` | ✅ |
| 22-C17 | `test_repository_site_builds`, `test_repository_translations_match_english_pages` | ✅ |

### Verifica manuale

- **Aspetto** (variante `classic`, palette indigo): fatta in T08 con il confronto in Chrome
  tra il sito pubblicato e l'anteprima. Esito ok; le differenze minori vengono dal tema e sono
  elencate in `tasks.md`.
- **Sito pubblicato agli stessi URL e selettore in tutte e due le direzioni:** si può fare
  solo dopo il merge e il deploy di `docs.yml`. Resta aperta e passa ai follow-up di M46.

## Controlli automatici

| Controllo | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (211 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde: 3527 test, 122 snapshot |
| `uv run pytest -m contract` | verde: 238 test |
| `uv run python scripts/docs_site.py build` | verde: 0 problemi di lingua, build inglese e italiana ok |
| `uv run pre-commit run --all-files` | verde, compreso `docs-languages` |

Controlli a cricchetto: nessuno nella configurazione. Snapshot: nessuno nuovo né cambiato.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 97,09 % | 97,09 % (10791/11115) | ≥ 85 %, mai sotto la partenza ✅ |

La spec non tocca `src/`, quindi la copertura del pacchetto non cambia. Il file nuovo,
`scripts/docs_site.py`, è fuori dalla misura del progetto (`[tool.coverage.run] source =
["src/pynteracta"]`). Misurato a parte con i suoi test
(`pytest tests/unit/test_docs_site.py --cov=scripts`):

| File | Copertura | Righe scoperte |
|---|---|---|
| `scripts/docs_site.py` | 97 % (255/263) | 89, 273–275, 283–284, 459, 464 |

Le righe scoperte non hanno casi nel repository di oggi:
- `pymdownx.highlight` assente da `mkdocs.yml`;
- file di `docs/` che non sono pagine, da copiare nel sito italiano;
- voci della navigazione senza titolo;
- `serve` lanciato da `main()` e la chiamata come script.

`serve` è provato direttamente da 22-C16.

## Regole non negoziabili

- **Token e segreti mai nei log; segreti fuori dal repository:** nessun codice di `src/`
  toccato. Lo script legge solo `docs/`, `mkdocs.yml` e `overrides/`, e nel diff non ci sono
  credenziali. ✅
- **Cache del token, portachiavi, segreti e log del server di rete:** non toccati. ✅
- **Soglie che non scendono:** copertura invariata; regole di ruff e ty invariate. La build del
  sito resta `--strict`, e in più blocca le pagine italiane divergenti. ✅
- **Dati personali fuori dai log:** nessun log nuovo; le pagine di prova dei test sono finte. ✅
- **Nessuna operazione ripetuta verso Interacta, canale stdio e scritture via MCP:** non
  toccati. ✅

## Coerenza

- Il codice fa ciò che dicono spec e piano: due build da un solo `mkdocs.yml`, confronto delle
  lingue come comando e come hook, `serve` locale, CI sul comando unico. La variante resta
  `classic`. La variante `modern`, vista in anteprima dal maintainer, è fuori ambito e resta
  per un ADR e una spec successivi.
- PRD: RNF-006 realizzato, con una riga nella storia; nessun requisito nuovo. La decisione
  viene dall'ADR 0009, che la spec rispetta.
- Fuori dal testo di T09: anche `.claude/skills/release/SKILL.md` lancia ora il comando unico,
  altrimenti la skill di release avrebbe chiamato `mkdocs build`, che non funziona più. La
  sezione "Docs site" di `ROADMAP.md` conserva i riferimenti a `mkdocs build` come resoconto
  della valutazione che ha portato all'ADR 0009, con una nota in cima.

## Linea di partenza

Aggiornata: unit test 3485 → 3527, file formattati 209 → 211. Copertura invariata.

Debiti aperti della linea di partenza: nessuno. Nessun controllo a cricchetto; `P-01` è
chiusa.

## Problemi trovati

Nessuno aperto. Il marker di 22-C05, trovato dalla prima passata, è corretto da `6aabe4c`.
