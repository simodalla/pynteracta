# 22 – Sito della documentazione con Zensical

Stato: approvata
Branch: `m46_sito_zensical`
Requisiti del PRD: RNF-006
Dipende da: [ADR 0009](../adr/0009-sito-della-documentazione-con-zensical.md) (accettato), che
decide il passaggio; nessuna spec. Versione 0.22.1 (M46), senza cambiamenti visibili per chi
usa il pacchetto.

## Scopo

Il sito pubblico della documentazione è costruito da Zensical invece che da Material for MkDocs,
che arriva a fine vita il 2027-05-05. Chi legge il sito trova le stesse pagine agli stessi URL,
in inglese alla radice e in italiano sotto `/it/`. Chi scrive la documentazione ha un solo
comando che costruisce le due lingue, blocca link e ancore rotti e blocca le pagine italiane che
divergono da quelle inglesi.

## Comportamento attuale

- `uv run mkdocs build --strict` costruisce il sito con il tema Material e il plugin
  `mkdocs-static-i18n`. Lo stesso comando gira nel job `docs` di `ci.yml`, in `docs.yml` (che
  pubblica `site/` su GitHub Pages) e nel controllo di verifica della Configurazione SDD.
- Ci sono 31 pagine inglesi alla radice e le stesse 31 sotto `/it/`. Le 17 pagine con un file
  `pagina.it.md` sono in italiano; le altre, cioè le 14 pagine del riferimento API, compaiono in
  `/it/` con il testo inglese.
- I titoli italiani tengono l'ancora inglese con `{ #id }`. I titoli della navigazione sono
  tradotti in `nav_translations`; le 14 voci che non vi compaiono (Home e le pagine API)
  restano in inglese nel menu italiano.
- Nelle pagine italiane i riferimenti del riferimento API puntano alla copia italiana
  (`resolve_closest`).
- Un link o un'ancora rotti fanno fallire la build (`--strict`, `validation.anchors: warn`).
- Il selettore di lingua del plugin porta alla stessa pagina nell'altra lingua.
- Nessun controllo confronta le pagine italiane con quelle inglesi: si confrontano a mano.
- Il README indica `uv run mkdocs serve` per vedere il sito in locale. `pyproject.toml` dichiara
  `mkdocs-material`, `mkdocs-static-i18n` e, dalla valutazione dell'ADR 0009,
  `zensical>=0.1.6`.

## Comportamento

**Chi legge il sito** non vede differenze. Restano uguali:

- gli URL di tutte le pagine;
- le ancore, i titoli e il testo;
- i blocchi di codice, le admonition e le tab;
- il riferimento API e i suoi rimandi;
- la ricerca e l'aspetto, con la variante `classic` e la palette indigo.

Unica eccezione: il titolo della pagina (livello 1) delle 16 pagine italiane che oggi ha
un'ancora italiana (per esempio `#riferimento-della-cli`) prende l'ancora inglese con `{ #id }`
(`#cli-reference`), come gli altri titoli. Così il confronto dei titoli vale per tutti i livelli,
senza eccezioni.

Il selettore di lingua continua a portare alla stessa pagina nell'altra lingua. I tag
`<link rel="alternate" hreflang>` dell'head, che leggono solo i motori di ricerca, puntano anche
loro alla stessa pagina nell'altra lingua.

**Chi scrive la documentazione** usa un solo comando, uno script del progetto, che in ordine:

1. confronta ogni pagina italiana con la sua pagina inglese e controlla i titoli italiani della
   navigazione;
2. costruisce il sito inglese con `--strict`;
3. costruisce il sito italiano con `--strict`, dentro `/it/` del sito inglese;
4. finisce con codice 0 solo se tutto è passato; altrimenti con codice diverso da 0 e con i
   problemi elencati.

Lo script continua anche dopo un problema: il confronto e le due build riportano ciascuno i
propri problemi in una sola esecuzione.

Il confronto delle lingue considera divergente una pagina italiana quando:

