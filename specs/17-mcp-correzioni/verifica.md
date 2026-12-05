# Verifica 17 – Correzioni del server MCP del 2026-12-05

Data: 2026-12-05
Commit verificato: `f15ccb7` su `m41_mcp_correzioni`, da `main` `9aaed7f`, con il merge di
`bugfix_errori_validazione_campi` (`cf30df0`).

## Rinumerazione

La spec è nata come spec 16, milestone M40, branch `m40_mcp_correzioni`. Prima del merge è
emerso che il branch `m40_ty` (spec 16 "ty al posto di mypy", aperta il 2026-12-03 in un'altra
sessione e non ancora unita) usava già quei numeri. Su decisione del maintainer questa spec è
diventata la 17, milestone M41, branch `m41_mcp_correzioni`, con criteri `17-C01…17-C13` nei
documenti e nei marker dei test. I messaggi dei commit da `a0aa03a` a `0416895` portano ancora
"spec 16" e gli id `16-T01…16-T05`: si trovano con `git log --grep "16-T0" main` e restano solo
nella storia di git.

## Task

T01–T05 spuntati, nessun task manuale.

| Task | Commit |
|---|---|
| T01 – Correzioni della revisione del delta e dei post collegati | `70c7136` |
| T02 – Merge degli errori di validazione | `4f73418` |
| T03 – `header` valido in lettura solo da 1 a 6 | `716a22e` |
| T04 – Test mancanti e marker della spec 17 | `db51693` |
| T05 – Chiusura | `f15ccb7` |

## Criteri → test

L'ultima colonna dà i test rossi sul `src/` di prima della correzione, eseguiti con i test di
oggi (vedi "Prova del test prima del codice").

| Criterio | Test | Esito | Rossi sul codice di prima |
|---|---|---|---|
| 17-C01 | `test_mcp_server_read.py::TestPersonName::test_first_and_last_name_win_over_caption`, `::TestIdentity::test_personal_identity` | verde | 2/2 su `54d0faa` |
| 17-C02 | `test_mcp_server_read.py::TestPersonName::test_caption_only_when_name_is_missing`, `::test_no_name_at_all` | verde | 0/2: la caption era già il ripiego, comportamento non cambiato |
| 17-C03 | `test_cli_posts_write.py::TestPostsComment::test_table_output` (snapshot) | verde | 1/1 su `54d0faa`: `creator` era "Ufficio Protocollo" |
| 17-C04 | `test_facade_posts_event.py::TestEventData::test_user_name_is_first_and_last_name_not_the_caption`, `::test_user_name_is_the_caption_only_without_names` | verde | 0/2, atteso: caratterizzazione, la correzione ha solo spostato la regola |
| 17-C05 | `test_mcp_delta.py::test_headings_become_bold_lines` (6 casi) | verde | 6/6 su `0f6a2bc` |
| 17-C06 | `test_mcp_delta.py::test_headings_come_back_as_bold_lines_and_stay_stable` (6 casi) | verde | 6/6 su `0f6a2bc` |
| 17-C07 | `test_mcp_delta.py::test_header_read_from_interacta_is_still_a_heading` (1, 2), `::test_header_of_any_level_reads_as_a_heading` (3, 4, 6), `::test_formatting_outside_the_subset_is_lost` (`titolo-oltre-il-sesto`, `-stringa`, `-negativo`, `-booleano`), `::test_header_zero_is_an_absent_attribute` | verde | 5/16 su `9aaed7f`: livelli 3, 4, 6, `-1` e `true`; i livelli 1–2, il settimo, la stringa e `0` erano già corretti |
| 17-C08 | `test_mcp_delta.py::test_blank_line_after_a_heading_adds_no_empty_line`, `::test_blank_line_between_two_headings_adds_no_empty_line`, `::test_blank_line_after_a_heading_stays_before_indented_code`, `::test_blank_lines_between_paragraphs_stay` | verde | 3/4 su `0f6a2bc` (riga vuota dopo un titolo, due titoli, codice indentato), 1/4 su `9aaed7f` (codice indentato); tra paragrafi già corretto |
| 17-C09 | `test_mcp_delta.py::test_heading_inside_a_list_or_quote_keeps_its_line` (3 casi) | verde | 3/3 su `9aaed7f` |
| 17-C10 | `test_mcp_delta.py::test_stripped_indentation_is_lost_formatting` | verde | 1/1 su `9aaed7f` |
| 17-C11 | `test_mcp_server_read.py::TestStreamAndDetail::test_get_post`, `::TestCustomValue::test_object_with_title_but_no_post_fields_is_reduced_as_before` | verde | `test_get_post` rosso su `0f6a2bc` e su `9aaed7f`; il secondo è caratterizzazione, verde ovunque |
| 17-C12 | `test_mcp_server_errors.py::TestValidationDetails::test_custom_field_is_named_by_id`, `::test_field_without_custom_field_id`, `::test_list_shape_without_wrapper`, `::test_many_entries_are_capped`; `test_mcp_server_posts.py::TestCreatePost::test_interacta_rejection_names_the_field` | verde | 5/5 su `9aaed7f` |
| 17-C13 | `test_mcp_server_errors.py::TestValidationDetails::test_values_messages_and_args_are_never_repeated`, `::test_body_without_usable_entries_keeps_todays_message` (8 casi), `::test_parts_that_are_not_identifiers_are_dropped` (5 casi), `::test_only_validation_errors_get_details`, `::test_library_validation_error_without_body_is_unchanged` | verde | 1/17 su `9aaed7f`, atteso: gli altri vietano che la correzione faccia entrare valori o messaggi, e il codice di prima non ne faceva entrare nessuno |

