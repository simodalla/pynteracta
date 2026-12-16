# 25 – Schemi ammessi nei link Markdown

Stato: approvata
Branch: `m49_schemi_link`
Requisiti del PRD: RF-031d
Dipende da: 15, 17, 23

## Scopo

Un testo Markdown inviato via MCP crea su Interacta solo link verso `http`, `https` e `mailto`, o
link senza schema. Un link `javascript:` o `data:` resta testo visibile e non cliccabile. È una
difesa in più sul server MCP: la sanificazione in visualizzazione spetta a Interacta.

## Comportamento attuale

- **Scrittura.** `[testo](url)`, `<url>` e i link per riferimento accettano ogni schema:
  `[x](javascript:alert(1))` e `<data:text/html,hi>` arrivano a Interacta come link. Gli indirizzi
  nudi producono solo `http://` e `https://` (spec 23), e i campi di tipo link accettano solo `http`
  e `https`.
- **Entità, spazi e caratteri di controllo.** La conversione risolve le entità
  (`javascript&colon;` diventa `javascript:`) e codifica con `%` gli spazi e i caratteri di
  controllo (`java%09script:`). Il risultato arriva come link.
- **Link senza schema.** `/post/1`, `esempio.it/a` e `www.esempio.it` arrivano come sono scritti.
- **Lettura.** Un link salvato torna in Markdown con `formatting_lost: false`, qualunque sia lo
  schema.

## Comportamento

Vale per le descrizioni dei post, i commenti e i campi `DELTA_AREA` scritti via MCP, su stdio e in
rete, e per ogni forma di link: `[testo](url)`, `<url>` e per riferimento.

### Schema della destinazione

Lo schema è ciò che precede i due punti, se vengono prima della prima `/`, `?` o `#`. Si cerca nella
destinazione con le entità e la codifica `%` già risolte. È ammesso se, senza distinzione di
maiuscole, è esattamente `http`, `https` o `mailto`. Uno spazio o un carattere di controllo nello
schema lo rende quindi non ammesso.

### Scrittura

- **Schema ammesso.** Il link si crea come oggi.
- **Schema non ammesso.** Il link diventa testo letterale: `[testo](destinazione)`, o
  `<destinazione>` se il testo è la destinazione stessa.
  - La destinazione è quella letta dalla conversione, con le entità risolte e gli spazi codificati.
  - Il titolo del link, se c'è, resta tra virgolette dopo la destinazione.
  - Il testo conserva grassetto, corsivo e codice.
  - Nessuna parte diventa un link, neanche un `https://` nel testo o nella destinazione.
- **Nessuno schema.** Il link si crea come oggi. Se la destinazione inizia con `www.` e un nome con
  almeno un altro punto, prende `https://` davanti, come gli indirizzi nudi.

La scrittura non è rifiutata e non dà avvisi, come per ogni altra sintassi fuori dal sottoinsieme.

### Lettura

- Un link salvato con uno schema non ammesso torna come link Markdown, con la sua destinazione e
  `formatting_lost: true`. Riscritto, diventa testo letterale.
- Un link salvato verso `www.…` torna com'è, con `formatting_lost: false`. Riscritto, prende
  `https://`.
- Gli altri link si leggono come oggi.

Una modifica che non passa la descrizione la rimanda com'è, anche con un link non ammesso.

### Descrizioni degli strumenti

Le descrizioni degli strumenti che accettano Markdown dicono quali schemi diventano link.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 25-C01 | Quando un link esplicito, `<url>` o per riferimento ha schema `http`, `https` o `mailto`, con qualunque grafia delle maiuscole, il delta è uguale a quello prodotto prima di questa spec. Vale anche per `<nome@esempio.it>`. | RF-031d |
| 25-C02 | Quando un link ha un altro schema (`javascript`, `data`, `vbscript`, `file`, `ftp`, `tel`), in ognuna delle tre forme, nessuna operazione del delta ha l'attributo `link` e il testo contiene il testo del link e la destinazione. | RF-031d |
| 25-C03 | Quando lo schema non ammesso è scritto con maiuscole, entità, codifica `%`, spazi o caratteri di controllo (`JaVaScRiPt:`, `javascript&colon;`, `%6Aavascript:`, `java&#9;script:`), nessuna operazione del delta ha l'attributo `link`. | RF-031d |
| 25-C04 | Quando un link non ammesso ha testo formattato, un titolo o un indirizzo `https://` nel testo o nella destinazione, il testo letterale conserva grassetto, corsivo, codice e titolo, e nessuna sua parte ha l'attributo `link`; un link ammesso nella stessa riga resta un link. | RF-031d |
| 25-C05 | Quando un link non ha schema (`/post/1`, `//esempio.it/a`, `#sezione`, `?q=a:b`, `esempio.it/a`), l'attributo `link` è la destinazione scritta; con `www.esempio.it/a` è `https://www.esempio.it/a`. `esempio.it:8080/a` resta testo. | RF-031d |
| 25-C06 | Quando un delta salvato ha un link con schema non ammesso, la lettura dà il link Markdown con la destinazione e `formatting_lost: true`; riconvertito, dà testo con la destinazione e senza attributo `link`. | RF-031d |
| 25-C07 | Quando un delta salvato ha un link verso `www.esempio.it`, la lettura dà `formatting_lost: false`; riconvertito, il link è `https://www.esempio.it`. | RF-031d |
| 25-C08 | Quando un link `javascript:` è passato a `create_post` (descrizione e campo `DELTA_AREA`), `edit_post` o `add_comment`, la richiesta a Interacta non contiene attributi `link` con quello schema. Quando `edit_post` non passa la descrizione, il delta letto parte identico. | RF-031d |
| 25-C09 | Le descrizioni di `create_post`, `edit_post` e `add_comment` nominano `http`, `https` e `mailto` come schemi dei link. | RF-031d |

