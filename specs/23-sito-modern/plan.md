# Piano 23 – Sito con la variante `modern` e pagine in sezioni

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Il cambiamento sta nella configurazione e nei file di `docs/`: `scripts/docs_site.py` non si
tocca. `mkdocs.yml` passa a `modern`, perde le tre opzioni di navigazione, prende le sezioni
nuove con i titoli italiani e la mappa dei redirect. Le 8 pagine e le loro traduzioni si spostano
con `git mv` nelle cartelle `getting-started/`, `usage/` e `development/`, e i link relativi si
correggono. Il README passa agli indirizzi del sito. I test della spec 22 che fissano il sito di
oggi si aggiornano, e l'elenco degli indirizzi pubblicati diventa una regola permanente.

Il prototipo del 2026-12-16, su una copia del repository con la struttura definitiva, ha
confermato che:

- il comando unico finisce con codice 0, con 80 file HTML: 62 pagine, 2 pagine `404.html` e 16
  redirect;
- la build italiana eredita i redirect da `mkdocs.yml` senza modifiche allo script, e i vecchi
  indirizzi sotto `/it/` portano alle pagine italiane;
- gli override di `overrides/` valgono sulle pagine spostate;
- le funzioni di lettura del menu in `tests/unit/test_docs_site.py` funzionano con `modern` e con
  le sezioni richiudibili.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `mkdocs.yml` | modificato | `theme.variant: modern`, con il commento aggiornato. Via `navigation.tabs`, `navigation.sections` e `navigation.expand`; resta `content.code.copy`. Plugin `redirects` con `redirect_maps` (8 voci, percorso vecchio → nuovo del file). `nav` con le sezioni della spec. In `extra.i18n.it.nav` i titoli `Getting started`, `Usage` e `Development`. |
| `docs/getting-started/` | nuova cartella | `quickstart`, `configuration`, `authentication`, ciascuna `.md` e `.it.md`, spostate da `docs/`. |
| `docs/usage/` | nuova cartella | `cli`, `urls`, `logging`, come sopra. |
| `docs/development/` | nuova cartella | `development-workflow`, `testing`, come sopra. |
| `docs/index*.md`, `docs/guides/*`, `docs/examples/*`, `docs/api/*` e le pagine spostate | modificati | Solo i link relativi verso o da una pagina spostata. In `development-workflow` anche il percorso `docs/cli.md` citato nel testo. |
| `README.md` | modificato | I 15 link a `blob/main/docs/…` diventano `https://simodalla.github.io/pynteracta/…/`, con l'ancora dove c'è. L'etichetta `docs/configuration.md` diventa il nome della pagina. |
| `tests/fixtures/docs_site/published_urls.txt` | rinominato da `mkdocs_urls.txt` e ampliato | Tutti gli indirizzi mai pubblicati: i 63 di oggi più i 16 nuovi. Non se ne tolgono mai. |
| `tests/fixtures/docs_site/nav_en.txt`, `nav_it.txt` | nuovo il primo, il secondo rinominato da `mkdocs_nav_it.txt` | I 37 titoli del menu nelle due lingue, nell'ordine della spec. |
| `tests/unit/test_docs_site.py` | modificato | Test dei criteri 23 e aggiornamento di quelli di 22-C01, 22-C02, 22-C05 e 22-C14. I mini-siti usano `modern`. |
| `tests/unit/test_docs_snippets.py` | modificato | Solo i percorsi delle pagine spostate, anche nei messaggi. Le frasi cercate non cambiano. |
| `CONTRIBUTING.md`, `WORKFLOW.md`, `tests/integration/.env.example` | modificati | Il percorso delle pagine spostate. |
| `CLAUDE.md` | modificato (chiusura) | Stack: variante `modern` con ADR 0010 realizzato. Configurazione SDD: `usage/cli.md` nella voce della checklist, e la regola sui redirect per chi sposta una pagina. |
| `specs/prd.md` | modificato (chiusura) | RNF-006: la parte di ADR 0010 è realizzata, più una riga nella storia. |
| `ROADMAP.md`, `PROGRESS.md` | modificati | Riga ⏳ 0.22.2 (M47) all'apertura; sezione M47 alla verifica. |

