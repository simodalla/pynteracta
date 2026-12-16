# 24 – Sito con la variante `modern` e pagine in sezioni

Stato: approvata
Branch: `m48_sito_modern`
Requisiti del PRD: RNF-006
Dipende da: [ADR 0010](../adr/0010-variante-modern-e-sezioni-del-sito.md) (accettato), che
decide il cambiamento e precisa l'[ADR 0009](../adr/0009-sito-della-documentazione-con-zensical.md);
[spec 22](../22-sito-zensical/spec.md) (chiusa), che ha portato il sito a Zensical. Versione
0.22.3 (M48), senza cambiamenti nel pacchetto.

## Scopo

Il sito della documentazione prende l'aspetto predefinito di Zensical, la variante `modern`, e
una navigazione in un solo menu laterale con le pagine raggruppate in sezioni. Chi ha un link o
un segnalibro a una pagina di oggi arriva ancora alla pagina giusta, nella stessa lingua.

## Comportamento attuale

- Il sito usa la variante `classic`, con la palette indigo e la riga delle tab.
- La navigazione ha 12 voci di primo livello: 9 pagine sciolte (Home, Quickstart, Configuration,
  Authentication, URL Construction, CLI Reference, Audit Logging, Development Workflow, Testing)
  e 3 sezioni (Guides, Examples, API Reference). Le sezioni sono sempre aperte.
- Le pagine sciolte hanno l'URL alla radice (`/cli/`, `/it/cli/`); quelle delle sezioni hanno
  l'URL della sezione (`/guides/…`, `/examples/…`, `/api/…`).
- Non ci sono redirect.
- Il README ha 15 link a pagine della documentazione, tutti ai file `docs/*.md` su GitHub. Il
  README è anche la pagina del progetto su PyPI.

Con la variante `modern` e la navigazione di oggi, la riga delle tab trabocca e l'ultima voce è
tagliata (ADR 0010).

## Comportamento

**Aspetto.** Il sito usa la variante `modern`: intestazione chiara, altri caratteri e
spaziature. La palette indigo dichiarata resta. La riga delle tab non c'è più.

**Menu laterale.** Contiene tutta la navigazione. Le sezioni sono richiudibili: all'apertura di
una pagina è aperta solo la sezione che la contiene, e le altre si aprono con un clic. L'ordine
è questo:

| Voce (inglese / italiano) | Pagine | URL |
|---|---|---|
| Home / Home | – | `/` |
| Getting started / Per iniziare | Quickstart, Configuration, Authentication | `/getting-started/quickstart/`, `/getting-started/configuration/`, `/getting-started/authentication/` |
| Usage / Uso | CLI Reference, URL Construction, Audit Logging | `/usage/cli/`, `/usage/urls/`, `/usage/logging/` |
| Guides / Guide | le 5 di oggi | invariati |
| Examples / Esempi | le 3 di oggi | invariati |
| API Reference / Riferimento API | le 14 di oggi | invariati |
| Development / Sviluppo | Development Workflow, Testing | `/development/development-workflow/`, `/development/testing/` |

I titoli delle pagine nel menu non cambiano. Sotto `/it/` valgono gli stessi percorsi.

**Vecchi indirizzi.** Le 8 pagine spostate lasciano un redirect al vecchio indirizzo, in inglese
e sotto `/it/`: 16 in tutto. Il redirect porta alla stessa pagina nella stessa lingua e conserva
l'ancora (`/it/cli/#exit-codes` → `/it/usage/cli/#exit-codes`). I vecchi indirizzi non compaiono
nella sitemap né nella ricerca.

**Controlli.** Il comando unico resta quello della spec 22. In più:

- un redirect verso una pagina inesistente lo fa fallire;
- l'elenco degli indirizzi pubblicati è fissato nei test: se uno sparisce senza un redirect, i
  test falliscono. Vale anche per gli spostamenti futuri.

**README.** I link alla documentazione portano alle pagine inglesi del sito pubblicato, con
l'ancora dove c'è oggi.

