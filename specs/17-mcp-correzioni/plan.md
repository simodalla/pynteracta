# Piano 17 – Correzioni del server MCP del 2026-12-05

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Il codice delle quattro correzioni esiste già: due sono su `main`, una è sul branch
`bugfix_errori_validazione_campi` (`cf30df0`) e una è nel working tree di questo branch. Il piano
le porta su `m41_mcp_correzioni` in quest'ordine:

1. committa le correzioni della revisione;
2. unisce `bugfix_errori_validazione_campi` con un merge `--no-ff`;
3. aggiunge i marker `# criterio: 17-Cxx` ai test esistenti e scrive i test che mancano;
4. allinea PRD, ADR 0007, spec 15 e ROADMAP alla spec 17.

L'unico codice nuovo è un controllo più stretto sull'`header` in lettura (17-C07, vedi Scelte
tecniche). La prova del "test prima del codice" si fa in `verifica`: i test dei criteri girano sul
`src/` di prima di ogni correzione.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/mcp_server/delta.py` | modificato (già nel working tree, più il controllo dell'`header`) | 17-C05…17-C10 |
| `src/pynteracta/mcp_server/results.py` | modificato (già nel working tree) | 17-C11 |
| `src/pynteracta/mcp_server/errors.py` | modificato (dal merge di `cf30df0`) | 17-C12, 17-C13 |
| `src/pynteracta/models/facade/users.py`, `mcp_server/results.py`, `cli/posts_write.py`, `models/facade/posts_event.py` | già su `main` | 17-C01…17-C04, nessuna modifica |
| `tests/unit/test_mcp_delta.py` | modificato | marker 17-C05…17-C10; casi `header` non valido e due titoli consecutivi |
| `tests/unit/test_mcp_server_read.py` | modificato | marker 17-C01, 17-C02, 17-C11; oggetto con `title` senza i campi di un post |
| `tests/unit/test_mcp_server_errors.py`, `tests/unit/test_mcp_server_posts.py` | modificati (dal merge) | marker 17-C12, 17-C13 |
| `tests/unit/test_cli_posts_write.py` | modificato | marker 17-C03 su `test_table_output` |
| `tests/unit/test_facade_posts_event.py` | modificato | 17-C04: invitato con nome, cognome e caption diversa; con la sola caption |
| `specs/prd.md` | modificato | RF-027b, RF-021, RF-021e precisati; RF-027d e RF-031d attribuiti alla spec 17; una riga di storia |
| `specs/adr/0007-…md` | modificato | la nota cita la spec 17 al posto di `bugfix_revisione_delta` |
| `specs/15-mcp-scritture-gruppi/spec.md` | modificato (già nel working tree) | la nota rimanda anche alla spec 17 |
| `docs/guides/mcp-server.md` | modificato (working tree e merge) | titoli in elenchi e citazioni, errori di validazione |
| `ROADMAP.md` | modificato | riga ⏳ 0.19.1, M41 |

## Modello dati e migrazioni

Nessuna modifica.

## Flussi

```
Integrazione (ordine dei commit)
  1. fix: correzioni della revisione (working tree) → commit su m40
  2. merge --no-ff bugfix_errori_validazione_campi → conflitti attesi su
     specs/prd.md e docs/guides/mcp-server.md: si tengono le due parti
  3. test: marker 17-Cxx e test mancanti; controllo dell'header in delta.py
  4. docs: PRD, ADR 0007, ROADMAP

Prova del "test prima del codice" (in verifica, per ogni correzione)
  git archive <commit di prima> src | tar -x -C <scratch>/prima-<commit>
  PYTHONPATH=<scratch>/prima-<commit>/src uv run pytest <test dei criteri della correzione>
  → atteso: falliscono i test dei criteri cambiati dalla correzione;
    passano 17-C04 (comportamento non cambiato, vedi Test di caratterizzazione)
  commit di prima: 54d0faa (17-C01…17-C03), 0f6a2bc (17-C05, 17-C06, 17-C08, 17-C11 forma),
                   9aaed7f (17-C07, 17-C09, 17-C10, 17-C11 senza communityId, 17-C12, 17-C13)