`scripts/docs_site.py`, `overrides/`, i workflow, l'hook di pre-commit, `pyproject.toml` e
`src/` non cambiano.

## Modello dati e migrazioni

Nessuna modifica ai dati. La mappa dei redirect:

```yaml
- redirects:
    redirect_maps:
      quickstart.md: getting-started/quickstart.md
      configuration.md: getting-started/configuration.md
      authentication.md: getting-started/authentication.md
      cli.md: usage/cli.md
      urls.md: usage/urls.md
      logging.md: usage/logging.md
      development-workflow.md: development/development-workflow.md
      testing.md: development/testing.md
```

## Flussi

```
GET /pynteracta/it/cli/#exit-codes
  → site/it/cli/index.html, la pagina di redirect scritta dalla build italiana
      script: location.href = "../usage/cli/" + ancora   (senza JavaScript: meta refresh, senza ancora)
  → /pynteracta/it/usage/cli/#exit-codes
```

Il comando unico resta quello della spec 22. Un redirect verso un file inesistente produce un
avviso di Zensical, che `--strict` trasforma in errore: in prova falliscono tutte e due le build.

## Interfaccia

- Menu, sezioni e URL come nella tabella della spec.
- Le sezioni sono caselle `md-nav__toggle` con etichetta del tema. Quella della pagina corrente
  nasce selezionata (`checked`), senza JavaScript.
- L'accessibilità del menu è quella del tema: le etichette hanno `tabindex="0"`. La prova da
  tastiera è manuale, come dice la spec.

## Configurazione

Nessuna variabile d'ambiente e nessuna dipendenza nuova: i redirect li gestisce Zensical, senza
il pacchetto `mkdocs-redirects`.

## Sicurezza e dati personali

Nessuna credenziale, nessun dato personale e nessun log. Il testo pubblicato è quello di oggi. I
redirect portano solo a percorsi relativi dello stesso sito, scritti nel repository. Le soglie
restano uguali: build `--strict`, confronto delle lingue e copertura non si allentano.

## Test di caratterizzazione

Nessuno nuovo: i test della spec 22 fissano già pagine, titoli del menu, ancore, selettore e
lingua del sito di oggi. Il loro elenco di indirizzi diventa la parte iniziale di
`published_urls.txt`, così il sito nuovo è confrontato con quello pubblicato.

## Strategia di test

I test stanno in `tests/unit/test_docs_site.py` e usano la build di sessione del sito del
repository (`built_repo_site`), salvo dove indicato. Una funzione di supporto `is_redirect()`
riconosce le pagine di redirect dal `meta http-equiv="refresh"`, e `redirect_target()` ne
ricava la destinazione.

