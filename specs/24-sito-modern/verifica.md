# Verifica 24 – Sito con la variante `modern` e pagine in sezioni

Data: 2026-12-16
Commit verificato: `f11b534` su `m48_sito_modern`, da `origin/main` `9959736`.

**Esito: nessun problema aperto, spec chiusa.**

## Task

T01–T06 spuntati; T05 (`manuale`) con l'esito compilato.

| Task | Commit |
|---|---|
| T01 – Elenco degli indirizzi pubblicati e riga 0.22.3 in ROADMAP | `6bc6b70` |
| T02 – Pagine in sezioni e redirect | `9aff343` |
| T03 – Variante `modern` e menu richiudibile | `f31dd94` |
| T04 – Link del README e percorsi negli altri documenti | `2592e49` |
| T05 – Controllo nel browser (manuale) | `c12d136` |
| T06 – Chiusura: documenti e PRD | `f11b534` |

Prima di T01 la spec è stata rinumerata da 23 a 24, con M48 e 0.22.3 (`7df35f2`), su decisione
del maintainer: `m47_link_campi_sola_lettura` usava già gli stessi numeri.

## Tracciabilità

I test sono tutti in `tests/unit/test_docs_site.py` e passano. Nessun marker cita un criterio
inesistente.

| Criterio | Test | Esito |
|---|---|---|
| 24-C01 | `test_dependencies_and_site_config` | ✅ |
| 24-C02 | `test_site_has_exactly_the_published_pages` (80 HTML: 62 pagine, 2 `404.html`, 16 redirect) | ✅ |
| 24-C03 | `test_published_urls_still_exist`, `test_missing_published_url_is_named` | ✅ |
| 24-C04 | `test_redirect_reaches_the_moved_page` (i 16 redirect) | ✅ |
| 24-C05 | `test_build_fails_on_redirect_to_missing_page` | ✅ |
| 24-C06 | `test_sitemap_and_search_have_only_the_new_addresses` (due lingue) | ✅ |
| 24-C07 | `test_menu_has_the_sections_in_order` (37 titoli per lingua) | ✅ |
| 24-C08 | `test_only_the_current_section_is_open` (le 6 sezioni e la home, due lingue) | ✅ |
| 24-C09 | `test_language_selector_and_hreflang_point_to_twin_page` | ✅ |
| 24-C10 | `test_readme_links_reach_the_published_site` | ✅ |
| 24-C11 | `test_repository_site_builds` | ✅ |

I test nuovi o aggiornati sono stati visti fallire prima della modifica, tranne tre che passano
già sul sito di prima: 24-C05, che fissa un comportamento di Zensical, 24-C11 e 24-C03. Per
24-C03 e 24-C10 la prova è fatta a mano: un redirect tolto, un link del README a un redirect e
un'ancora sbagliata fanno fallire il test, che nomina l'indirizzo.

### Verifica manuale

- **Aspetto:** fatta in T05, ok a 1440×900 e 375×812.
- **Menu da tastiera:** fatta in T05. Le sezioni si raggiungono, si aprono e si chiudono con Tab
  e Invio. Su schermo stretto il pulsante ☰ non si raggiunge da tastiera: limite del tema,
  presente anche con `classic`, accettato dal maintainer.
- **Redirect in un browser:** fatta in T05, ok nelle due lingue con l'ancora.
- **Sito pubblicato:** si può fare solo dopo il merge e il deploy di `docs.yml`. Resta aperta e
  passa ai follow-up di M48.

## Controlli automatici

| Controllo | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (211 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde: 3561 test, 122 snapshot |
| `uv run pytest -m contract` | verde: 238 test |
| `uv run python scripts/docs_site.py build` | verde: 0 problemi di lingua, build inglese e italiana ok |
| `uv run pre-commit run --all-files` | verde |

Controlli a cricchetto: nessuno nella configurazione. Snapshot: nessuno nuovo né cambiato.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 97,09 % | 97,09 % (10791/11115) | ≥ 85 %, mai sotto la partenza ✅ |

La spec non tocca `src/` né `scripts/`.

## Regole non negoziabili

- **Token e segreti mai nei log; segreti fuori dal repository:** nessun codice di `src/`
  toccato e nessuna credenziale nel diff. ✅
- **Cache del token, portachiavi, segreti e log del server di rete:** non toccati. ✅
- **Soglie che non scendono:** copertura, regole di ruff e di ty invariate. La build resta
  `--strict`, e in più blocca i redirect verso pagine inesistenti. ✅
- **Dati personali fuori dai log:** nessun log nuovo. ✅
- **Nessuna operazione ripetuta verso Interacta, canale stdio e scritture via MCP:** non
  toccati. ✅

## Coerenza

- Configurazione, pagine e test fanno ciò che dicono spec e piano. `scripts/docs_site.py`,
  `overrides/`, i workflow, `pyproject.toml` e `src/` non cambiano.
- Nel diff di `docs/` cambiano solo i link e il percorso `docs/usage/cli.md` citato in
  `development-workflow`: testi, titoli e blocchi di codice sono quelli di prima.
- PRD: RNF-006 realizzato nella parte dell'ADR 0010, con una riga nella storia; nessun requisito
  nuovo.

## Linea di partenza

Aggiornata: 33 unit test nuovi. Copertura invariata.

**Dopo l'unione con `main` (`35b17ab`, spec 23).** Tutti i controlli rilanciati e verdi sul
risultato: 3710 unit test, 238 contract, copertura 97,12 % (10875/11198), build del sito ok. I
conflitti erano solo in `PROGRESS.md`, `ROADMAP.md`, `specs/prd.md` e `partenza.md`, e sono
rimaste le voci delle due spec.

Debiti aperti della linea di partenza: nessuno.

## Problemi trovati

Nessuno aperto.