- i titoli non coincidono con quelli inglesi per livello e ancora, nello stesso ordine;
- i blocchi di codice non coincidono per numero, ordine e linguaggio dichiarato; il contenuto
  dei blocchi può differire, per esempio nei commenti tradotti;
- gli indirizzi dei link non sono gli stessi della pagina inglese, ciascuno lo stesso numero di
  volte, anche quelli verso altri siti; l'ordine può cambiare.

Il confronto blocca anche:

- un file `.it.md` senza la pagina inglese corrispondente;
- una voce della navigazione senza il titolo italiano.

La tabella dei titoli italiani elenca ogni voce, anche quelle che restano uguali in italiano.
Una pagina inglese senza traduzione è ammessa: in `/it/` compare con il testo inglese, come oggi.

Un errore trovato dalla build italiana è riportato con il percorso del file sorgente (per
esempio `docs/cli.it.md`, o `docs/api/users.md` per una pagina non tradotta) e con la riga.
L'output di Zensical non è filtrato per il resto, compreso il traceback che segue l'interruzione
per `--strict`.

I messaggi dello script sono in inglese, come quelli di `scripts/generate_models.py` e di
Zensical.

Il comando unico prende il posto di `uv run mkdocs build --strict`:

- nel job `docs` di `ci.yml`;
- in `docs.yml`, che pubblica il sito con le due lingue;
- nei controlli di verifica aggiuntivi della Configurazione SDD.

Il confronto delle lingue gira anche da solo, come hook locale di pre-commit, quando cambiano
pagine di `docs/` o `mkdocs.yml`.

Per l'anteprima in locale:

- lo script costruisce le due lingue e le serve su `127.0.0.1`, senza ricarica automatica;
- `zensical serve` resta disponibile per scrivere le pagine inglesi con la ricarica automatica.

Le dipendenze di sviluppo cambiano così:

- escono `mkdocs-material` e `mkdocs-static-i18n`;
- Zensical è bloccato alla minore (`zensical ~= 0.1.6`);
- mkdocstrings resta.