```

`PYTHONPATH` precede l'installazione editabile, quindi il pacchetto importato è quello di prima.
I test restano quelli attuali. Un test che fallisce solo perché importa un simbolo nuovo non conta
come prova: in `verifica.md` va registrato a parte.

## Interfaccia

Nessun messaggio nuovo oltre a quelli delle correzioni: `<CODICE> on field <campo>` e
`; and <N> more` negli errori di validazione (testi in inglese, come il resto degli errori MCP).

## Configurazione

Nessuna.

## Sicurezza e dati personali

- Errori di validazione: entrano solo codici e campi che hanno la forma di un identificatore
  (`_CODE_RE`, `_FIELD_RE`). Valori, `defaultMessage`, `args` e il resto del body non entrano mai
  (17-C13; regola "token e segreti mai nei log" e "dati personali fuori dai log").
- Nessun log nuovo, nessun segreto toccato.
- La prova sul codice di prima usa solo test unitari con `respx`: nessuna chiamata al tenant.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `EventInvitee.name` (`posts_event.py`) | Prima e dopo `c50da1f`: nome e cognome, la caption solo se mancano. La correzione ha solo spostato la regola in `display_name()`. | `test_facade_posts_event.py`: invitato con nome, cognome e caption diversa → "Nome Cognome"; con la sola caption → la caption (17-C04). Passa anche sul codice di prima, ed è atteso. |
| Riduzione di un oggetto con `title` ma senza i campi di un post (`results._custom_value`) | Ridotto come un oggetto qualsiasi, senza le chiavi con "link". | Caso in `test_mcp_server_read.py` o test diretto di `results.custom_fields` (casi limite di 17-C11). |

Il resto del codice toccato ha già test che ne fissano il comportamento: i test delle spec 11 e 15
con marker `11-C*` e `15-C36`/`15-C37`.

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 17-C01 | `TestPersonName.test_first_and_last_name_win_over_caption`; `TestIdentity.test_personal_identity` (caption `PERSON_CAPTION` diversa dal nome negli helper) | unitario (esistenti, marker) |
| 17-C02 | `TestPersonName.test_caption_only_when_name_is_missing`, `test_no_name_at_all` | unitario (esistenti, marker) |
| 17-C03 | `TestPostsComment.test_table_output`: snapshot con `creator` "Maria Rossi" e caption "Ufficio Protocollo" nella fixture | unitario (esistente, marker) |
| 17-C04 | invitato con nome, cognome e caption; con la sola caption | unitario (nuovo) |
| 17-C05 | `test_headings_become_bold_lines` (livelli 1, 2, 3, 6, titolo con formattazione in linea) | unitario (esistente, marker) |
| 17-C06 | `test_headings_come_back_as_bold_lines_and_stay_stable` | unitario (esistente, marker) |
| 17-C07 | `test_header_read_from_interacta_is_still_a_heading` (1, 2), `test_header_of_any_level_reads_as_a_heading` (3, 4, 6); in `_LOSING` `titolo-oltre-il-sesto` più i casi nuovi `header` stringa, negativo e booleano; `header: 0` come attributo assente | unitario (esistenti, marker; casi nuovi) |
| 17-C08 | `test_blank_line_after_a_heading_adds_no_empty_line`, `test_blank_lines_between_paragraphs_stay`, `test_blank_line_after_a_heading_stays_before_indented_code`; nuovo: due titoli separati da una riga vuota | unitario (esistenti, marker; un caso nuovo) |
| 17-C09 | `test_heading_inside_a_list_or_quote_keeps_its_line` | unitario (esistente, marker) |
| 17-C10 | `test_stripped_indentation_is_lost_formatting` | unitario (esistente, marker) |
| 17-C11 | `TestStreamAndDetail.test_get_post` (campi 1502 e 1503); nuovo: oggetto con `title` senza i campi di un post | unitario (esistente, marker; un caso nuovo) |
| 17-C12 | `test_custom_field_is_named_by_id`, `test_field_without_custom_field_id`, `test_list_shape_without_wrapper`, `test_many_entries_are_capped`; in `test_mcp_server_posts.py` il `400` di `create_post` | unitario (dal merge, marker) |
| 17-C13 | `test_values_messages_and_args_are_never_repeated`, `test_parts_that_are_not_identifiers_are_dropped`, `test_body_without_usable_entries_keeps_todays_message`, `test_only_validation_errors_get_details`, `test_library_validation_error_without_body_is_unchanged` | unitario (dal merge, marker) |

Un test che già porta i marker `15-C36`/`15-C37` riceve anche il marker della spec 17, su una riga
in più: la forma è la stessa di `TestIdentity`, che ha due marker.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| In lettura un `header` è valido solo se è un intero da 1 a 6 e non un booleano; altrimenti la riga perde l'attributo e dà `formatting_lost` | Lasciare il controllo attuale (`isinstance(header, int)` e `header > 6`) | Oggi `header: -1` scrive `" Titolo"` con uno spazio davanti e `header: true` scrive `# Titolo`. Per la spec sono `header` non validi (17-C07). Il test nuovo fallisce sul codice attuale. `header: 0` resta come oggi un attributo assente: il lettore tratta ogni attributo falsy (`0`, `false`, `null`, `""`) come tolto, secondo la convenzione di Quill (precisato in 17-T03 con il maintainer). |
| Prima il commit delle correzioni della revisione, poi il merge di `cf30df0` | Prima il merge | Con il working tree pulito il merge non rischia di mescolare modifiche non committate; i conflitti su PRD e guida si risolvono una volta sola. |
| Il commit delle correzioni della revisione è `fix(mcp): …` con l'id del task | Un commit `test:` o `docs:` | Sono cambi di comportamento: semantic-release deve vederli come patch. |
| La prova sul codice di prima usa `git archive` di `src/` in una cartella temporanea e `PYTHONPATH` | Un worktree git del commit di prima; `git stash` | Niente branch né worktree in più, e lo stash è condiviso con gli altri worktree. |
| Le attribuzioni nel PRD passano ai branch `bugfix_*` alla spec 17 con il task di chiusura | Cambiarle nei commit delle correzioni | Un solo punto in cui il PRD cambia per la spec, come nelle spec precedenti. |

## Rischi

- Conflitti del merge su `specs/prd.md` e `docs/guides/mcp-server.md` → si tengono entrambe le
  parti. Dopo il merge si eseguono tutti i controlli bloccanti, `mkdocs build --strict` e
  pre-commit.
- Un test di prova fallisce sul codice di prima per un motivo diverso dalla correzione (import di un
  simbolo nuovo, fixture cambiata) → in `verifica.md` si registra il motivo vero; se un criterio
  non ha una prova valida, si dichiara.
- Il controllo dell'`header` più stretto cambia la lettura di un delta con `header` negativo o booleano →
  Interacta non li produce; nel peggiore dei casi la riga torna come testo con `formatting_lost`,
  che è il comportamento dichiarato per i casi non validi.
