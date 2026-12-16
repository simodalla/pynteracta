# Verifica 23 – Indirizzi nudi come link e campi di sola lettura

Data: 2026-12-16
Commit verificato: `7160814` su `m47_link_campi_sola_lettura`, da `main` `9959736`.

**Esito: nessun problema, spec chiusa. Un punto della verifica manuale resta non verificato.**

## Task

T01–T11 spuntati; T10 (`manuale`) con l'esito compilato.

| Task | Commit |
|---|---|
| T01 – Caratterizzazione di conversione e screen | `43fbd33` |
| T02 – Indirizzi nudi come link | `17f5b63` |
| T03 – Rilettura degli indirizzi rimasti testo | `fded6b2` |
| T04 – Link negli strumenti di scrittura MCP | `460e38b` |
| T05 – `edit_post` senza i campi di sola lettura | `ab4d978` |
| T06 – Valori rifiutati, obbligatori e letture MCP | `7582f3c` |
| T07 – `posts edit` e `posts edit-custom-data` | `970b64b` |
| T08 – `posts copy` e avviso | `d297d0d` |
| T09 – Documentazione del sito | `6c3bdb2` |
| T10 – Prove sul tenant (manuale) | `b7eca56` |
| T11 – Chiusura: PRD | `7160814` |

## Tracciabilità

Ogni criterio ha almeno un test con `# criterio: 23-Cmm`. Nessun marker cita un criterio
inesistente. Tutti i test passano. I file stanno in `tests/unit/`.

| Criterio | Test | Esito |
|---|---|---|
| 23-C01 | `test_mcp_delta.py`: `test_bare_address_becomes_a_link` (18 casi) | ✅ |
| 23-C02 | `test_mcp_delta.py`: `test_www_address_links_to_https`, `test_incomplete_address_stays_text` | ✅ |
| 23-C03 | `test_mcp_delta.py`: `test_trailing_punctuation_stays_out_of_the_link`, `test_address_in_parentheses_leaves_them_out` | ✅ |
| 23-C04 | `test_mcp_delta.py`: `test_address_that_is_not_bare_keeps_its_delta` (14 casi, verdi prima della modifica), `test_incomplete_address_stays_text`, `test_address_glued_to_a_word_stays_text_across_formatting` | ✅ |
| 23-C05 | `test_mcp_delta.py`: `test_plain_address_reads_without_loss_and_rewrites_as_a_link`, `test_plain_address_next_to_bold_text_reads_without_loss`, `test_link_with_its_address_as_text_survives_the_round_trip` | ✅ |
| 23-C06 | `test_mcp_server_posts.py`: `test_bare_address_is_sent_as_a_link` (`add_comment`, `create_post`, `edit_post`), `test_read_description_is_sent_back_untouched` | ✅ |
| 23-C07 | `test_mcp_server_posts.py`: `test_read_back_readonly_field_is_not_sent`, `test_only_readonly_fields_leave_no_custom_data`; `test_post_patch.py`: tre test di `readonly_fields()` e `drop_readonly()` | ✅ |
| 23-C08 | `test_mcp_server_posts.py`: `test_given_readonly_value_is_refused`; `test_mcp_fields.py`: `test_any_value_is_refused_without_repeating_it` | ✅ |
| 23-C09 | `test_mcp_server_posts.py`: `test_readonly_is_shown_by_the_two_reads`; `test_mcp_server_read.py`: `test_get_post_definition`; `test_mcp_fields.py`: `test_flag_comes_from_the_definition` | ✅ |
| 23-C10 | `test_mcp_server_posts.py`: `test_empty_required_readonly_field_does_not_block`; `test_mcp_fields.py`: `test_empty_required_field_is_accepted_only_if_readonly` | ✅ |
| 23-C11 | `test_cli_posts_write.py`: `TestEditReadonlyFields` e `TestCopyReadonlyFields`; `test_post_patch.py` | ✅ |
| 23-C12 | `test_cli_posts_write.py`: `test_unreadable_definition_writes_nothing`, `test_failed_read_copies_nothing` | ✅ |
| 23-C13 | `test_cli_posts_write.py`: `test_filled_readonly_field_is_left_out_with_a_warning`, `test_given_readonly_field_is_sent_without_a_warning`, `test_quiet_hides_the_warning`, `test_failed_copy_gives_no_warning` | ✅ |

I test nuovi sono stati visti fallire prima del codice. Quelli di 23-C06 sono stati eseguiti anche
sul convertitore di T01, dove falliscono i tre sui link.

### Verifica manuale

1. **Link cliccabili nel web:** fatta sul post di prova 24531, con `edit_post` invece che con un
   post creato da zero: la conversione è la stessa. I due indirizzi sono link esatti. ✅