## Casi limite

- Link non ammesso in un titolo, in una voce di elenco o in una citazione → testo letterale, con gli
  attributi della riga (25-C04).
- `[x](javascript:open('https://a.it'))` → tutto testo, senza link verso `https://a.it` (25-C04).
- `[https://a.it](javascript:b)` → tutto testo (25-C04).
- Immagine con uno schema qualsiasi → testo letterale come oggi (spec 15).
- `[x]()` → il solo testo `x`, come oggi (25-C05).
- `www.esempio` senza un altro punto → destinazione scritta, senza `https://` (25-C05).
- Testo letterale già salvato, come `[x](javascript:a)` → si legge e si riscrive uguale, con
  `formatting_lost: false` (25-C06).

## Dati personali e segreti

Nulla di nuovo. La destinazione di un link non ammesso resta nel post, dove la persona l'ha scritta,
e non compare in log, tracce o errori.

## Requisiti nuovi

Nessuno. Il task di chiusura precisa RF-031d nel PRD con gli schemi ammessi, il testo letterale per
gli altri, `https://` davanti a `www.` e la lettura con `formatting_lost`.

## Fuori ambito

- Bonifica dei link non ammessi già salvati su Interacta.
- CLI e libreria: la CLI invia testo semplice, e la libreria invia il delta che riceve.
- Descrizioni dei task via MCP: non passano dalla conversione Markdown.
- Controllo dei domini: un link `https://` verso un sito ostile resta un link.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Schemi ammessi: `http`, `https`, `mailto` | Anche `tel`; solo `http` e `https` | Scelta del maintainer: copre siti ed email, compreso `<nome@ente.it>` che oggi è un link. |
| Elenco degli schemi ammessi, non di quelli vietati | Vietare `javascript`, `data`, `vbscript` | Un elenco di divieti lascia passare ciò che non prevede. |
| Uno schema non ammesso dà testo letterale | Solo il testo del link; errore `validation` | Scelta del maintainer: è la regola del sottoinsieme, non perde la destinazione e non blocca un post intero. |
| I link senza schema restano; `www.` prende `https://` | Tutti come oggi; testo letterale | Scelta del maintainer: non eseguono codice, e un link esplicito verso `www.` oggi è relativo. |
| Schema cercato dopo aver risolto la codifica `%` | Cercarlo nella destinazione com'è | Per un browser `%6Aavascript:` è relativo, ma non sappiamo se Interacta decodifica. Costa solo qualche link insolito. |
| Lettura con il link intero e `formatting_lost: true` | Solo il testo del link | Scelta del maintainer: la destinazione resta visibile e la perdita è dichiarata. |
| Nessun ADR | Un ADR sugli schemi | Precisa RF-031d senza contraddire PRD, ADR o regole non negoziabili. |
| Patch 0.22.5, milestone M49 | Minor | È una restrizione di sicurezza su un comportamento non voluto. |

## Verifica manuale

Sul tenant, in una community di prova, con la conferma del maintainer prima di ogni scrittura. I
post di prova si eliminano alla fine.

1. Un post creato con il codice nuovo mostra nel web un link `javascript:` come testo, e link
   `https`, `mailto` e `www.` cliccabili. I test automatici simulano Interacta e non vedono la resa.
2. Un post salvato con la libreria, con un link `javascript:` innocuo, mostra come lo tratta
   l'interfaccia web. Serve a conoscere il rischio: nessun criterio dipende dall'esito.

## Domande aperte

Nessuna.