MkDocs resta installato come dipendenza di mkdocstrings, ma il progetto non lo dichiara e non
lo usa.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 22-C01 | Quando il comando unico costruisce il sito, `site/` contiene alla radice le stesse 31 pagine inglesi agli stessi URL della build MkDocs di oggi, e sotto `site/it/` le stesse 31 pagine (più `it/404.html`); né `site/` né la sitemap né l'indice di ricerca del sito inglese contengono pagine il cui URL finisce in `.it/`. | RNF-006 |
| 22-C02 | Quando il comando unico costruisce il sito, ogni pagina sotto `site/it/` ha `lang="it"` e la descrizione italiana di `mkdocs.yml`, e mostra nel menu i titoli della tabella italiana. Le 17 pagine con un `.it.md` hanno il testo del file italiano; una pagina senza traduzione ha il testo della pagina inglese. | RNF-006 |
| 22-C03 | Quando il comando unico costruisce il sito, gli id dei titoli di ogni pagina sotto `site/it/` sono gli stessi, nello stesso ordine, degli id della pagina inglese corrispondente. | RNF-006 |
| 22-C04 | Quando il comando unico costruisce il sito, ogni rimando a un oggetto del riferimento API in una pagina sotto `site/it/` punta a una pagina sotto `/it/`, e nessun rimando resta irrisolto, in tutte e due le lingue. | RNF-006 |
| 22-C05 | Quando il comando unico costruisce il sito, in ogni pagina il selettore di lingua e i tag `<link rel="alternate" hreflang>` puntano alla stessa pagina nell'altra lingua (per `cli/` → `it/cli/` e per `it/cli/` → `cli/`), e non alla home. | RNF-006 |
| 22-C06 | Quando una pagina inglese ha un link a una pagina inesistente o a un'ancora inesistente, il comando unico finisce con codice diverso da 0 e l'output nomina la pagina. | RNF-006 |
| 22-C07 | Quando una pagina italiana (`.it.md`) ha un link o un'ancora rotti che la pagina inglese non ha, il comando unico finisce con codice diverso da 0 e l'output nomina `docs/<pagina>.it.md` con la riga del problema. | RNF-006 |
| 22-C08 | Quando i titoli di una pagina italiana differiscono da quelli inglesi per numero, livello, ancora o ordine, il confronto delle lingue finisce con codice diverso da 0 e l'output nomina la pagina e il primo titolo diverso. | RNF-006 |
| 22-C09 | Quando i blocchi di codice di una pagina italiana differiscono da quelli inglesi per numero, ordine o linguaggio dichiarato, il confronto delle lingue finisce con codice diverso da 0 e nomina la pagina; quando differiscono solo nel contenuto (per esempio un commento tradotto), il confronto passa. | RNF-006 |
| 22-C10 | Quando gli indirizzi dei link di una pagina italiana differiscono da quelli inglesi, anche solo nel numero di volte che un indirizzo compare o in un link esterno, il confronto delle lingue finisce con codice diverso da 0 e nomina la pagina e l'indirizzo; quando cambia solo l'ordine dei link, il confronto passa. | RNF-006 |
| 22-C11 | Quando esiste un file `.it.md` senza la pagina inglese corrispondente, il confronto delle lingue finisce con codice diverso da 0 e nomina il file; quando una pagina inglese non ha la traduzione, il confronto passa e la pagina compare sotto `/it/` con il testo inglese. | RNF-006 |
| 22-C12 | Quando una voce della navigazione di `mkdocs.yml` non ha il titolo nella tabella italiana, il comando unico finisce con codice diverso da 0 e nomina la voce; una voce con un titolo italiano uguale a quello inglese passa. | RNF-006 |
| 22-C13 | Quando si committa una pagina di `docs/` che rende divergente una pagina italiana, l'hook di pre-commit del confronto delle lingue fallisce e il commit non avviene; senza divergenze l'hook passa. | RNF-006 |
| 22-C14 | `pyproject.toml` non dichiara `mkdocs-material` né `mkdocs-static-i18n` e dichiara `zensical ~= 0.1.6` nel gruppo dev; `mkdocs.yml` non ha il plugin `i18n` e ha `theme.variant: classic`. | RNF-006 |
| 22-C15 | Il job `docs` di `ci.yml` e il workflow `docs.yml` lanciano il comando unico al posto di `mkdocs build --strict`, e `docs.yml` pubblica `site/` (con dentro `it/`). | RNF-006 |
| 22-C16 | Quando si lancia il comando di anteprima dello script, il sito delle due lingue è costruito e servito su `127.0.0.1`: una richiesta a `/` e una a `/it/` rispondono con la home della lingua. | RNF-006 |
| 22-C17 | Sulla documentazione del repository alla chiusura della spec, il comando unico finisce con codice 0. | RNF-006 |

## Casi limite

- Pagina inglese nuova senza traduzione → ammessa, in `/it/` in inglese (22-C11).
- `.it.md` rimasto dopo aver rinominato o tolto la pagina inglese → bloccato (22-C11).
- Voce nuova della navigazione senza titolo italiano → bloccata (22-C12).
- Commento tradotto in un blocco di codice → ammesso (22-C09).
- Link con un'ancora che esiste in inglese ma non nella pagina italiana → bloccato due volte:
  dal confronto dei titoli (22-C08) e dalla build italiana (22-C07).
- Errore nel testo di una pagina API, che non ha traduzione → la build inglese lo segnala; se lo
  segnala anche la build italiana, il percorso riportato è quello della pagina inglese (22-C07).
- Più problemi in più pagine → riportati tutti nella stessa esecuzione (22-C06, 22-C07, 22-C08).
- Zensical non installato o di una minore diversa → il comando fallisce con l'errore di
  avvio; la minore è bloccata da `pyproject.toml` e `uv.lock` (22-C14).
- Cartella italiana assemblata rimasta da un'esecuzione precedente → rigenerata da capo a ogni
  esecuzione e ignorata da git, così una pagina tolta non sopravvive (22-C01, 22-C11).

## Dati personali e segreti

