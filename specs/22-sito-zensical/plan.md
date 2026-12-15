# Piano 22 – Sito della documentazione con Zensical

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Uno script nuovo, `scripts/docs_site.py`, fa tutto il lavoro del sito. Ha tre comandi.

- **`check`** confronta le lingue senza costruire il sito. Legge le pagine con Python-Markdown,
  la libreria e le estensioni di `mkdocs.yml` che usa anche Zensical. Ne ricava titoli, blocchi
  di codice e link, e controlla i titoli italiani della navigazione.
- **`build`**, il comando unico, lancia `check` e poi le due build:
  - la build inglese è `zensical build --strict` su `mkdocs.yml`;
  - la build italiana gira in una cartella temporanea, con le pagine assemblate e una
    configurazione ricavata da `mkdocs.yml`. Il risultato è copiato in `site/it/`, e i percorsi
    degli errori sono riscritti verso il file sorgente.
- **`serve`** lancia `build` e serve `site/` su `127.0.0.1`.

`mkdocs.yml` perde il plugin `i18n`. In cambio ottiene:

- la variante `classic` e `custom_dir: overrides`;
- l'esclusione dei file `*.it.md`;
- `extra.alternate`;
- una sezione `extra.i18n.it` con la descrizione italiana e la tabella completa dei titoli.

Due template in `overrides/` portano il selettore di lingua e i tag `hreflang` sulla pagina
gemella. Le 16 pagine italiane con un titolo di livello 1 prendono l'ancora inglese. CI,
pubblicazione, pre-commit, dipendenze e documenti passano al comando unico.

Il prototipo del 2026-12-15 su una copia del repository ha confermato tre cose:

- le due build escono con codice 0;
- il sito italiano costruito in cartella temporanea, con il percorso assoluto di `src` per
  mkdocstrings, funziona;
- il confronto con Python-Markdown trova uguali i link e i blocchi di codice delle 17 coppie di
  pagine, e uguali i titoli tranne quello di livello 1.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `scripts/docs_site.py` | nuovo | Comandi `check`, `build` e `serve` (argparse). Funzioni pure per il confronto (`page_outline()`, `compare_pages()`, `check_nav_titles()`, `find_orphans()`), l'assemblaggio italiano (`assemble_italian()`, `italian_config()`), le build (`run_build()`), la riscrittura dei percorsi (`rewrite_paths()`) e l'anteprima (`serve()`). Ogni funzione riceve la radice del progetto, così i test lavorano su copie in `tmp_path`. Messaggi in inglese, commenti e docstring in italiano. |