| Criterio | Test previsto | Tipo |
|---|---|---|
| 23-C01 | Lettura di `mkdocs.yml`: `variant == "modern"` e nessuna delle tre opzioni di navigazione. Aggiorna il test di 22-C14. | unitario |
| 23-C02 | Le pagine HTML costruite sono esattamente quelle di `published_urls.txt` più `it/404.html`, e i redirect sono esattamente i 16 vecchi indirizzi. Aggiorna il test di 22-C01. | unitario (build reale) |
| 23-C03 | Nessun indirizzo di `published_urls.txt` manca dal sito. Una funzione `missing_urls()` ne dà l'elenco, e un secondo test su una cartella in `tmp_path` con un indirizzo in meno dimostra che lo nomina. | unitario (build reale) + unitario |
| 23-C04 | Per ogni redirect, la destinazione risolta è il nuovo indirizzo della stessa pagina nella stessa lingua, esiste e non è un redirect; lo script della pagina aggiunge `window.location.hash` alla destinazione. | unitario (build reale) |
| 23-C05 | Mini-sito con `redirect_maps` verso un file inesistente: `main(["build"])` ritorna 1. Lo stesso mini-sito con la destinazione giusta ritorna 0. | unitario (build reale, mini-sito) |
| 23-C06 | Le due `sitemap.xml` e i due `search.json` non contengono nessuno dei vecchi indirizzi e contengono gli 8 nuovi. | unitario (build reale) |
| 23-C07 | I titoli del menu di `index.html` e di `it/index.html` sono quelli di `nav_en.txt` e `nav_it.txt`. Aggiorna il test di 22-C02. | unitario (build reale) |
| 23-C08 | In una pagina di ogni sezione, nelle due lingue, una sola casella di sezione è `checked` ed è quella della sezione; nella home nessuna. | unitario (build reale) |
| 23-C09 | Il test parametrico di 22-C05 passa a `usage/cli/` e aggiunge una pagina di `getting-started/` e una di `development/`; la pagina gemella non è un redirect. | unitario (build reale) |
| 23-C10 | Nessun `blob/main/docs/` nel README. Ogni link a `https://simodalla.github.io/pynteracta/…` corrisponde a una pagina costruita che non è un redirect, e l'ancora, se c'è, è un `id` della pagina. | unitario (build reale) |
| 23-C11 | `test_repository_site_builds`, con anche questo marker. | unitario (build reale) |

Altri adattamenti: il controllo di lingua e descrizione italiane (22-C02) salta i redirect, che
Zensical scrive con `lang="en"`; il test di 22-C02 sul testo legge `it/usage/cli/`.

Ogni test nuovo si scrive prima della modifica e si vede fallire sul sito di oggi. Per 23-C03 e
23-C10, che difendono anche il futuro, si prova a mano che falliscano togliendo un redirect e
sbagliando un link.

La copertura misurata è quella di `src/pynteracta`, che la spec non tocca: resta invariata.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Redirect con la voce `redirects` di `mkdocs.yml`, gestita da Zensical | Pagine HTML scritte da `docs_site.py`; pagine Markdown di rimando | Nessun codice né dipendenza, vale per le due build, conserva l'ancora e blocca le destinazioni inesistenti. |
| Un solo elenco `published_urls.txt`, confrontato per uguaglianza con il sito | Elenco dei 63 indirizzi della 0.22.1, senza le pagine nuove | Una pagina nuova deve entrare nell'elenco per far passare i test, quindi anche un suo spostamento futuro senza redirect viene bloccato. |
| Spostamento, link, navigazione e redirect in un solo task | Un task per sezione | Con `--strict` gli stati intermedi sono rossi: un link o una voce del menu al percorso vecchio blocca la build. |
| `git mv` per i file | Copia e cancellazione | Git segue la storia delle pagine. |
| Link del README controllati sul sito costruito | Controllo dei link in rete | Il test resta senza rete e vede gli indirizzi prima della pubblicazione. |

## Rischi

- **Il README punta ai nuovi indirizzi prima che siano pubblicati.** Su GitHub i link sono rotti
  tra il merge e la fine del deploy di `docs.yml`. Su PyPI non succede, se il rilascio viene dopo
  il deploy: lo dice la sezione M47 di `PROGRESS.md`.
- **I link a `docs/*.md` nelle pagine PyPI già pubblicate si rompono al merge**, e quella della
  0.22.1 è l'ultima fino al rilascio. Conviene rilasciare la 0.22.2 subito dopo il merge.
- **Il supporto ai redirect di Zensical può cambiare** con una minore nuova. La minore è bloccata
  (ADR 0009, decisione 5), e 23-C04 e 23-C05 se ne accorgono.
- **23-C08 dipende dalle classi del tema** (`md-nav__toggle`, `checked`), come i test del menu
  della spec 22: un cambio del tema fa fallire il test, non passa inosservato.
- **Un altro branch che modifica le 8 pagine va in conflitto.** Git riconosce gli spostamenti; lo
  si controlla al momento del merge.
