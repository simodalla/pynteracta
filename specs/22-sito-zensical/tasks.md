# Task 22 – Sito della documentazione con Zensical

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

## Regole comuni

**Test.**

- Un test nuovo si scrive prima del codice e fallisce per il motivo giusto.
- Ogni test porta `# criterio: 22-Cmm` sulla riga sopra.
- I test stanno in `tests/unit/test_docs_site.py` e caricano lo script come
  `test_generate_models.py`.
- I casi d'errore usano mini-siti in `tmp_path`.
- I test sul sito del repository usano una fixture di sessione: copia `docs/`, `overrides/`,
  `src/` e `mkdocs.yml` e costruisce una volta sola.

**Commit.**

- Si committa con i cinque controlli bloccanti verdi; la copertura di `src/` non cambia.
- Messaggi Conventional Commits in italiano, con l'id del task. Il tipo dipende da cosa cambia:
  - `build(docs):` per lo script, la configurazione del sito e le dipendenze;
  - `ci:` per i workflow;
  - `test:` per la sola caratterizzazione;
  - `docs:` per i soli documenti.
- Nessun `feat` né `fix`: il rilascio è la patch 0.22.1, senza cambiamenti visibili nel
  pacchetto.

**Cosa resta acceso fino alla chiusura.** Fino a T04, MkDocs resta installato e
`uv run mkdocs build --strict` funziona. Dopo T04 non funziona più, e fino alla chiusura (T09)
il controllo del sito è il comando unico.

## Elenco

### [x] T01 – Apertura e caratterizzazione della build MkDocs

- Criteri: prepara 22-C01 e 22-C02
- Dipende da: nessuno
- Test: nessun test nuovo. Le due fixture sono la fotografia della build di oggi, che i test di
  T04 confrontano con la build Zensical. Si verifica che `mkdocs_urls.txt` abbia le pagine
  `*.html` di `site/` e di `site/it/`, con 31 pagine di contenuto per lingua più il `404.html`
  inglese, e che `mkdocs_nav_it.txt` abbia 34 titoli.
- Passi:
  1. riga ⏳ **0.22.1** (M46) in `ROADMAP.md` con il rimando a
     `specs/22-sito-zensical/spec.md`; la sezione "Docs site" rimanda alla spec;
  2. `uv run mkdocs build --strict` sul codice di oggi, poi salvare in
     `tests/fixtures/docs_site/mkdocs_urls.txt` l'elenco ordinato dei `*.html` sotto `site/`,
     con i percorsi relativi;
  3. salvare in `tests/fixtures/docs_site/mkdocs_nav_it.txt` i titoli del menu di
     `site/it/index.html`, in ordine, uno per riga;
  4. commit `test: caratterizzazione della build MkDocs del sito e riga 0.22.1 in ROADMAP
     (22-T01)`.

### [x] T02 – Confronto delle lingue (`check`)

- Criteri: 22-C08, 22-C09, 22-C10, 22-C11 (la parte del `check`), 22-C12
- Dipende da: nessuno
- Test: `tests/unit/test_docs_site.py`.
  - Titoli: mancante, livello diverso, ancora diversa, ordine scambiato → exit 1, con la pagina
    e il primo titolo diverso; coppia uguale → 0.
  - Blocchi di codice: blocco in meno, linguaggio diverso, ordine scambiato → 1; commento
    tradotto → 0.
  - Link: esterno diverso, ripetuto una volta in meno, interno diverso → 1, con l'indirizzo;
    ordine diverso → 0.
  - File: `.it.md` orfano → 1; pagina senza traduzione → 0.
  - Navigazione: voce senza titolo italiano → 1, con la voce; titolo uguale all'inglese → 0.
- Passi:
  1. scrivere i test sui mini-siti, ciascuno con un `mkdocs.yml` che ha le estensioni Markdown
     ed `extra.i18n.it.nav`;
  2. creare `scripts/docs_site.py`: argparse con il comando `check`, `page_outline()`,
     `compare_pages()`, `find_orphans()`, `check_nav_titles()`, messaggi in inglese su stderr,
     exit 0 o 1;
  3. commit `build(docs): confronto delle lingue del sito, comando check (22-T02)`.

### [x] T03 – Ancore inglesi sui titoli delle pagine italiane

- Criteri: prepara 22-C03 e 22-C17 (i titoli delle pagine del repository)
- Dipende da: T02
- Test: `compare_pages()` applicato a tutte le 17 coppie di `docs/` non trova problemi di
  titoli, blocchi o link. Senza le ancore il test fallisce sui 16 titoli di livello 1.
- Passi:
  1. scrivere il test sulle coppie del repository;
  2. aggiungere `{ #<id inglese> }` al titolo di livello 1 delle 16 pagine `.it.md` che non
     l'hanno;
  3. commit `docs: ancora inglese sul titolo delle pagine italiane (22-T03)`.