| `tests/unit/test_docs_site.py` | nuovo | Test dei criteri: caricano lo script come `test_generate_models.py` e lavorano su mini-siti e sulla copia del sito del repository. |
| `tests/fixtures/docs_site/mkdocs_urls.txt` | nuovo | Caratterizzazione: l'elenco delle pagine prodotte oggi da MkDocs (radice e `it/`). |
| `tests/fixtures/docs_site/mkdocs_nav_it.txt` | nuovo | Caratterizzazione: i titoli del menu italiano prodotti oggi da MkDocs. |
| `mkdocs.yml` | modificato | Senza `i18n`. Con `theme.variant: classic`, `theme.custom_dir: overrides`, `exclude_docs: "*.it.md"`, `extra.alternate` (nome, lingua, link relativo e URL assoluto di ogni lingua) ed `extra.i18n.it` (`site_description` e `nav`, con tutti i 34 titoli, anche quelli uguali). Il commento sul sito bilingue rimanda allo script. |
| `overrides/partials/alternate.html` | nuovo | Selettore di lingua: il link è `alt.link ~ page.url`, relativo, così funziona anche con `serve` in locale. |
| `overrides/main.html` | nuovo | Estende `base.html` e ridefinisce il blocco `site_meta`, copiato da Zensical 0.1.6. Cambia solo i `<link rel="alternate" hreflang>`, che diventano `alt.url ~ page.url`, assoluti. |
| `docs/*.it.md`, `docs/*/*.it.md` | modificati | `{ #id }` con l'ancora inglese sul titolo di livello 1 delle 16 pagine che non l'hanno. |
| `pyproject.toml`, `uv.lock` | modificati | Tolti `mkdocs-material` e `mkdocs-static-i18n`, `zensical~=0.1.6` al posto di `>=0.1.6`, `mkdocstrings[python]` invariato. |
| `.pre-commit-config.yaml` | modificato | Hook `repo: local` `docs-languages`: `uv run python scripts/docs_site.py check`, `language: system`, `pass_filenames: false`, `files: ^(docs/.*\.md\|mkdocs\.yml)$`. |
| `.github/workflows/ci.yml`, `.github/workflows/docs.yml` | modificati | `uv run python scripts/docs_site.py build` al posto di `uv run mkdocs build --strict`; il caricamento di `site/` resta. |
| `README.md` | modificato | Anteprima in locale: `uv run python scripts/docs_site.py serve` per le due lingue, `uv run zensical serve` per l'inglese con ricarica automatica. |
| `CONTRIBUTING.md`, `WORKFLOW.md` | modificati | Il comando del sito. |
| `docs/development-workflow.md` e `.it.md` | modificati solo se citano il comando | Oggi non lo citano: si controlla e, se resta così, non si toccano. |
| `CLAUDE.md` | modificato | Stack: Zensical al posto di `mkdocs-material`. Configurazione SDD: il controllo di verifica e la voce della checklist sulle pagine di `docs/` passano al comando unico. |
| `specs/prd.md` | modificato | RNF-006: il passaggio è realizzato dalla spec 22, più una riga nella storia. |
| `ROADMAP.md`, `PROGRESS.md` | modificati | Riga ⏳ 0.22.1 (M46) all'apertura e rimando alla spec nella sezione "Docs site". Sezione M46 alla verifica. |

## Modello dati e migrazioni

Nessuna modifica: non ci sono dati, solo la configurazione del sito.

La tabella dei titoli italiani passa da `plugins.i18n.languages[it].nav_translations` a
`extra.i18n.it.nav`, con le stesse 20 voci di oggi più le 14 che oggi mancano, scritte con il
testo inglese: in tutto 34 titoli, quanti ne ha la navigazione (31 pagine e 3 sezioni).

## Flussi

```
docs_site.py build [--root .]
  1. check(root) → elenco di problemi (lista vuota se tutto va bene)
       - find_orphans: .it.md senza la pagina .md            → "orphan translation: docs/x.it.md"
       - check_nav_titles: voci del nav senza extra.i18n.it.nav → "missing Italian nav title: X"
       - per ogni coppia (x.md, x.it.md): compare_pages(page_outline(en), page_outline(it))
           page_outline = Markdown(estensioni di mkdocs.yml).convert(testo)
                          → titoli [(livello, id)] da md.toc_tokens
                          → blocchi di codice [linguaggio] dai <div class="language-… highlight">
                          → link Counter(href) dagli <a>, esclusi i permalink class="headerlink"
           primo titolo diverso / blocchi diversi / href con conteggio diverso → un problema per pagina
  2. run_build(root/mkdocs.yml) → zensical build --strict, output passato così com'è; esito
  3. build italiana:
       tmp = TemporaryDirectory()
       assemble_italian(root/docs → tmp/docs): per ogni x.md copia x.it.md se c'è, altrimenti x.md;
           ritorna la mappa "percorso assemblato → percorso sorgente"
       italian_config(mkdocs.yml) → tmp/mkdocs.yml:
           site_url + "it/", theme.language "it", site_description da extra.i18n.it,
           titoli del nav da extra.i18n.it.nav, exclude_docs tolto, extra.i18n tolto,
           extra.alternate con i link relativi capovolti ("../" inglese, "" italiano),
           custom_dir e paths di mkdocstrings resi assoluti, docs_dir "docs", site_dir "site"
       run_build(tmp/mkdocs.yml), output filtrato riga per riga da rewrite_paths(mappa):
           "[ cli.md:58:10 ]" → "[ docs/cli.it.md:58:10 ]"
       se la build produce tmp/site: rimpiazza root/site/it con una copia
  4. stampa il riepilogo (problemi del check, esito delle due build); exit 0 solo se tutto è ok

docs_site.py check  → solo il passo 1 (usato dall'hook di pre-commit)
docs_site.py serve [--port 8000] → build; poi ThreadingHTTPServer(127.0.0.1, port) su site/
```