**Cosa resta uguale:** testo, titoli, ancore e blocchi di codice delle pagine; URL di Home,
Guides, Examples e API Reference; selettore di lingua e `hreflang` sulla pagina gemella; pagine
API in inglese sotto `/it/`; confronto delle lingue e build `--strict`. Nei testi cambiano solo
i link e i percorsi che citano i file spostati.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 24-C01 | `mkdocs.yml` ha `theme.variant: modern` e tra le `features` del tema non ha `navigation.tabs`, `navigation.sections` né `navigation.expand`. | RNF-006 |
| 24-C02 | Quando il comando unico costruisce il sito, le 8 pagine spostate stanno agli URL nuovi della tabella, alla radice e sotto `/it/`, e le altre 23 pagine per lingua agli URL di oggi; oltre a queste, alle due pagine `404.html` e ai 16 redirect non ci sono altre pagine HTML. | RNF-006 |
| 24-C03 | Quando il comando unico costruisce il sito, ogni URL dell'elenco degli indirizzi pubblicati (quelli della 0.22.1, nelle due lingue) esiste come pagina o come redirect; se un indirizzo dell'elenco manca, il test fallisce e lo nomina. | RNF-006 |
| 24-C04 | Quando si apre il vecchio indirizzo di una pagina spostata, il redirect porta al nuovo indirizzo della stessa pagina nella stessa lingua (per `cli/` → `usage/cli/`, per `it/cli/` → `it/usage/cli/`) e conserva l'ancora richiesta; la pagina di arrivo esiste. | RNF-006 |
| 24-C05 | Quando un redirect di `mkdocs.yml` punta a una pagina inesistente, il comando unico finisce con codice diverso da 0. | RNF-006 |
| 24-C06 | Quando il comando unico costruisce il sito, i 16 vecchi indirizzi non compaiono nelle sitemap né negli indici di ricerca delle due lingue, e gli indirizzi nuovi vi compaiono. | RNF-006 |
| 24-C07 | Quando il comando unico costruisce il sito, il menu ha le sezioni e le pagine della tabella, in quell'ordine, con i titoli inglesi alla radice e quelli italiani sotto `/it/`. | RNF-006 |
| 24-C08 | Quando si apre una pagina di una sezione, nel menu è aperta solo quella sezione; nella home non ne è aperta nessuna. | RNF-006 |
| 24-C09 | Quando il comando unico costruisce il sito, sulle pagine spostate il selettore di lingua e i tag `hreflang` portano alla pagina gemella al nuovo indirizzo (`usage/cli/` ↔ `it/usage/cli/`), non a un redirect. | RNF-006 |
| 24-C10 | Nessun link del README punta a `docs/` su GitHub, e ogni link del README al sito pubblicato corrisponde a una pagina costruita, non a un redirect, e a un'ancora che vi esiste. | RNF-006 |
| 24-C11 | Sulla documentazione del repository alla chiusura della spec, il comando unico finisce con codice 0. | RNF-006 |

**Criteri della spec 22 superati.** La spec 22 resta chiusa e non si modifica; i test che
fissano il sito di allora si aggiornano così:

| Criterio | Cosa cambia |
|---|---|
| 22-C01 | L'elenco delle pagine è quello di 24-C02. Resta l'assenza di pagine `.it/`. |
| 22-C02 | I titoli del menu italiano sono quelli di 24-C07. Lingua e descrizione italiane valgono per le pagine, non per i redirect. |
| 22-C05 | Gli esempi `cli/` diventano `usage/cli/` (24-C09). |
| 22-C14 | `theme.variant` è `modern` (24-C01). Il resto vale ancora. |

Gli altri criteri della spec 22 valgono senza modifiche.

## Casi limite

- Vecchio indirizzo con un'ancora → l'ancora passa alla pagina nuova (24-C04).
- Vecchio indirizzo senza JavaScript → il redirect porta alla pagina nuova, ma perde l'ancora:
  è il comportamento della pagina di redirect di Zensical.