### [x] T04 – Build con Zensical e configurazione del sito

- Criteri: 22-C01, 22-C02, 22-C03, 22-C04, 22-C06, 22-C07, 22-C11 (la parte del sito), 22-C14,
  22-C17
- Dipende da: T01 (fixture), T02 e T03
- Test:
  - Sulla copia del sito del repository, con la fixture di sessione:
    - exit 0 (C17);
    - elenco delle pagine uguale a `mkdocs_urls.txt` più `it/404.html`, e nessun `.it/` in
      sitemap e ricerca (C01);
    - `lang`, descrizione e menu di `mkdocs_nav_it.txt`, testo italiano e inglese al posto
      giusto (C02);
    - id dei titoli uguali tra le lingue (C03);
    - rimandi API sotto `it/` e nessun riferimento irrisolto (C04).
  - Sui mini-siti: link e ancora rotti in inglese (C06); ancora rotta solo in `.it.md`, con
    `docs/pagina.it.md:<riga>` nell'output (C07); pagina non tradotta in inglese sotto `it/`
    (C11).
  - `rewrite_paths()` sulla riga colorata registrata dal prototipo.
  - Lettura di `pyproject.toml` e `mkdocs.yml` (C14).
- Passi:
  1. scrivere i test;
  2. nello script:
     - `assemble_italian()` e `italian_config()`, nella cartella temporanea;
     - `run_build()` e `rewrite_paths()`;
     - il comando `build`, predefinito, che continua dopo un errore e stampa il riepilogo;
  3. `mkdocs.yml`:
     - senza `i18n`;
     - con `theme.variant: classic` ed `exclude_docs: "*.it.md"`;
     - con `extra.alternate` (link relativo e URL assoluto);
     - con `extra.i18n.it`: descrizione e 34 titoli;
  4. `pyproject.toml`: tolti `mkdocs-material` e `mkdocs-static-i18n`, `zensical~=0.1.6`;
     poi `uv lock` e `uv sync`;
  5. commit `build(docs): sito costruito da Zensical in due lingue (22-T04)`.

### [x] T05 – Selettore di lingua e `hreflang` sulla pagina gemella

- Criteri: 22-C05
- Dipende da: T04
- Test: sulla copia del sito, per `cli/`, `it/cli/` e le due home:
  - il link del selettore verso l'altra lingua porta alla pagina gemella;
  - il `hreflang` dell'head è l'URL assoluto della pagina gemella.
  Senza override il test fallisce, perché i link puntano alle home.
- Passi:
  1. scrivere il test;
  2. `overrides/partials/alternate.html`, con il link `alt.link ~ page.url`;
  3. `overrides/main.html`, con il blocco `site_meta` copiato da Zensical 0.1.6, un commento
     sulla versione d'origine e `alt.url ~ page.url` negli `hreflang`;
  4. `theme.custom_dir: overrides` in `mkdocs.yml`; la configurazione italiana lo rende
     assoluto;
  5. commit `build(docs): selettore di lingua e hreflang sulla pagina gemella (22-T05)`.

### [x] T06 – Anteprima in locale (`serve`)

- Criteri: 22-C16
- Dipende da: T04
- Test: `serve()` su un mini-sito, con porta 0, in un thread. Una GET a `/` e una a `/it/`
  rispondono 200 con la home della lingua; poi il server si ferma.
- Passi:
  1. scrivere il test;
  2. comando `serve [--port N]`: prima `build`, poi `ThreadingHTTPServer` su `127.0.0.1` sulla
     cartella `site/`, con 8000 come porta di default;
  3. commit `build(docs): anteprima locale delle due lingue, comando serve (22-T06)`.

### [x] T07 – CI, pubblicazione e hook di pre-commit

- Criteri: 22-C13, 22-C15
- Dipende da: T04
- Test:
  - C15, lettura dei workflow:
    - il job `docs` di `ci.yml` e `docs.yml` hanno uno step con
      `uv run python scripts/docs_site.py build`;
    - nessuno step contiene `mkdocs build`;
    - `upload-pages-artifact` usa `path: site/`.
  - C13, lettura di `.pre-commit-config.yaml`:
    - c'è l'hook locale `docs-languages` sul comando `check`, con `pass_filenames: false`;
    - il suo `files` corrisponde a `docs/cli.it.md` e a `mkdocs.yml`, non a `src/x.py`.
- Passi:
  1. scrivere i test;
  2. `ci.yml` e `docs.yml`: il comando unico al posto di `uv run mkdocs build --strict`;
  3. `.pre-commit-config.yaml`: hook `repo: local`, `language: system`;
  4. lanciare `uv run pre-commit run --all-files`, che deve essere verde;
  5. commit `ci: sito costruito dal comando unico, confronto delle lingue in pre-commit
     (22-T07)`.

