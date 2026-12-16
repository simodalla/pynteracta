# Task 24 – Sito con la variante `modern` e pagine in sezioni

Stato: approvati
Spec: [spec.md](spec.md) · Piano: [plan.md](plan.md)

## Regole comuni

**Test.**

- Un test nuovo si scrive prima della modifica e fallisce per il motivo giusto. Fa eccezione
  24-C05: il comportamento è già di Zensical, e il test lo fissa.
- Ogni test porta `# criterio: 24-Cmm` sulla riga sopra. I test della spec 22 che si aggiornano
  tengono anche il loro marker.
- I test stanno in `tests/unit/test_docs_site.py` e, salvo dove indicato, usano la build di
  sessione `built_repo_site`.

**Commit.**

- Si committa con i cinque controlli bloccanti e
  `uv run python scripts/docs_site.py build` verdi.
- Messaggi Conventional Commits in italiano, con l'id del task: `build(docs):` per la
  configurazione e la struttura del sito, `test:` per i soli test, `docs:` per i soli documenti.
- Nessun `feat` né `fix`: il rilascio è la patch 0.22.3, senza cambiamenti visibili nel pacchetto.

## Elenco

### [x] T01 – Apertura ed elenco degli indirizzi pubblicati

- Criteri: 24-C03, 24-C05
- Dipende da: nessuno
- Test:
  - nessun indirizzo di `published_urls.txt` (per ora i 63 di oggi) manca dal sito; su una
    cartella in `tmp_path` con un indirizzo in meno, `missing_urls()` lo nomina (C03);
  - mini-sito con `redirect_maps` verso un file inesistente: `main(["build"])` ritorna 1; con la
    destinazione giusta ritorna 0 (C05).
- Passi:
  1. riga ⏳ **0.22.3** (M48) in `ROADMAP.md`, con il rimando a
     `specs/24-sito-modern/spec.md`;
  2. `git mv` di `mkdocs_urls.txt` in `published_urls.txt` e di `mkdocs_nav_it.txt` in
     `nav_it.txt`, contenuto invariato, e percorsi aggiornati nei test;
  3. scrivere i test, con le funzioni di supporto `missing_urls()` e `is_redirect()`;
  4. commit `test: elenco degli indirizzi pubblicati del sito e riga 0.22.3 in ROADMAP
     (24-T01)`.

### [x] T02 – Pagine in sezioni e redirect

- Criteri: 24-C02, 24-C03, 24-C04, 24-C06, 24-C07, 24-C09
- Dipende da: T01
- Test:
  - le pagine HTML sono quelle di `published_urls.txt`, ora con i 16 indirizzi nuovi, più
    `it/404.html`; i redirect sono esattamente i 16 vecchi indirizzi (C02, aggiorna 22-C01);
  - ogni redirect porta alla stessa pagina nella stessa lingua, che esiste e non è un redirect,
    e il suo script aggiunge `window.location.hash` (C04);
  - sitemap e indici di ricerca hanno gli indirizzi nuovi e non i vecchi (C06);
  - i 37 titoli del menu sono quelli di `nav_en.txt` e `nav_it.txt` (C07, aggiorna 22-C02);
  - selettore e `hreflang` di una pagina per ogni sezione nuova portano alla pagina gemella, non
    a un redirect (C09, aggiorna 22-C05);
  - il controllo di lingua e descrizione italiane salta i redirect (22-C02).
- Passi:
  1. scrivere i test e aggiornare le fixture;
  2. `git mv` delle 8 pagine e delle loro traduzioni in `getting-started/`, `usage/` e
     `development/`;
  3. correggere i link relativi da e verso le pagine spostate, il percorso `docs/cli.md` nel
     testo di `development-workflow` e i percorsi in `tests/unit/test_docs_snippets.py`;
  4. `mkdocs.yml`: `nav` con le sezioni, titoli in `extra.i18n.it.nav` e plugin `redirects`; poi
     togliere per prova una voce dei redirect, vedere fallire C03 con l'indirizzo, e rimetterla;
  5. commit `build(docs): pagine del sito in sezioni, con redirect dai vecchi indirizzi
     (24-T02)`.

È il task più grande, ma non si divide: con `--strict` ogni stato intermedio fa fallire la build.

### [x] T03 – Variante `modern` e menu richiudibile

- Criteri: 24-C01, 24-C08
- Dipende da: T02
- Test:
  - `mkdocs.yml` ha `variant: modern` e nessuna delle opzioni `navigation.tabs`,
    `navigation.sections` e `navigation.expand` (C01, aggiorna 22-C14);
  - in una pagina di ogni sezione, nelle due lingue, è `checked` solo la casella di quella
    sezione; nella home nessuna (C08).
- Passi:
  1. scrivere i test;
  2. `mkdocs.yml`: variante, commento aggiornato e opzioni tolte;
  3. usare `modern` anche nei mini-siti dei test;
  4. commit `build(docs): variante modern e menu laterale richiudibile (24-T03)`.