Gli errori non interrompono la sequenza: i passi 2 e 3 girano anche se il passo 1 ha trovato
problemi, e il passo 3 anche se il passo 2 è fallito. Zensical assente (`FileNotFoundError`)
diventa un problema riportato, con exit 1.

## Interfaccia

- `uv run python scripts/docs_site.py build` è il comando unico. Senza argomenti vale `build`.
- `uv run python scripts/docs_site.py check` fa solo il confronto delle lingue.
- `uv run python scripts/docs_site.py serve [--port N]` ricostruisce e poi serve il sito su
  `http://127.0.0.1:N/`, con 8000 di default.
- Messaggi in inglese su stderr, un problema per riga, con il percorso `docs/…` all'inizio; alla
  fine una riga di riepilogo, per esempio
  `docs site: 2 language issues, English build ok, Italian build failed`.
- Il sito pubblicato ha gli stessi URL e lo stesso aspetto. Nelle pagine italiane i titoli di
  livello 1 cambiano ancora (decisione della spec).
- Accessibilità: tema e selettore sono quelli di oggi, e il selettore mantiene `hreflang` e
  l'`aria-label` del tema.

## Configurazione

Nessuna variabile d'ambiente. La porta dell'anteprima è un argomento (`--port`, 8000 di default).

## Sicurezza e dati personali

- Nessuna credenziale né dato personale passa dallo script, che non scrive log. I file nuovi non
  contengono segreti, come vuole la regola sui segreti fuori dal repository.
- L'anteprima ascolta solo su `127.0.0.1`.
- Il sito pubblico non cambia contenuto.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| Build MkDocs di oggi (`mkdocs.yml` con `i18n`) | Elenco delle pagine pubblicate alla radice e sotto `it/` | Prima di toccare `mkdocs.yml` si costruisce il sito con MkDocs e si salva l'elenco ordinato dei `*.html` in `tests/fixtures/docs_site/mkdocs_urls.txt`. Il test di 22-C01 lo confronta con la build Zensical, ammettendo solo `it/404.html` in più. |
| Menu italiano di oggi (`nav_translations` più i titoli non tradotti) | Titoli del menu italiano, in ordine | Dalla stessa build si salvano in `tests/fixtures/docs_site/mkdocs_nav_it.txt` i titoli del menu di `site/it/index.html`. Il test di 22-C02 confronta il menu della build Zensical. |

I workflow, `pyproject.toml` e l'hook non hanno comportamento da fissare oltre ai controlli
statici di 22-C13, 22-C14 e 22-C15.

## Strategia di test

Tutti i test stanno in `tests/unit/test_docs_site.py`, nella suite unitaria, con il marker
`# criterio: 22-Cxx`. Una fixture di sessione copia `docs/`, `overrides/`, `src/` e `mkdocs.yml`
in una cartella temporanea e ci lancia `build` una volta sola, in circa 10 secondi. I test dei
casi d'errore usano invece mini-siti in `tmp_path`, con due o tre pagine e senza mkdocstrings.

