# 0009 – Sito della documentazione con Zensical, bilingue con due build

Data: 2026-12-14
Stato: accettato

> Nota del 2026-12-16: la decisione 2 (stessi URL) e la decisione 3 (variante `classic`) sono
> precisate da [ADR 0010](0010-variante-modern-e-sezioni-del-sito.md): variante `modern`, pagine
> in sezioni, redirect dagli URL di oggi.

## Contesto

RNF-006 chiede che la CI costruisca il sito, senza dire con quale strumento. Il `CLAUDE.md` mette
il sito con `mkdocs-material` nello stack, e `uv run mkdocs build --strict` tra i controlli di
verifica aggiuntivi della Configurazione SDD. Lo stesso comando gira in `ci.yml` e in `docs.yml`,
che pubblica su GitHub Pages.

Il sito è bilingue: l'inglese sta alla radice e l'italiano sotto `/it/`. Lo gestisce il plugin
`mkdocs-static-i18n`, con i file `pagina.it.md` accanto agli originali, la versione inglese al
posto delle pagine non tradotte (`fallback_to_default`) e i titoli della navigazione tradotti in
`nav_translations`. I titoli italiani mantengono l'ancora inglese con `{ #id }`. Il riferimento
API è generato da mkdocstrings e autorefs (`resolve_closest: true`). La build blocca link e ancore
rotti (`--strict`, `validation.anchors: warn`).

