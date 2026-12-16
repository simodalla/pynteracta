# 0010 – Sito con la variante `modern`, senza tab, con le pagine in sezioni

Data: 2026-12-16
Stato: accettato

## Contesto

[ADR 0009](0009-sito-della-documentazione-con-zensical.md) ha portato il sito a Zensical senza
cambiarne l'aspetto né gli indirizzi: il tema usa la variante `classic` (decisione 3) e il sito
resta "agli stessi URL" (decisione 2). RNF-006 rimanda a quelle regole. La
[spec 22](../22-sito-zensical/spec.md), chiusa, le ha realizzate e ha lasciato fuori ambito la
variante `modern` e i cambi d'aspetto.

`modern` è la variante predefinita di Zensical: intestazione bianca, altri caratteri e
spaziature. Il maintainer l'ha vista in anteprima durante la spec 22 e la vuole per il sito.

Dalle prove del 2026-12-16 con Zensical 0.1.6, sul sito della 0.22.1:

- Con `modern` la build e i controlli passano, e gli override del selettore di lingua e degli
  `hreflang` valgono.
- La riga delle tab (`navigation.tabs`) non contiene le 12 voci di primo livello: l'ultima è
  tagliata, in inglese e in italiano, a tutte le larghezze provate da 1230 a 2560 px. La riga è
  più larga del suo spazio di 67–94 px.
- Nove voci di primo livello sono pagine sciolte alla radice di `docs/`. Le altre tre (guide,
  esempi, riferimento API) sono sezioni, e le loro pagine hanno già l'URL della sezione
  (`/guides/…`, `/examples/…`, `/api/…`).
- L'URL di una pagina dipende dalla posizione del file in `docs/`, non dalla navigazione.
- Zensical gestisce da sé i redirect configurati con la voce `redirects` dei plugin, senza il
  pacchetto `mkdocs-redirects`. Su una pagina spostata per prova, il vecchio indirizzo porta a
  quello nuovo sia alla radice sia sotto `/it/`, conserva l'ancora e non compare nella sitemap.
  Un redirect verso una pagina inesistente fa fallire la build `--strict`.

## Decisione

1. **Il tema usa la variante `modern`.** Precisa la decisione 3 dell'ADR 0009, che fissava
   `classic`. Il resto di quella decisione non cambia: due build da un solo `mkdocs.yml`, script,
   partial sovrascritti, selettore di lingua sulla stessa pagina.
2. **Niente riga delle tab**: si toglie `navigation.tabs` e tutta la navigazione sta nel menu
   laterale.
3. **Le pagine sciolte si raggruppano in sezioni e il loro URL segue la sezione**: il file si
   sposta nella cartella della sezione, con la sua traduzione `.it.md`. Le sezioni di oggi e i
   loro URL non cambiano, e la home resta alla radice. Quali sezioni nascono, quali pagine
   contengono e se qualche pagina resta sciolta lo fissa la spec.
4. **Ogni URL di oggi resta raggiungibile.** Precisa la decisione 2 dell'ADR 0009: la promessa
   degli stessi URL diventa la promessa che nessun indirizzo pubblicato si rompe. Una pagina
   spostata lascia al vecchio indirizzo un redirect alla nuova pagina, nella stessa lingua e con
   la stessa ancora, in inglese e sotto `/it/`. La regola vale anche per gli spostamenti futuri.
   Le ancore non cambiano.
5. **Una sola spec** fa il cambio di variante, la navigazione, gli spostamenti e i redirect. I
   controlli dell'ADR 0009 (decisione 4) non si allentano. Finché la spec non è chiusa, il sito
   resta quello di oggi.

## Alternative considerate

- **Restare con `classic`**: scartata dal maintainer il 2026-12-16. Non chiede lavoro, ma
  tiene il sito su una variante diversa da quella predefinita di Zensical.
- **Tenere le tab e raggruppare le voci di primo livello**: era la raccomandazione. In prova,
  con 7 tab la riga è occupata per circa il 60 % in tutte e due le lingue. Scartata dal
  maintainer il 2026-12-16, a favore di un unico menu laterale.
- **Togliere le tab e lasciare il menu e gli URL di oggi**: scartata dal maintainer. È il
  cambiamento più piccolo, ma lascia nove pagine sciolte in cima a un menu lungo.
- **Sezioni nuove solo nella navigazione, con i file fermi**: scartata dal maintainer. Non rompe
  nessun link, ma i percorsi non rispecchiano le sezioni.
- **Spostare le pagine senza redirect**: scartata. Il sito è pubblico, e i link esterni e i
  segnalibri si romperebbero.

## Conseguenze

- **`specs/prd.md`:** RNF-006 è precisato (variante `modern`, pagine in sezioni, URL di oggi
  raggiungibili), da realizzare con una spec. C'è una riga nella storia del documento. Nessun
  requisito nuovo.
- **`CLAUDE.md`:** lo stack dice che `modern` sostituirà `classic` con questo ADR; lo aggiorna
  la spec alla chiusura.
- **ADR 0009:** resta accettato, con una nota che rimanda qui per le decisioni 2 e 3.
- **Codice e configurazione (nella spec):**
  - `mkdocs.yml`: variante, `navigation.tabs`, sezioni, titoli italiani delle sezioni nuove,
    redirect;
  - i file spostati in `docs/` e i link che li citano, nelle due lingue;
  - i test di 22-C01 (URL del sito), 22-C02 (titoli del menu italiano) e 22-C14 (`classic`) in
    `tests/unit/test_docs_site.py`, che fissano il sito di oggi: la spec dice quali criteri
    nuovi prendono il loro posto.
- **Cosa diventa più facile:** il sito usa l'aspetto predefinito di Zensical; una voce nuova ha
  una sezione in cui andare e non c'è una riga di tab che può traboccare.
- **Cosa diventa più difficile:**
  - i redirect vanno mantenuti, e ogni spostamento futuro ne aggiunge uno;
  - su GitHub Pages un redirect è una pagina HTML che rimanda alla nuova, non una risposta
    `301`;
  - senza tab il menu laterale è l'unica via tra le sezioni, oltre alla ricerca.