- Redirect verso una pagina poi rinominata → il comando unico fallisce (24-C05).
- Pagina spostata o tolta in futuro senza redirect → il test degli indirizzi pubblicati fallisce
  (24-C03).
- Link interno rimasto al vecchio percorso di un file → build `--strict` fallita (22-C06,
  22-C07).
- Sezione nuova senza titolo italiano → confronto delle lingue fallito (22-C12).
- Pagina inglese spostata senza la sua traduzione → `.it.md` orfano, confronto fallito (22-C11).

## Dati personali e segreti

Non pertinente: il sito pubblica solo documentazione del repository. Nessun file nuovo contiene
credenziali e nessun log cambia.

## Requisiti nuovi

Nessuno: RNF-006 è già precisato dall'ADR 0010.

## Fuori ambito

- Tema scuro e scelta chiaro/scuro, logo, colori diversi dalla palette di oggi.
- Riscrittura dei testi e traduzione delle pagine del riferimento API.
- Link a `docs/*.md` su GitHub nelle pagine PyPI delle versioni già pubblicate: si rompono con
  lo spostamento, GitHub non fa redirect e quelle pagine non si possono modificare.
- Documenti storici che citano i vecchi percorsi (`PROGRESS.md`, spec chiuse, `specs/legacy/`,
  revisione di sicurezza del 2026-09-11): restano come sono.
- Passaggio a una minore nuova di Zensical.

## Decisioni

Variante, tab tolte, URL che seguono le sezioni e redirect sono decisi dall'ADR 0010.

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Tre sezioni nuove: Getting started, Usage, Development | Due sezioni, con CLI Reference sciolta a `/cli/` e URL Construction e Audit Logging in Guides | Ogni pagina ha una sezione, tranne la home. `/cli/` resta raggiungibile con il redirect. |
| Sezione "Usage", non "Reference" | "Reference" | Si confonderebbe con "API Reference", soprattutto in italiano (Riferimento / Riferimento API). |
| Nomi dei file invariati (`development/development-workflow`) | Nomi accorciati, come `development/workflow` | Cambia solo la cartella, e il redirect è facile da leggere. |
| Sezioni richiudibili, aperta solo quella corrente | Tutto aperto, come oggi | In prova il menu sta in una schermata a 1440×900; tutto aperto è alto circa 1400 px. |
| Palette indigo lasciata in configurazione | Toglierla | In prova i colori sono gli stessi con e senza: non serve toccarla. |
| Link del README al sito pubblicato | Ai file su GitHub, con il percorso nuovo | Se una pagina si sposta ancora, il redirect copre anche i README già pubblicati su PyPI. |
| Elenco degli indirizzi pubblicati fissato in un test | Nessun controllo sugli spostamenti futuri | L'ADR 0010 promette che nessun indirizzo si rompe, anche in futuro. |
| Patch 0.22.3 (M48), "No user-visible change in the package" | Solo la milestone, senza rilascio | Il rilascio porta su PyPI il README con i link giusti. |
| Numeri 24, M48 e 0.22.3 (2026-12-16) | 23, M47 e 0.22.2, usati fino al commit dei task | Li usa già `m47_link_campi_sola_lettura`, dove l'implementazione è iniziata. I primi commit della spec citano ancora il 23. |

## Verifica manuale

- **Aspetto**, a occhio, nelle due lingue, su schermo largo e stretto: un test non lo misura.
- **Menu da tastiera**: le sezioni si raggiungono, si aprono e si chiudono senza mouse, anche su
  schermo stretto. Dipende dal tema di Zensical e richiede un browser. Limite accettato dal
  maintainer il 2026-12-16: su schermo stretto il pulsante che apre il menu non si raggiunge da
  tastiera, come già con `classic`.
- **Redirect in un browser**: un vecchio indirizzo con ancora, in inglese e in italiano, arriva
  al titolo giusto. Il test automatico legge la pagina di redirect, non la esegue.
- **Sito pubblicato**, dopo il merge e il deploy di `docs.yml`: indirizzi nuovi, redirect e link
  del README. Non si può provare prima della pubblicazione.

## Domande aperte

Nessuna.