Non pertinente: il sito pubblica solo documentazione del repository, la build non legge
credenziali né dati personali e lo script non scrive log. Le regole non negoziabili sui segreti
fuori dal repository restano rispettate: nessun file nuovo contiene credenziali.

## Requisiti nuovi

Nessuno: RNF-006 è già precisato dall'ADR 0009.

## Fuori ambito

- Supporto multilingua nativo di Zensical: oggi non c'è. Quando ci sarà, una spec potrà togliere
  lo script senza un nuovo ADR, purché URL, ancore e controlli restino gli stessi (ADR 0009,
  decisione 6).
- Formato di configurazione nativo di Zensical (`zensical.toml`): `mkdocs.yml` resta la fonte.
- Variante `modern` del tema e cambi d'aspetto.
- Traduzione delle pagine del riferimento API.
- `scripts/` sotto ty e ruff `ANN`, che resta tra i rinvii della ROADMAP.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Blocchi di codice confrontati per numero, ordine e linguaggio dichiarato | Anche lo stesso numero di righe; contenuto identico | Oggi i commenti nei blocchi sono tradotti (50 blocchi su 173 differiscono). Il numero di righe sarebbe fragile senza catturare molto di più. |
| Titolo della pagina (livello 1) italiano con l'ancora inglese `{ #id }`, nelle 16 pagine che oggi non l'hanno | Escludere l'ancora del titolo di livello 1 dal confronto | Deciso con il piano (2026-12-15): il confronto non ha eccezioni; nessun link del sito punta oggi all'ancora del titolo di una pagina italiana. |
| Link confrontati come insieme di indirizzi con ripetizioni, esterni compresi, in ordine libero | Solo i link interni; stesso ordine | Oggi tutte le 17 coppie hanno gli stessi link. L'ordine dipende dalla sintassi della frase. |
| Pagina inglese senza traduzione ammessa; `.it.md` orfano bloccato | Traduzione obbligatoria fuori da `docs/api/`; solo un avviso | Mantiene il comportamento di oggi (`fallback_to_default`) e blocca solo l'errore certo. |
| Titolo della navigazione senza voce italiana bloccato; la tabella elenca ogni voce, anche quelle uguali | Titolo inglese ammesso in silenzio; sezione API esente | Ogni titolo inglese nel menu italiano è scritto apposta, senza eccezioni nel controllo. |
| Anteprima con un comando dello script per le due lingue, più `zensical serve` per l'inglese | Solo lo script; solo `zensical serve` | `zensical serve` non vede il sito italiano, ma ha la ricarica automatica. |
| Override anche dei tag `hreflang` dell'head, oltre al selettore | Lasciarli sulle due home | Il sito è pubblico: i motori di ricerca vedono la pagina gemella giusta. |
| Errori della build italiana riportati col percorso del file sorgente | Nome del file assemblato | Chi legge la CI sa subito quale file aprire. |
| Output di Zensical non filtrato, traceback compreso | Filtro del traceback | Nessun rischio di nascondere un errore vero, e niente da aggiustare a ogni minore. |
| Confronto delle lingue anche come hook locale di pre-commit | Solo nel comando unico | È veloce e segnala la divergenza prima della CI. |
| Messaggi dello script in inglese; commenti e docstring in italiano | Messaggi in italiano | Come `generate_models.py` e Zensical: l'output della CI resta in una sola lingua. |
| Versione 0.22.1 (M46), "No user-visible change" | Solo la milestone; minore 0.23.0 | Il passaggio ha una data e un tag prima della fine vita, come la patch di manutenzione 0.21.1. |

## Verifica manuale

- Dopo il merge e il deploy di `docs.yml`: il sito pubblicato risponde agli stessi URL di prima,
  in inglese e sotto `/it/`, e il selettore di lingua porta alla stessa pagina in tutte e due le
  direzioni. Non si può automatizzare prima della pubblicazione su GitHub Pages.
- Confronto a occhio dell'aspetto con il sito di oggi (variante `classic`, palette indigo):
  l'aspetto non si misura con un test.

## Domande aperte

Nessuna.
