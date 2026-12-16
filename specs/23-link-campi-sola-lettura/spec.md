# 23 – Indirizzi nudi come link e campi di sola lettura

Stato: approvata
Branch: `m47_link_campi_sola_lettura`
Requisiti del PRD: RF-021b, RF-027b, RF-031b, RF-031c, RF-031d
Dipende da: 03, 15, 17

## Scopo

Corregge due difetti delle scritture, trovati il 2026-12-16 sul post 24523 della community 17.
Un indirizzo scritto senza sintassi Markdown in un testo inviato via MCP arriva su Interacta come
link. La modifica di un post, via MCP e dalla CLI, e la copia dalla CLI riescono anche quando la
community ha campi custom di sola lettura.

## Comportamento attuale

- **Indirizzi nudi.** Il server MCP converte in link `[testo](url)` e `<url>`. Un `https://…`
  scritto da solo, che è il modo più comune, resta testo semplice. Interacta non lo rende
  cliccabile.
- **Campi di sola lettura.** La modifica di un post rilegge i campi custom e li rimanda tutti.
  Interacta dichiara alcuni campi `readonly` nella definizione dei post e rifiuta con `400`
  (`READONLY_FIELD`) la modifica che ne contiene uno, anche vuoto. `edit_post` su un post della
  community 17 fallisce così per il campo "Ticket", che il modello non ha toccato e non può
  togliere. `posts edit` e `posts edit-custom-data` della CLI falliscono allo stesso modo, con
  codice di uscita 6 (osservato il 2026-12-16 sul post di prova 24531). Interacta rifiuta anche
  `copy-post` con un campo `readonly` nel corpo, che è ciò che invia `posts copy`.
- **Campi omessi.** In `edit-post` ed `edit-custom-data` un campo custom omesso da `customData`
  conserva il suo valore (osservato il 2026-12-16 sul post 24531, con "Deadline" compilato). In
  `copy-post` un campo `readonly` omesso resta vuoto nella copia.
- **Letture.** Nessuno strumento MCP dice quali campi sono di sola lettura.

## Comportamento

### Indirizzi nudi

Vale per le descrizioni dei post, i commenti e i campi `DELTA_AREA` scritti via MCP, su stdio e in
rete.

Diventa link un indirizzo che inizia con `http://`, `https://` o `www.`, senza distinzione di
maiuscole. Il testo visibile resta quello scritto. La destinazione è l'indirizzo stesso; per
`www.…` è l'indirizzo con `https://` davanti. Grassetto e corsivo attorno all'indirizzo restano.

**Dove inizia.** All'inizio del testo, o dopo un carattere che non è una lettera, una cifra, `@`,
`/`, `.`, `-` o `_`. Così `nome@www.esempio.it` resta testo. Dopo lo schema serve un nome di host;
dopo `www.` serve un nome con almeno un altro punto (`www.esempio.it`, non `www.esempio`).

**Dove finisce.** Al primo spazio, a capo o `<`. Restano fuori dal link:

- la punteggiatura finale `.` `,` `;` `:` `!` `?` `"` `'`;
- una parentesi `)` o `]` finale senza la sua aperta dentro l'indirizzo.

**Che cosa non cambia.** Il codice in linea, i blocchi di codice, le immagini e i link già scritti
con la sintassi Markdown, anche quando il loro testo è un indirizzo.

**Post già scritti.** La lettura per la modifica restituisce un indirizzo rimasto testo com'è oggi,
con `formatting_lost: false`. Riscritto, diventa un link. La destinazione e il testo sono
l'indirizzo originale, anche se contiene caratteri che la lettura restituisce con un escape (`_`,
`*`, `&`). Una modifica che non passa la descrizione la rimanda com'è, senza link nuovi.

### Campi di sola lettura

**Modifica via MCP.** `edit_post` non rimanda i campi custom riletti che la definizione dei post
della community dichiara `readonly`. Gli altri si rimandano come oggi. Vale anche in modalità di
prova: il corpo mostrato è quello che partirebbe.

**Valore dato dal modello.** `edit_post` e `create_post` rifiutano con `validation` un valore per un
campo `readonly`, anche `null`, prima di ogni scrittura. Il messaggio nomina il campo e dice che è
di sola lettura, senza ripetere il valore. Il rifiuto non conta nel tetto delle scritture.

**Obbligatori.** Un campo obbligatorio e `readonly` non entra nel controllo degli obbligatori di
`edit_post` e `create_post`: il modello non potrebbe riempirlo.

**Letture MCP.** Ogni campo custom di `get_post_for_edit` e `get_post_definition` ha `readonly`,
vero o falso. Le descrizioni dei due strumenti lo nominano.