| Criterio | Test previsto | Tipo |
|---|---|---|
| 22-C01 | Sulla copia del sito: l'elenco dei `*.html` sotto `site/` è uguale alla fixture di caratterizzazione più `it/404.html`. Nessun percorso, né `sitemap.xml` né `search.json` del sito inglese, contiene `.it/`. | unitario (build reale) |
| 22-C02 | Sulla copia: ogni pagina di `site/it/` ha `lang="it"` e il meta `description` italiano, e il menu ha i titoli di `mkdocs_nav_it.txt`. `site/it/cli/index.html` contiene una frase di `cli.it.md`, e `site/it/api/users/index.html` il testo inglese. | unitario (build reale) |
| 22-C03 | Sulla copia: per ogni coppia di pagine, gli `id` dei titoli `h1`–`h6` di `site/it/x/` sono uguali, nello stesso ordine, a quelli di `site/x/`. | unitario (build reale) |
| 22-C04 | Sulla copia: ogni link verso una pagina `api/` in una pagina di `site/it/` resta sotto `it/`, e nessuna pagina contiene la marca dei riferimenti non risolti di autorefs, nelle due lingue. | unitario (build reale) |
| 22-C05 | Sulla copia: in `site/cli/index.html` il link italiano del selettore porta a `it/cli/` e l'`hreflang="it"` dell'head a `https://simodalla.github.io/pynteracta/it/cli/`; il contrario in `site/it/cli/index.html`. Si controlla anche la home. | unitario (build reale) |
| 22-C06 | Su un mini-sito con un link a una pagina inesistente e uno a un'ancora inesistente in una pagina inglese, `main(["build"])` ritorna 1 e l'output nomina la pagina. | unitario (build reale, mini-sito) |
| 22-C07 | Su un mini-sito con un'ancora rotta solo in `pagina.it.md`, `main(["build"])` ritorna 1 e l'output contiene `docs/pagina.it.md:<riga>`. In più, un test di `rewrite_paths()` sulla riga con i codici di colore registrata dal prototipo. | unitario |
| 22-C08 | `compare_pages()` e `main(["check"])` su coppie in `tmp_path`: un titolo mancante, uno con livello diverso, uno con ancora diversa e due scambiati portano a exit 1, con la pagina e il primo titolo diverso; una coppia uguale porta a exit 0. | unitario |
| 22-C09 | Blocco in meno, linguaggio diverso (`bash` → `python`) e ordine scambiato portano a exit 1 con la pagina; lo stesso blocco con un commento tradotto porta a exit 0. | unitario |
| 22-C10 | Un link esterno diverso, un indirizzo ripetuto una volta in meno e un link interno diverso portano a exit 1, con la pagina e l'indirizzo; gli stessi link in un altro ordine portano a exit 0. | unitario |
| 22-C11 | Un `.it.md` senza `.md` porta a exit 1 e lo nomina. Una pagina inglese senza traduzione porta a exit 0 del `check`, e sul mini-sito costruito `site/it/<pagina>/` ha il testo inglese. | unitario |
| 22-C12 | `check_nav_titles()`: una voce del nav senza titolo in `extra.i18n.it.nav` porta a exit 1 e la nomina; una voce con il titolo uguale all'inglese porta a exit 0. | unitario |
| 22-C13 | `.pre-commit-config.yaml` ha l'hook locale `docs-languages` con `entry` sul comando `check`, `pass_filenames: false`, e un `files` che corrisponde a `docs/cli.it.md` e a `mkdocs.yml` ma non a `src/x.py`. Che il comando fallisca sulle divergenze lo dimostrano 22-C08–C12. Il commit bloccato davvero si dimostra con `pre-commit run --all-files` alla verifica (vedi Rischi). | unitario |
| 22-C14 | Lettura di `pyproject.toml` (gruppo dev) e di `mkdocs.yml`: nessun `mkdocs-material` né `mkdocs-static-i18n`, `zensical~=0.1.6` presente, nessun plugin `i18n`, `theme.variant == "classic"`. | unitario |
| 22-C15 | Lettura di `ci.yml` (job `docs`) e di `docs.yml`: uno step ha `run` uguale al comando unico, nessuno step contiene `mkdocs build`, e `upload-pages-artifact` ha `path: site/`. | unitario |
| 22-C16 | `serve()` su un mini-sito, con porta 0 in un thread: una GET a `/` e una a `/it/` rispondono 200 con la home della lingua; poi il server si ferma. | unitario (build reale, mini-sito) |
| 22-C17 | La fixture di sessione verifica che `main(["build", "--root", copia])` sulla copia della documentazione del repository ritorni 0. La stessa cosa la mostrano il job `docs` della CI e il controllo di verifica. | unitario (build reale) |