2. **`edit_post` con un campo `readonly`:** riuscita sul 24531, con "Ticket" (`1412`) vuoto. Riusciti
   anche `posts edit` e `posts edit-custom-data`, che prima uscivano con codice 6. ✅
3. **Un campo `readonly` con un valore lo conserva se omesso: non verificato.** Il maintainer ha
   disattivato "Ticket", rimasto attivo per errore, e nessuna delle 49 community visibili ha altri
   campi `readonly`. Oggi nessun valore è a rischio; la prova resta nei follow-up di M47.

Il post 24531 è stato eliminato.

Dopo la verifica, su richiesta del maintainer, `posts copy` è stato provato sul tenant con il codice
nuovo: la copia del 10501 (post 24543) riesce con codice 0, senza avvisi; il post è poi stato
eliminato. La community non ha più campi `readonly`, quindi la prova copre la lettura in più della
definizione e la copia normale; l'esclusione di un campo `readonly` e l'avviso restano coperti dai
soli test automatici.

## Controlli automatici

| Controllo | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (211 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde: 3677 test, 122 snapshot |
| `uv run pytest -m contract` | verde: 238 test |
| `uv run python scripts/docs_site.py build` | verde: 0 problemi di lingua, build inglese e italiana ok |
| `uv run pre-commit run --all-files` | verde |

Controlli a cricchetto: nessuno nella configurazione. Snapshot: nessuno nuovo; cambiano solo le
descrizioni di `add_comment`, `create_post`, `edit_post`, `get_post_for_edit` e
`get_post_definition`.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 97,09 % | 97,12 % (10875/11198) | ≥ 85 %, mai sotto la partenza ✅ |

| File toccato | Copertura | Righe scoperte |
|---|---|---|
| `_post_patch.py` | 100 % | – |
| `cli/posts_write.py` | 96 % | 317, 336, 352, 367, 381, 394, 408, 586, 621, 659, 697, 953, 965, 1080, 1200 |
| `mcp_server/delta.py` | 94 % | 151–154, 187, 220–221, 251, 260, 268–270, 278, 369–370, 383–384, 415–416, 430–431, 448, 456, 505, 529, 564, 574, 589 |
| `mcp_server/fields.py` | 99 % | 78, 200, 365 |
| `mcp_server/results.py` | 96 % | 53–54, 68, 74–75, 141–142 |
| `mcp_server/tools_posts.py` | 100 % | – |
| `mcp_server/tools_read.py` | 98 % | 159–160 |

Nessuna riga aggiunta dalla spec è scoperta.

## Regole non negoziabili

- **Token e segreti mai nei log; dati personali fuori dai log:** nessun log nuovo. Il solo
  messaggio nuovo è l'avviso di `posts copy`, con id ed etichetta; un test controlla che il valore
  non compaia. L'errore MCP nomina il campo, mai il valore. ✅
- **Nessuna operazione ripetuta:** le letture in più precedono la scrittura, che resta una sola; un
  `409` o un esito incerto risale come prima. ✅
- **Scritture via MCP a gruppi, difese sul server:** allowlist, tetto e prova non toccati; il
  rifiuto di un campo `readonly` sta sul server e non consuma il tetto. ✅
- **Canale stdio, cache del token, portachiavi, server di rete:** non toccati. ✅
- **Segreti fuori dal repository:** nei test solo indirizzi e valori finti. ✅
- **Soglie che non scendono:** copertura in aumento; regole di ruff e ty invariate. ✅

## Coerenza

- Il codice segue spec e piano. Gli screen del workflow non cambiano, come fissato in T01.
- PRD: RF-021b, RF-027b, RF-031b, RF-031c e RF-031d precisati; nessun requisito nuovo e nessun
  ADR necessario. `CLAUDE.md`, README e home del sito non richiedono modifiche.
- Osservazione, non bloccante: `posts edit-custom-data` invia sempre la chiave `customData`. Se i
  campi riletti sono tutti `readonly` e la persona passa un `--json` senza `customData`, il corpo
  ha `customData: {}`, come già oggi per un post senza campi custom. Nessun campo `readonly` parte.

## Linea di partenza

Aggiornata: copertura totale 97,09 % → 97,12 %, `cli` 96,04 % → 96,06 %, `models/facade`
96,70 % → 96,74 %, `mcp_server` 97,39 % → 97,43 %; unit test 3527 → 3677.

Debiti aperti della linea di partenza: nessuno. Nessun controllo a cricchetto; `P-01` è chiusa.

## Problemi trovati

Nessuno.

## Dopo la verifica

Il minimo di `mistune` passa da `3.1` a `3.3` in `pyproject.toml`: dalla 3.1.4 alla 3.2.1 falliscono
quattro test del convertitore, dalla 3.3.0 passano tutti. La versione bloccata resta la 3.4.0. Lint,
formato, tipi, 3677 unit test e 238 contract test sono di nuovo verdi.