Material for MkDocs arriva a fine vita il **2027-05-05**: da quella data non avrà più correzioni
critiche né aggiornamenti di sicurezza. Il successore, degli stessi autori, è Zensical, che
costruisce un `mkdocs.yml` esistente. La valutazione del 2026-12-14, fatta con `zensical` 0.1.6
(esito in `ROADMAP.md`, sezione "Docs site: from Material for MkDocs to Zensical", e nella PR
simodalla/pynteracta#50), ha trovato quanto segue.

- Sul `mkdocs.yml` di oggi Zensical produce le stesse 31 pagine inglesi agli stessi URL, con gli
  stessi titoli, ancore, link, admonition, tab, blocchi di codice e oggetti del riferimento API.
  Non lascia riferimenti irrisolti e la ricerca funziona. Per l'aspetto di oggi serve
  `theme.variant: classic`.
- Link e ancore sono controllati per default, e `validation.anchors` è rispettato. `--strict`,
  oppure `strict: true`, fa fallire la build con exit 1.
- `mkdocs-static-i18n` è ignorato senza errori né avvisi. Il sito `/it/` sparisce e i 17 file
  `.it.md` escono come pagine orfane (`/cli.it/`), dentro la sitemap e la ricerca. Zensical 0.1.6
  non ha supporto multilingua nativo: una lingua per progetto, più il selettore `extra.alternate`.
- Il prototipo con due build ha dato lo stesso sito di oggi:
  - la build inglese esclude `*.it.md`;
  - la build italiana parte da una cartella assemblata da uno script, con una configurazione
    ricavata da `mkdocs.yml`;
  - le due lingue sono unite da `extra.alternate`.

  Le pagine italiane sono identiche a quelle attuali, e `--strict` vale per tutte e due le build.
  Una sola correzione è necessaria. Con `/it/` dentro il sito inglese, il selettore di lingua
  porta alla home dell'altra lingua invece che alla stessa pagina; sovrascrivere il partial
  `partials/alternate.html` lo corregge.
- `--site-dir` non esiste, e `docs_dir` e `site_dir` devono stare dentro la cartella del file di
  configurazione. Un errore in una pagina italiana è segnalato col nome del file assemblato
  (`cli.md` per `cli.it.md`), ma con la riga giusta.

## Decisione

1. **Zensical sostituisce Material for MkDocs e `mkdocs-static-i18n`** per costruire il sito,
   in CI, nella pubblicazione e tra i controlli di verifica, prima di aprile 2027. MkDocs, il
   tema Material e `mkdocs-static-i18n` escono dalle dipendenze di sviluppo. mkdocstrings e
   autorefs restano, nella forma che Zensical supporta.
2. **Il sito resta bilingue, agli stessi URL**: inglese alla radice, italiano sotto `/it/`.
   Restano anche:
   - i file `pagina.it.md` accanto agli originali;
   - le ancore inglesi dei titoli italiani (`{ #id }`);
   - la versione inglese al posto delle pagine non tradotte;
   - i riferimenti del riferimento API che puntano alla copia della lingua della pagina.
3. **Due build, una per lingua, unite da `extra.alternate`.**
   - Il solo `mkdocs.yml` resta la fonte della navigazione, dei titoli tradotti e delle
     impostazioni.
   - Uno script sotto `scripts/` ricava la configurazione italiana, assembla la cartella delle
     pagine italiane e lancia le due build.
   - Il selettore di lingua porta alla stessa pagina nell'altra lingua, con un partial
     sovrascritto in una cartella `overrides/` (`theme.custom_dir`).
   - Il tema usa la variante `classic`.
4. **I controlli non si allentano.**
   - Le due build girano con `--strict`, con link e ancore controllati. Un link o un'ancora
     rotti in una pagina inglese o italiana fanno fallire il controllo, come oggi.
   - Il confronto tra pagine inglesi e italiane (titoli e ancore, blocchi di codice, link) è
     anch'esso bloccante: una pagina tradotta che diverge dall'inglese fa fallire il controllo.
   - Un solo comando, lo script, esegue tutto. Prende il posto di `uv run mkdocs build --strict`
     in `ci.yml`, in `docs.yml` e tra i controlli di verifica aggiuntivi.
5. **Zensical è bloccato alla versione minore** (`zensical ~= 0.1.6` nel gruppo dev). Passare a
   una minore nuova è un cambiamento deliberato, con le correzioni che servono nello stesso
   branch. Il motivo è che Zensical è ancora prima della 1.0.
6. **Un'unica spec fa il passaggio** (script, override, configurazione, workflow, documenti).
   Finché la spec non è chiusa, MkDocs resta lo strumento del sito e
   `uv run mkdocs build --strict` resta il controllo di verifica. Se Zensical avrà un supporto
   multilingua nativo, una spec può sostituire lo script senza un nuovo ADR, purché URL, ancore
   e controlli di questo ADR restino gli stessi.

## Alternative considerate

- **Restare con Material for MkDocs dopo la fine vita**: scartata. Il sito è pubblico e senza
  aggiornamenti di sicurezza la build dipenderebbe da strumenti fermi.
- **Rinunciare al sito italiano**: scartata. Le due build danno lo stesso sito di oggi, a un
  costo contenuto (uno script e un partial).
- **Zensical sul `mkdocs.yml` di oggi, senza altro**: scartata. Il sito italiano sparirebbe in
  silenzio e le pagine `.it.md` uscirebbero come pagine orfane, mescolate alla ricerca inglese.
- **Aspettare il supporto multilingua nativo di Zensical**: scartata come condizione. Non c'è
  nella 0.1.6 e non ha una data, mentre la fine vita sì. La decisione 6 lascia la strada aperta.
- **Due file di configurazione scritti a mano** (due `mkdocs.yml`, o due `zensical.toml` nel
  formato nativo): scartata dal maintainer il 2026-12-14. La navigazione e le impostazioni
  andrebbero tenute allineate in due posti.
- **Confronto delle pagine inglesi e italiane solo come avviso**: scartato dal maintainer il
  2026-12-14. Un controllo che nessuno è tenuto a guardare lascia le traduzioni divergere.
- **Zensical senza vincolo di versione, o bloccato alla versione esatta**: scartate. Senza
  vincolo un rilascio può rompere la CI senza modifiche al progetto; la versione esatta obbliga
  ad aggiornare a mano anche le correzioni.
- **Passaggio su un branch di manutenzione senza spec**: scartato dal maintainer il 2026-12-14.
  Lo script di build e il confronto delle lingue sono codice nuovo con criteri da dimostrare.
- **Un altro generatore (Sphinx, Docusaurus)**: non valutato. Zensical costruisce il sito di oggi
  quasi senza modifiche ed è dello stesso team del tema in uso.

## Conseguenze

- **`specs/prd.md`:** RNF-006 è precisato. Il sito è bilingue agli URL di oggi, la sua build
  blocca link e ancore rotti e le pagine italiane che divergono dall'inglese, e lo costruisce
  Zensical con le regole di questo ADR; è deciso e lo realizza una spec. C'è una riga nella
  storia del documento.
- **`CLAUDE.md`:** lo stack dice che Zensical sostituirà `mkdocs-material` con questo ADR.
  Il resto della Configurazione SDD resta su `uv run mkdocs build --strict` finché la spec del
  passaggio non è chiusa, poi lo aggiorna la spec: il controllo di verifica e la voce della
  checklist sulle pagine di `docs/`.
- **Codice e configurazione (nella spec):**
  - `pyproject.toml` e `uv.lock`;
  - `mkdocs.yml`: senza il plugin `i18n`, con la navigazione tradotta in una forma che lo script
    legge, `theme.variant: classic`, `theme.custom_dir`, `extra.alternate`, `exclude_docs`;
  - lo script sotto `scripts/` con i suoi test;
  - `overrides/partials/alternate.html`;
  - `.gitignore`, per la cartella italiana assemblata;
  - lo step del sito in `.github/workflows/ci.yml` e in `.github/workflows/docs.yml`.
- **Documenti da aggiornare nella spec:** `CONTRIBUTING.md`, `WORKFLOW.md` e
  `docs/development-workflow.md` con la sua traduzione italiana, se citano il comando del sito.
- **`ROADMAP.md`:** la riga ⏳ si apre con la spec, non con questo ADR. La sezione "Docs site"
  rimanda a questo ADR.
- **Cosa diventa più facile:** il sito non dipende da strumenti a fine vita, la build è più veloce
  (circa 3 s per lingua con Zensical, contro 8 s per le due lingue con MkDocs), e tutti i problemi di link e ancore sono segnalati in una
  volta. Il confronto delle lingue diventa un controllo, non una verifica a mano.
- **Cosa diventa più difficile:** il sito bilingue dipende da uno script e da un partial del tema
  propri del progetto, da verificare a ogni minore di Zensical. Un errore in una pagina italiana
  è segnalato col nome del file assemblato.