La copertura misurata del progetto è quella di `src/pynteracta` (`[tool.coverage.run]`), e lo
script non vi entra, come `generate_models.py`. Copertura totale e file toccati della linea di
partenza restano invariati, perché la spec non tocca `src/`.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Confronto con Python-Markdown e le estensioni di `mkdocs.yml` (ancore da `toc_tokens`, blocchi e link dall'HTML prodotto) | Regex sul Markdown; confronto dell'HTML costruito | Gli id dei titoli sono calcolati dalla stessa libreria e con le stesse estensioni di Zensical, che rende con Python-Markdown: un `{ #id }` o uno slug sono valutati come nella build. Non serve la build, quindi l'hook resta veloce. |
| `markdown`, `pymdown-extensions` e `pyyaml` usati come dipendenze di Zensical, senza dichiararle | Dichiararle nel gruppo dev | Devono essere proprio le versioni che usa la build: il lock le prende da Zensical. Le dichiaro se un giorno Zensical smette di portarle (vedi Rischi). |
| Build italiana in una cartella temporanea, poi copiata in `site/it/` (decisa con il maintainer) | Cartella nascosta nel repository | Nessun file generato nel repository. Zensical vuole le pagine e il sito dentro la cartella della configurazione, cosa che la cartella temporanea rispetta. |
| Titoli e descrizione italiani in `extra.i18n.it` di `mkdocs.yml` | Un file a parte; chiavi in cima al file | `mkdocs.yml` resta l'unica fonte (ADR 0009). `extra` è libero per Zensical: il prototipo lo ha costruito senza avvisi. |
| `extra.alternate` con un link relativo per il selettore e un URL assoluto per `hreflang` | Solo link assoluti | Con il link relativo il selettore funziona anche con `serve` in locale. Gli `hreflang` vogliono URL assoluti per i motori di ricerca. |
| Override del blocco `site_meta` in `overrides/main.html` | Copiare tutto `base.html` | Il blocco è l'unica parte da cambiare, e il resto del tema segue le correzioni di Zensical. |
| Test delle build reali nella suite unitaria, con una sola build del sito per sessione (decisa con il maintainer) | Marker `docs` a parte | Nessun controllo nuovo nella Configurazione SDD; il costo è di circa 10–15 secondi. |
| Hook di pre-commit `repo: local` con `uv run` (deciso con il maintainer) | Hook Python isolato | Usa le stesse versioni del lock della build. |
| Percorsi riscritti solo nell'output della build italiana; colori lasciati | Togliere i colori; riscrivere anche la build inglese | La build inglese riporta già il file giusto (`urls.md`). Togliere i colori significherebbe filtrare l'output, e la spec lo esclude. |
| `serve` con `http.server` della libreria standard, dopo una `build` completa | `zensical serve` sulla cartella italiana | `zensical serve` vede una sola lingua. `http.server` non porta dipendenze nuove. |

## Rischi

- **Il blocco `site_meta` è copiato da Zensical 0.1.6** e una minore nuova può cambiarlo. La
  minore è bloccata (ADR 0009, decisione 5), e un commento in `overrides/main.html` dice da quale
  versione è stato copiato. 22-C05 si accorge se l'override smette di applicarsi.
- **Il formato dei percorsi negli errori di Zensical** (`[ cli.md:58:10 ]`) può cambiare. Il test
  di 22-C07 sul mini-sito fallisce se la riscrittura non trova più il percorso.
- **Il confronto e la build potrebbero analizzare le pagine in modo diverso.** Lo si evita usando
  la stessa libreria con le stesse estensioni, prese da `mkdocs.yml`. 22-C03, controllato sul sito
  costruito, fa da rete di sicurezza.
- **Le dipendenze di Zensical potrebbero cambiare** (`markdown`, `pymdown-extensions`, `pyyaml`):
  l'import fallirebbe in modo evidente nel `check`, e a quel punto le si dichiara.
- **I test diventano più lenti**, di circa 10–15 secondi per la build del sito, una volta per
  sessione. I mini-siti costano meno di un secondo ciascuno.
- **22-C13 dimostra in automatico solo la configurazione dell'hook e il comando**, non il commit
  bloccato. La verifica lo prova a mano: modifica di una pagina italiana, poi `pre-commit run`.
- **Il prossimo deploy cambia l'ancora del titolo di 16 pagine italiane.** Nessun link del sito
  vi punta, controllato il 2026-12-15.