### [x] T04 – Link del README e percorsi negli altri documenti

- Criteri: 24-C10
- Dipende da: T02
- Test: nel README non c'è `blob/main/docs/`; ogni link a
  `https://simodalla.github.io/pynteracta/…` corrisponde a una pagina costruita che non è un
  redirect, e l'ancora, se c'è, è un `id` della pagina.
- Passi:
  1. scrivere il test;
  2. `README.md`: i 15 link agli indirizzi inglesi del sito, e il nome della pagina al posto
     dell'etichetta `docs/configuration.md`; poi sbagliare per prova un link e un'ancora, vedere
     fallire il test, e ripristinarli;
  3. `CONTRIBUTING.md`, `WORKFLOW.md` e `tests/integration/.env.example`: percorsi nuovi;
  4. cercare i vecchi percorsi nel repository: restano solo nei documenti storici elencati in
     "Fuori ambito", in `specs/`, nella mappa dei redirect, negli esempi delle docstring di
     `scripts/docs_site.py` e di `tests/unit/test_docs_site.py`, dove il percorso è solo
     illustrativo, e in `CLAUDE.md`, che si aggiorna in T06;
  5. commit `docs: link del README al sito pubblicato (24-T04)`.

### [x] T05 – Controllo nel browser (manuale)

- Criteri: nessuno; è la verifica manuale della spec, tranne il sito pubblicato
- Dipende da: T03
- Chi: maintainer
- Cosa fare: lanciare `uv run python scripts/docs_site.py serve` e aprire
  `http://127.0.0.1:8000/`.
  1. **Aspetto**, in inglese e in italiano, a finestra larga e stretta: home, `usage/cli/`, una
     pagina delle guide e una API. Nessun testo tagliato o sovrapposto.
  2. **Menu da tastiera**: con Tab e Invio o Spazio si raggiunge, si apre e si chiude una
     sezione, anche a finestra stretta.
  3. **Redirect**: `/cli/#exit-codes` e `/it/cli/#exit-codes` arrivano al titolo giusto, nella
     stessa lingua.
- Esito (2026-12-16, fatto da Claude su richiesta del maintainer, nel browser integrato):
  1. **Aspetto: ok.** A 1440×900: home, `it/usage/cli/`, `guides/mcp-server/` e
     `it/api/users/`. A 375×812: `it/usage/cli/`, con il menu chiuso e aperto, e `api/users/`.
     Nessun testo tagliato e nessuno scorrimento orizzontale della pagina; i blocchi di codice
     larghi scorrono da soli.
  2. **Menu da tastiera: ok a finestra larga, con un limite a finestra stretta.** Con Tab e
     Invio una sezione si raggiunge, si apre e si chiude, e le sue pagine entrano nel giro di
     Tab solo quando è aperta. A finestra stretta vale lo stesso dentro il menu, ma il pulsante
     ☰ che lo apre non si raggiunge con Tab. È un limite del tema: il sito pubblicato con
     `classic` ha lo stesso HTML. Il maintainer lo ha accettato.
  3. **Redirect: ok.** `/cli/#exit-codes` arriva a "Exit codes" in `/usage/cli/`, e
     `/it/cli/#exit-codes` a "Codici di uscita" in `/it/usage/cli/`.

### [x] T06 – Chiusura: documenti e PRD

- Criteri: 24-C11 (la spec non introduce requisiti nuovi)
- Dipende da: T01–T05
- Test: `test_repository_site_builds` prende anche il marker 24-C11. Si verifica che
  `uv run python scripts/docs_site.py build` e `uv run pre-commit run --all-files` siano verdi.
- Passi:
  1. marker 24-C11 sul test;
  2. `CLAUDE.md`: stack con la variante `modern`; nella checklist della Configurazione SDD,
     `usage/cli.md` e la regola per chi sposta una pagina (redirect e
     `published_urls.txt`);
  3. `specs/prd.md`: in RNF-006 la parte dell'ADR 0010 è realizzata, con una riga nella storia;
  4. `ROADMAP.md`: la sezione "Docs site" dice che il passaggio a `modern` è fatto, e che resta
     da controllare il sito pubblicato dopo il deploy;
  5. commit `docs: chiusura della spec 24, documenti e PRD sul sito modern (24-T06)`.

La sezione M48 di `PROGRESS.md` la scrive `/sddpa:verifica`. Il controllo del sito pubblicato si
fa dopo il merge e il deploy, prima di rilasciare la 0.22.3.

## Copertura dei criteri

| Criterio | Task |
|---|---|
| 24-C01 | T03 |
| 24-C02 | T02 |
| 24-C03 | T01, T02 |
| 24-C04 | T02 |
| 24-C05 | T01 |
| 24-C06 | T02 |
| 24-C07 | T02 |
| 24-C08 | T03 |
| 24-C09 | T02 |
| 24-C10 | T04 |
| 24-C11 | T06 |