### [x] T08 – Controllo a vista e prova dell'hook (manuale)

- Criteri: 22-C13 (il commit bloccato davvero); verifica manuale della spec (aspetto)
- Chi: maintainer
- Cosa fare:
  1. `uv run python scripts/docs_site.py serve`, poi aprire `http://127.0.0.1:8000/`. Controllare
     che l'aspetto sia quello del sito pubblicato oggi: variante `classic`, palette indigo,
     header, tab di navigazione, ricerca in inglese e in italiano. Controllare anche che il
     selettore resti sulla stessa pagina, su `cli/` e su una pagina API.
  2. Cambiare il linguaggio di un blocco di codice in `docs/urls.it.md` e provare un commit.
     L'hook `docs-languages` deve bloccarlo e nominare la pagina. Poi annullare la modifica.
- Esito (2026-12-15, fatto da Claude su richiesta del maintainer):
  1. **Aspetto: ok.** Confronto in Chrome tra il sito pubblicato e l'anteprima di `serve`, su
     `cli/`, `it/cli/` e `it/api/users/`. Header indigo, tab di navigazione, barra laterale,
     tipografia, blocchi di codice e colori sono gli stessi. Le differenze vengono dal tema di
     Zensical:
     - l'indice della pagina si chiama "On this page" (in italiano resta "Indice");
     - il codice nei titoli dell'indice è in monospazio;
     - la ricerca mostra la scorciatoia ⌘K e i risultati in una finestra centrata.

     Il selettore porta da `cli/` a `it/cli/`. Su `it/api/users/` porta a `api/users/`, e gli
     `hreflang` sono gli URL assoluti delle pagine gemelle. La ricerca italiana
     ("paginazione") trova le pagine italiane.

     Il maintainer ha visto anche un'anteprima con la variante `modern`: la riga delle tab
     trabocca, con l'ultima voce tagliata. Ha deciso di chiudere la spec con `classic` e di
     valutare `modern` a parte, dopo il merge.
  2. **Hook: ok.** Al primo tentativo nel clone non c'era nessun hook di pre-commit installato,
     e il commit di prova è passato. Il problema c'era già prima della spec. Il commit è stato
     annullato con `git reset --soft HEAD~1`.

     Gli hook sono stati poi installati, su richiesta del maintainer, con
     `uv run pre-commit install -t pre-commit -t commit-msg`. Con il linguaggio di un blocco di
     `docs/urls.it.md` cambiato (`python` → `bash`), il commit è bloccato da `docs-languages`
     con il messaggio `docs/urls.it.md: code blocks differ from the English page`. Poi la
     pagina è stata ripristinata.

### [x] T09 – Chiusura: documenti e PRD

- Criteri: nessuno nuovo; chiude la spec (la spec non introduce requisiti nuovi)
- Dipende da: T01–T08
- Test: nessuno.
  - Si verifica che `uv run python scripts/docs_site.py build` e
    `uv run pre-commit run --all-files` siano verdi.
  - Si verifica anche che nel repository non resti `mkdocs build` né `mkdocs serve`, fuori da
    `specs/`, `CHANGELOG.md` e `PROGRESS.md`.
- Passi:
  1. `README.md`: per l'anteprima, `scripts/docs_site.py serve` e `uv run zensical serve`;
     `CONTRIBUTING.md` e `WORKFLOW.md` passano al comando unico; `docs/development-workflow.md`
     e `.it.md` si toccano solo se citano il comando;
  2. `CLAUDE.md`:
     - lo stack dice Zensical al posto di `mkdocs-material`;
     - nella Configurazione SDD, il controllo di verifica aggiuntivo diventa
       `uv run python scripts/docs_site.py build`;
     - anche la voce della checklist sulle pagine di `docs/` cita il comando unico;
  3. `specs/prd.md`: RNF-006 realizzato dalla spec 22 e riga nella storia;
     `ROADMAP.md`: la sezione "Docs site" dice che il passaggio è fatto. Il controllo online
     del sito pubblicato resta alla verifica manuale dopo il deploy;
  4. commit `docs: chiusura della spec 22, documenti e PRD sul sito con Zensical (22-T09)`.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 22-C01 | T01 (caratterizzazione), T04 |
| 22-C02 | T01 (caratterizzazione), T04 |
| 22-C03 | T03, T04 |
| 22-C04 | T04 |
| 22-C05 | T05 |
| 22-C06 | T04 |
| 22-C07 | T04 |
| 22-C08 | T02 |
| 22-C09 | T02 |
| 22-C10 | T02 |
| 22-C11 | T02, T04 |
| 22-C12 | T02 |
| 22-C13 | T07, T08 |
| 22-C14 | T04 |
| 22-C15 | T07 |
| 22-C16 | T06 |
| 22-C17 | T03, T04 |
