# Task 17 – Correzioni del server MCP del 2026-12-05

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

Regola comune: un test nuovo si scrive prima del codice e fallisce per il motivo giusto. Fanno
eccezione i test delle correzioni già scritte, cioè quelle su `main`, nel working tree e in
`cf30df0`: per loro la prova che falliscono senza la correzione si fa in `verifica`, sul `src/` di
prima di ogni correzione (piano, "Flussi"). Ogni test porta `# criterio: 17-Cmm` sulla riga sopra,
in aggiunta ai marker che ha già. Si committa con i cinque controlli bloccanti verdi e la
copertura ≥ 85 %; messaggi Conventional Commits in italiano, con l'id del task.

## Elenco

### [x] T01 – Correzioni della revisione del delta e dei post collegati

- Criteri: 17-C07 (livelli 3–6), 17-C08 (codice indentato), 17-C09, 17-C10, 17-C11 (senza
  `customId` né `communityId`, con stato ed eliminazione)
- Dipende da: nessuno
- Test: `tests/unit/test_mcp_delta.py::test_header_of_any_level_reads_as_a_heading`,
  `::test_blank_line_after_a_heading_stays_before_indented_code`,
  `::test_heading_inside_a_list_or_quote_keeps_its_line`,
  `::test_stripped_indentation_is_lost_formatting`;
  `tests/unit/test_mcp_server_read.py::TestStreamAndDetail::test_get_post` (campi 1502 e 1503); test di
  caratterizzazione nuovo: un oggetto con `title` ma senza i campi di un post è ridotto come oggi,
  senza le chiavi con "link"
- Passi:
  1. test di caratterizzazione dell'oggetto con `title` senza i campi di un post, verde;
  2. marker 17-Cxx sui test della revisione già nel working tree;
  3. commit `fix(mcp): …` (17-T01) di `delta.py`, `results.py`, dei test, della guida, della nota
     di ADR 0007, della nota della spec 15 e di RF-031d nel PRD, così come sono nel working tree.

### [x] T02 – Merge degli errori di validazione

- Criteri: 17-C12, 17-C13
- Dipende da: T01 (working tree pulito)
- Test: quelli di `cf30df0` in `tests/unit/test_mcp_server_errors.py` e
  `tests/unit/test_mcp_server_posts.py`
- Passi:
  1. `git merge --no-ff bugfix_errori_validazione_campi`;
  2. conflitti su `specs/prd.md` e `docs/guides/mcp-server.md`: si tengono le due parti;
  3. controlli bloccanti, `mkdocs build --strict` e pre-commit verdi; commit del merge (17-T02);
  4. con la conferma del maintainer, si eliminano il branch e il suo worktree
     (`.claude/worktrees/bugfix-errori-validazione-campi-842e95`).

### [x] T03 – `header` valido in lettura solo da 1 a 6

- Criteri: 17-C07
- Dipende da: T01
- Test: `tests/unit/test_mcp_delta.py::test_formatting_outside_the_subset_is_lost`, casi nuovi in
  `_LOSING`: `header` stringa, negativo e booleano danno il testo della riga con
  `formatting_lost: true`; `::test_header_zero_is_an_absent_attribute`: `header: 0` è una riga
  normale, senza `formatting_lost` (attributo falsy, come `false` e `null`)
- Passi:
  1. test rossi: oggi `-1` scrive `" Titolo"` e `true` scrive `# Titolo` (il caso stringa e
     `header: 0` sono già verdi);
  2. in `delta.py` un `header` è valido solo se è un intero, non booleano, da 1 a `_MAX_HEADER`;
  3. commit `fix(mcp): …` (17-T03).

### [x] T04 – Test mancanti e marker della spec 17

- Criteri: 17-C01, 17-C02, 17-C03, 17-C04, 17-C05, 17-C06, 17-C07 (livelli 1–2 e oltre il
  sesto), 17-C08, 17-C11 (forma), 17-C12, 17-C13
- Dipende da: T02, T03
- Test: nuovi
  - `tests/unit/test_facade_posts_event.py`: invitato con nome, cognome e caption diversa →
    "Nome Cognome"; con la sola caption → la caption (17-C04, caratterizzazione: verde anche
    prima);
  - `tests/unit/test_mcp_delta.py`: due titoli separati da una riga vuota → nessuna riga vuota tra
    le due righe in grassetto (17-C08).
- Passi:
  1. i due test nuovi; se uno è rosso, ci si ferma e si dice al maintainer: è un difetto da
     decidere, non da correggere nel task;
  2. marker 17-Cxx sui test esistenti, come nella "Strategia di test" del piano:
     `TestPersonName`, `TestIdentity.test_personal_identity`,
     `TestPostsComment.test_table_output`, i test dei titoli e delle righe vuote,
     `test_header_read_from_interacta_is_still_a_heading`, `test_get_post`, i test degli errori di
     validazione;
  3. commit `test: …` (17-T04).

### [x] T05 – Chiusura

- Criteri: tutti
- Dipende da: T04
- Test: nessuno nuovo; si verifica con `mkdocs build --strict`, pre-commit e la rilettura delle
  sezioni toccate
- Passi:
  1. PRD:
     - RF-027b precisato: nome = nome e cognome, la caption come ripiego; forma del post
       collegato;
     - RF-021 e RF-021e: la stessa regola del nome;
     - RF-027d e RF-031d: "precisato dalla spec 17" al posto dei branch;
     - nella storia, una riga per la spec 17 al posto delle due righe dei branch;
  2. nota di ADR 0007: cita la spec 17 al posto di `bugfix_revisione_delta`;
  3. `ROADMAP.md`: riga ⏳ 0.19.1, M41, con il link alla spec 17;
  4. commit `docs: …` (17-T05);
  5. `/sddpa:verifica 16`: comprende la prova sul codice di prima di ogni correzione e la sezione
     M41 in `PROGRESS.md`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 17-C01 | T04 |
| 17-C02 | T04 |
| 17-C03 | T04 |
| 17-C04 | T04 |
| 17-C05 | T04 |
| 17-C06 | T04 |
| 17-C07 | T01, T03, T04 |
| 17-C08 | T01, T04 |
| 17-C09 | T01 |
| 17-C10 | T01 |
| 17-C11 | T01, T04 |
| 17-C12 | T02, T04 |
| 17-C13 | T02, T04 |
