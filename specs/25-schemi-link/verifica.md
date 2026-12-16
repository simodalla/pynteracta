# Verifica 25 – Schemi ammessi nei link Markdown

Data: 2026-12-16
Commit verificato: `01d5054` su `m49_schemi_link`, da `origin/main` `acb64bd` (0.22.4).

**Esito: nessun problema, spec chiusa. La verifica manuale è riuscita in parte.**

## Task

T01–T06 spuntati; T05 (`manuale`) con l'esito compilato.

| Task | Commit |
|---|---|
| T01 – Schemi ammessi in scrittura | `fd5f469` |
| T02 – Lettura dei link non ammessi | `13fb79d` |
| T03 – Strumenti e descrizioni | `c5a8fe2` |
| T04 – Guide del server MCP | `3cddd26` |
| T05 – Prova sul tenant (manuale) | `54c0373` |
| T06 – Chiusura | `01d5054` |

## Tracciabilità

Ogni criterio ha almeno un test con `# criterio: 25-Cmm`, e nessun marker cita un criterio
inesistente. I test stanno in `tests/unit/` e passano.

| Criterio | Test | Esito |
|---|---|---|
| 25-C01 | `test_mcp_delta.py`: `test_allowed_scheme_becomes_a_link` | ✅ |
| 25-C02 | `test_mcp_delta.py`: `test_other_schemes_stay_literal_text` | ✅ |
| 25-C03 | `test_mcp_delta.py`: `test_disguised_scheme_is_not_a_link` | ✅ |
| 25-C04 | `test_mcp_delta.py`: `test_literal_link_keeps_its_formatting_and_links_nothing` | ✅ |
| 25-C05 | `test_mcp_delta.py`: `test_address_without_a_scheme_stays_a_link`, `test_port_without_a_scheme_is_not_a_link`, `test_empty_address_is_plain_text` | ✅ |
| 25-C06 | `test_mcp_delta.py`: `test_saved_link_with_another_scheme_is_read_as_lost`, `test_saved_link_whose_text_is_the_address_is_read_as_lost`, `test_emphasis_next_to_a_forbidden_link_leaves_no_asterisks` | ✅ |
| 25-C07 | `test_mcp_delta.py`: `test_saved_link_to_www_is_read_without_loss_and_rewritten_with_https` | ✅ |
| 25-C08 | `test_mcp_server_posts.py`: `test_link_with_a_forbidden_scheme_is_sent_as_text` (`add_comment`, `create_post`, `edit_post`), `test_saved_forbidden_link_is_sent_back_untouched` | ✅ |
| 25-C09 | `test_mcp_server_posts.py`: `test_descriptions_name_the_schemes_that_become_links` | ✅ |

I test sono stati eseguiti sul codice precedente a T01. Falliscono quelli di 25-C02, C03, C04, C06,
C07 e C09, i tre invii di C08 e, per C05, `www.` e la porta senza schema. Passano già quelli che
fissano un comportamento invariato: C01, gli altri casi di C05 e la descrizione non toccata di C08.

Un confronto con il convertitore precedente su 60.000 testi e delta casuali non ha trovato link
vietati né perdite non segnalate. Le cinque differenze non previste sono link non ammessi con il
testo vuoto, che prima sparivano e ora restano testo letterale.

### Verifica manuale

- **Link nel web:** riuscita per `https`, `mailto` e `www.`, sul post 24546.
- **Link `javascript:` come testo:** non osservata. Interacta rifiuta con `403` le scritture che
  contengono `javascript:alert('prova')`, probabilmente per un filtro davanti all'applicazione.
- **Link `javascript:` già salvato:** non eseguita, per lo stesso motivo.

Nessun criterio dipende dai due punti non osservati. Il post 24546 è eliminato.

## Controlli automatici

| Controllo | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (211 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde: 3855 test, 122 snapshot |
| `uv run pytest -m contract` | verde: 238 test |
| `uv run python scripts/docs_site.py build` | verde: 0 problemi di lingua, build inglese e italiana ok |
| `uv run pre-commit run --all-files` | verde |

Snapshot: cambiano solo le descrizioni di `add_comment`, `create_post` ed `edit_post`.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 97,12 % | 97,18 % (10941/11259) | ≥ 85 %, mai sotto la partenza ✅ |
| `mcp_server/delta.py` | – | 95 % | ≥ 85 % ✅ |
| `mcp_server/tools_posts.py` | – | 100 % | ≥ 85 % ✅ |

Delle righe toccate è scoperta solo la 247 di `delta.py`, il ramo generico di `_inline`, già scoperto
prima: la spec vi aggiunge un parametro.

## Regole non negoziabili

- **Segreti e dati personali fuori dai log:** nessun log nuovo; la destinazione di un link non esce
  dal convertitore. ✅
- **Nessuna operazione ripetuta:** invio e gestione degli errori non toccati. ✅
- **Scritture via MCP a gruppi, difese sul server:** allowlist, tetto e prova non toccati; il
  controllo dello schema sta sul server. ✅
- **Canale stdio, cache del token, portachiavi, server di rete:** non toccati. ✅
- **Segreti fuori dal repository:** nei test solo indirizzi finti. ✅
- **Soglie che non scendono:** copertura in aumento; regole di ruff e ty invariate. ✅

## Coerenza

Il codice segue spec e piano. RF-031d è precisato nel PRD; nessun requisito nuovo e nessun ADR
necessario. `CLAUDE.md`, README e home del sito non richiedono modifiche.

## Linea di partenza

Aggiornata: copertura totale 97,12 % → 97,18 %, `cli` 96,06 % → 96,08 %, `mcp_server`
97,43 % → 97,64 %; unit test 3710 → 3855. Una parte viene dalle correzioni della 0.22.4, uscite
senza aggiornare la partenza (3768 test misurati prima di questa spec).

Debiti aperti della linea di partenza: nessuno.

## Problemi trovati

Nessuno.