**CLI.** `posts edit`, `posts edit-custom-data` e `posts copy` non rimandano i campi `readonly`
riletti. Un valore passato dalla persona con `--custom-data` o `--json` parte comunque, e risponde
Interacta: la CLI non valida i campi. I tre comandi leggono in più la definizione dei post della
community. Se quella lettura fallisce, il comando finisce con il suo errore e non scrive. Se il post
non ha campi custom riletti, la definizione non si legge.

**Copia.** Interacta lascia vuoti nella copia i campi `readonly` omessi. Se nel post di partenza uno
di questi campi ha un valore, `posts copy` crea la copia e avvisa sullo standard error, in inglese,
con id ed etichetta dei campi non copiati e senza i valori. Lo standard output e il codice di uscita
sono quelli di una copia riuscita. Nessun avviso per i campi vuoti o passati dalla persona.

## Criteri di accettazione

| Id | Criterio | Requisiti |
|---|---|---|
| 23-C01 | Quando il Markdown contiene un indirizzo nudo `http://` o `https://`, il delta ha un tratto con quel testo e l'attributo `link` uguale all'indirizzo; il testo attorno resta senza link. Dentro grassetto o corsivo, il tratto ha anche quell'attributo. | RF-031d |
| 23-C02 | Quando il Markdown contiene `www.esempio.it/a`, il delta ha un tratto con quel testo e `link` = `https://www.esempio.it/a`. `www.esempio` e `https://` da solo restano testo. | RF-031d |
| 23-C03 | Quando un indirizzo nudo è seguito da punteggiatura o da una parentesi chiusa senza la sua aperta, quei caratteri restano nel testo fuori dal link; una parentesi bilanciata dentro l'indirizzo resta nel link. | RF-031d |
| 23-C04 | Quando un indirizzo sta in codice in linea, in un blocco di codice, in un'immagine, in un'email o in un link già scritto (`[testo](url)`, `<url>`), il delta è uguale a quello prodotto prima di questa spec. | RF-031d |
| 23-C05 | Quando un delta ha un indirizzo come testo semplice, anche con `_`, `*` e `&`, la lettura dà `formatting_lost: false`; il Markdown letto, riconvertito, dà un link con testo e destinazione uguali all'indirizzo originale. | RF-031d |
| 23-C06 | Quando un indirizzo nudo è passato a `create_post` (descrizione e campo `DELTA_AREA`), `edit_post` o `add_comment`, la richiesta a Interacta contiene il link. Quando `edit_post` non passa la descrizione, il delta letto parte identico. | RF-031d |
| 23-C07 | Quando la definizione dichiara un campo `readonly`, `edit_post` invia un corpo senza quel campo, con valore letto vuoto o pieno, e con gli altri campi come letti; in modalità di prova il corpo restituito è lo stesso. | RF-031c, RF-021b |
| 23-C08 | Quando il modello passa un valore o `null` per un campo `readonly` a `edit_post` o `create_post`, il risultato è `validation` con id ed etichetta del campo, senza il valore; nessuna scrittura parte e `writes_remaining` non cambia. | RF-031b |
| 23-C09 | `get_post_for_edit` e `get_post_definition` restituiscono `readonly` vero o falso per ogni campo custom; un campo senza l'attributo nella definizione dà `false`. | RF-027b, RF-031c |
| 23-C10 | Quando un campo è obbligatorio, `readonly` e vuoto, `edit_post` e `create_post` inviano la scrittura; un obbligatorio vuoto non `readonly` resta rifiutato. | RF-031b |
| 23-C11 | `posts edit`, `posts edit-custom-data` e `posts copy` inviano `customData` senza i campi `readonly` riletti; un campo `readonly` passato con `--custom-data` o `--json` è nel corpo con il valore dato. | RF-021b |
| 23-C12 | Quando la lettura della definizione fallisce, `posts edit`, `posts edit-custom-data` e `posts copy` escono con il codice di quell'errore e non inviano nessuna scrittura né allegato. | RF-021b |
| 23-C13 | Quando il post di partenza ha un campo `readonly` con un valore, `posts copy` riesce con codice 0 e scrive sullo standard error id ed etichetta del campo, non il valore; lo standard output non cambia. Con il campo vuoto, o passato dalla persona, non c'è avviso. | RF-021b |

## Casi limite

- Due indirizzi nella stessa riga → due link (23-C01).
- Indirizzo in un titolo, in una voce di elenco o in una citazione → link, con gli attributi della
  riga (23-C01).
- `(vedi https://esempio.it/a)` → la parentesi resta fuori; `https://esempio.it/a_(b)` → resta
  dentro (23-C03).