Tutti i criteri hanno almeno un test con il marker `# criterio: 17-Cmm`: 31 test marcati, 67
casi con i parametri. Nessun riferimento a criteri inesistenti.

## Prova del test prima del codice

Come deciso nella spec, `git archive <commit> src` di ogni commit di prima è stato estratto in una
cartella temporanea. I 31 test marcati sono girati con `PYTHONPATH` sul `src/` estratto: in
quel caso `pynteracta.__file__` punta alla copia estratta.

| `src/` di | Prima di | Esito |
|---|---|---|
| `54d0faa` | correzione dei nomi (`c50da1f`) | 34 rossi, 33 verdi |
| `0f6a2bc` | titoli e post collegati (`7f251d3`) | 31 rossi, 36 verdi |
| `9aaed7f` | errori di validazione, revisione e T03 | 17 rossi, 50 verdi |

Tutti i rossi sono `AssertionError` sul comportamento: nessun errore di import o di raccolta.
Sul codice attuale i 67 casi sono verdi. I verdi sul codice di prima sono quelli indicati nella
tabella dei criteri: caratterizzazioni (17-C02, 17-C04, il secondo test di 17-C11), casi già
corretti prima (17-C07 livelli 1–2, settimo, stringa e `0`; 17-C08 tra paragrafi) e test di
protezione (17-C13).

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (195 file) |
| `uv run mypy src` | verde (90 file) |
| `uv run pytest -m "not integration and not contract"` | verde (2879 test, 115 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Nessun controllo a cricchetto.

## Copertura

| Ambito | Partenza | Prima della spec (`54d0faa`) | Ora | Soglia |
|---|---|---|---|---|
| Totale | 96,81 % (10122/10455) | 96,81 % (10122/10455) | 96,85 % (10192/10524) | ≥ 85 % e non sotto la partenza: rispettata |
| `mcp_server` | 97,15 % | 97,17 % (2647/2724) | 97,28 % (2713/2789) | – |
| `cli` | 95,92 % | 95,90 % (3014/3143) | 95,90 % (3015/3144) | – |
| `models/facade` | 96,44 % | 96,43 % (2055/2131) | 96,44 % (2058/2134) | – |

Il valore di `cli` nella partenza (95,92 %) è della spec 14: la spec 15 ha portato `cli` a
95,90 % senza aggiornarlo. Misurato sullo stesso albero prima della spec 17 è 95,90 %, e la spec
16 non lo cambia (una riga coperta in più). La partenza viene corretta con questo valore (vedi
sotto).

File di codice toccati dalla spec, tutti ≥ 85 %:

| File | Copertura | Righe scoperte |
|---|---|---|
| `mcp_server/delta.py` | 93 % (364/391) | 75-78, 111, 144-145, 175, 184, 192-194, 202, 280-281, 294-295, 326-327, 341-342, 359, 367, 416, 437, 472, 482, 497 |
| `mcp_server/results.py` | 95 % (148/156) | 50-51, 65, 71-72, 138-139, 146 |
| `mcp_server/errors.py` | 99 % (180/181) | 358 |
| `models/facade/users.py` | 100 % | – |
| `models/facade/posts_event.py` | 97 % (144/149) | 66-67, 76-77, 160 |
| `cli/posts_write.py` | 96 % (368/383) | 264, 283, 299, 314, 328, 341, 357, 535, 570, 608, 646, 893, 905, 1020, 1140 |

Nessuna riga scoperta cade nelle righe cambiate dalla spec: confronto con
`git diff -U0 54d0faa HEAD` dei tre file di `mcp_server`, mentre in `cli/posts_write.py` sono i
`return {}` delle funzioni di riga, già scoperti.

## Regole non negoziabili

- **Token e segreti mai nei log**: nessun log nuovo. Gli errori di validazione portano solo codici
  e campi che hanno la forma di un identificatore (`_CODE_RE`, `_FIELD_RE`), mai il body
  (17-C13).
- **Dati personali fuori dai log**: nessun log nuovo. Il nome delle persone era già nei risultati
  (RF-027b) e cambia solo quale dato è. I post collegati restituiscono meno campi di prima.
- **Nessuna operazione ripetuta verso Interacta**: nessuna chiamata nuova; gli errori di
  validazione cambiano solo il testo, non la categoria né l'esito.
- **Canale stdio del server MCP**: non toccato.
- **Scritture via MCP a gruppi**: nessuno strumento o gruppo nuovo.
- **Cache del token, portachiavi, segreti del server di rete, segreti fuori dal repository**: non
  toccati. La prova sul codice di prima ha usato solo test unitari con `respx`, senza nessuna
  chiamata al tenant.
- **Soglie che non scendono**: copertura totale in aumento, nessuna regola allentata.

## Coerenza

Il codice fa ciò che dicono spec e piano, con una precisazione decisa con il maintainer durante
T03: `header: 0` è un attributo assente, come ogni attributo falsy (convenzione di Quill), e non
formattazione persa. Piano e task sono stati aggiornati nel commit di T03. La spec, che parla di
`header` "non intero, o oltre il sesto", non lo contraddice.

PRD aggiornato in T05:

- RF-027b, RF-021 e RF-021e precisati;
- RF-027d e RF-031d attribuiti alla spec 17;
- una riga di storia al posto delle due righe dei branch.

Nota di ADR 0007 e nota della spec 15 con il rimando alla spec 17. Nessun requisito nuovo. Le
precisazioni di RF-027b non cambiano decisioni del PRD: lo rendono esplicito su quale dato è il
nome.

`ROADMAP.md`: riga 0.19.1 ⏳, M41. `PROGRESS.md`: sezione M41.

## Linea di partenza

Aggiornata:

- totale 96,81 % → 96,85 %;
- `mcp_server` 97,15 % → 97,28 %;
- `cli` corretto a 95,90 %: è il valore misurato prima della spec, non un peggioramento;
- unit test 2833 → 2879.

Debiti aperti della linea di partenza: nessuna violazione `P-<mm>` aperta, nessun controllo "da
preparare".

## Problemi

Nessuno.