- `HTTPS://Esempio.it` → link con la grafia scritta (23-C01).
- Indirizzo con `_` o `__` (`https://esempio.it/__init__.py`) → un solo link intero (23-C01). Con
  una coppia di `*` o di apici inversi, come `https://esempio.it/a*b*c`, vale il Markdown: la coppia
  è formattazione e il link finisce lì. `<https://…>` evita il problema.
- `nome@www.esempio.it` → testo (23-C04).
- `[https://a.it](https://b.it)` → un solo link verso `https://b.it` (23-C04).
- Tutti i campi riletti sono `readonly` → il corpo non ha `customData` (23-C07, 23-C11).
- Campo riletto che la definizione non contiene → si rimanda come oggi (23-C07, 23-C11).
- Post senza campi custom → la CLI non legge la definizione (23-C11).

## Dati personali e segreti

Nulla di nuovo. Gli errori e gli avvisi sui campi di sola lettura portano id ed etichetta del
campo, mai il valore. La lettura in più della CLI riguarda la definizione della community, senza dati di persone.
Gli indirizzi, che possono contenere parametri riservati, non compaiono in log o errori nuovi.

## Requisiti nuovi

Nessuno. Il task di chiusura precisa nel PRD:

- RF-031d: gli indirizzi nudi `http://`, `https://` e `www.` diventano link;
- RF-031b: un valore per un campo `readonly` è rifiutato, e gli obbligatori `readonly` non si
  controllano;
- RF-031c e RF-021b: le patch non rimandano i campi `readonly` riletti;
- RF-027b: `readonly` nella definizione dei post.

## Fuori ambito

- Indirizzi email come link `mailto:`.
- Testi scritti dalla CLI con `--description`: restano testo semplice.
- Descrizioni dei task via MCP: non passano dalla conversione Markdown.
- Post evento e screen del workflow: lì il rifiuto non è stato osservato.
  `get_workflow_screen` non cambia.
- Correzione in blocco dei post già scritti.

## Decisioni

| Decisione | Alternative scartate | Motivo |
|---|---|---|
| Diventano link `http://`, `https://` e `www.` | Solo gli indirizzi con schema; anche le email | Scelta del maintainer: copre le forme usate di solito, senza toccare le email citate. |
| `www.` punta a `https://` | `http://`, come GitHub | Scelta del maintainer: quasi tutti i siti lo supportano e la prima richiesta non parte in chiaro. |
| Un indirizzo rimasto testo diventa link alla riscrittura, senza `formatting_lost` | Marcarlo con un escape in lettura, per conservarlo com'è | Scelta del maintainer: i post vecchi si sistemano alla prima modifica del testo, e il modello legge indirizzi puliti. |
| Correzione dei campi `readonly` in `edit_post`, `posts edit`, `posts edit-custom-data` e `posts copy` | Solo MCP; copia esclusa; anche post evento e workflow | Scelta del maintainer: il rifiuto è osservato in tutti e quattro i casi, copia compresa dopo la prova del 2026-12-16; per post evento e workflow mancano osservazioni. |
| `posts copy` avvisa dei campi `readonly` non copiati | Copiare in silenzio; fallire | La copia è incompleta e chi la fa deve saperlo, ma il valore non si può scrivere. |
| Via MCP un valore per un campo `readonly` è un errore prima dell'invio | Ignorarlo | Il modello crederebbe di averlo scritto. |
| Nella CLI il valore dato dalla persona parte | Errore prima dell'invio | La CLI non valida i campi in nessun altro caso. |
| Nessun ADR | Un ADR sul sottoinsieme Markdown | Precisa RF-031d senza contraddire PRD, ADR o regole non negoziabili. |
| Patch 0.22.2, milestone M47 | Minor | Sono correzioni di comportamento errato; `readonly` è un campo in più nei risultati. |

## Verifica manuale

Sul tenant, in una community di prova, con la conferma del maintainer prima di ogni scrittura.
Servono perché i test automatici simulano Interacta.

1. Un post creato via MCP con un indirizzo `https://` e uno `www.` li mostra cliccabili nel web.
2. `edit_post` riesce su un post con un campo `readonly`. Già osservato il 2026-12-16 sul post
   24523, togliendo a mano il campo, che era vuoto.
3. Un campo `readonly` **con un valore** conserva il valore dopo una modifica che lo omette. È
   l'esito atteso, perché un campo normale omesso lo conserva ("Comportamento attuale"), ma non è
   osservato: il valore non si può scrivere via API, e i post della community 17 che lo hanno sono
   tutti "Completata", quindi non modificabili. Si prova solo se il maintainer riapre uno di quei
   post. Altrimenti `verifica.md` lo riporta come non verificato.

Per i punti 1 e 2 si può usare il post di prova 24531, da eliminare alla fine.

## Domande aperte

Nessuna.
