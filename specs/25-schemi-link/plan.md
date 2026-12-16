# Piano 25 – Schemi ammessi nei link Markdown

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Il controllo sta nel convertitore `mcp_server/delta.py`, l'unico punto in cui un link Markdown diventa
attributo `link`. Una funzione decide se la destinazione è ammessa; il ramo `link` di `_inline`
scrive il link o il testo letterale. La lettura usa la stessa funzione per `formatting_lost`.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/mcp_server/delta.py` | modificato | schema ammesso, testo letterale, `https://` davanti a `www.`, lettura |
| `src/pynteracta/mcp_server/tools_posts.py` | modificato | frase `MARKDOWN` con gli schemi ammessi |
| `tests/unit/test_mcp_delta.py` | modificato | conversione nei due versi |
| `tests/unit/test_mcp_server_posts.py` | modificato | richieste degli strumenti e descrizioni |
| snapshot `syrupy` delle descrizioni | modificato | nuova frase `MARKDOWN` |
| `docs/guides/mcp-server.md`, `docs/guides/mcp-server.it.md` | modificati | regola per chi usa il server |
| `specs/prd.md`, `PROGRESS.md` | modificati | RF-031d, sezione M49 |

## Modello dati e migrazioni

Nessuna modifica.

## Flussi

**Schema.** `_allowed_link(url)` risolve codifica `%` ed entità (`html.unescape(unquote(url))`), prende
la parte prima della prima `/`, `?` o `#` e, se contiene `:`, confronta in minuscolo ciò che lo
precede con `{"http", "https", "mailto"}`. Senza `:` la destinazione è ammessa.

**Destinazione.** `_link_url(url)` mette `https://` davanti a `www.` seguito da un nome con un altro
punto, con la stessa regola degli indirizzi nudi.

**Scrittura.** Nel ramo `link` di `_inline`:

1. destinazione ammessa → come oggi, con `_link_url(url)`;
2. non ammessa → `_literal_link(testo, url, titolo)` dà ciò che sta prima e dopo il testo (`<` e `>`
   se il testo è la destinazione, altrimenti `[` e `](url "titolo")`); i figli si convertono con i loro
   attributi. Tutto entra con `literal=True`, che già esclude gli indirizzi nudi. `_inline` riceve il
   parametro `literal` e lo passa ai figli.

**Lettura.**

1. `_Reader._inline` segna `lost` se il link non è ammesso.
2. `_reads_back` confronta la rilettura con ciò che la scrittura produrrebbe: testo letterale per i
   link non ammessi, `_link_url` per gli altri. Senza questo, una riga con un link non ammesso
   fallirebbe sempre il confronto, e un'enfasi che il Markdown non regge lascerebbe asterischi
   nel testo.

Il Markdown restituito non cambia.

## Interfaccia

`MARKDOWN` dice, in inglese, che i link e gli indirizzi sono `http`, `https` o `mailto`, e che un link
con un altro schema resta testo letterale. Nessun parametro o campo nuovo.

## Configurazione

Nessuna.

## Sicurezza e dati personali

Elenco di schemi ammessi, non di vietati. Nessun log nuovo: la destinazione non esce dal convertitore.

## Test di caratterizzazione

Nessuno: link espliciti, indirizzi nudi e lettura hanno già test in `test_mcp_delta.py`.

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 25-C01 | `http`, `https`, `mailto`, maiuscole, `<email>`, per riferimento: delta atteso per intero | unitario |
| 25-C02 | sei schemi per tre forme: nessun `link`, testo e destinazione presenti | unitario |
| 25-C03 | maiuscole, entità anche doppie, `%`, spazi, caratteri di controllo: nessun `link` | unitario |
| 25-C04 | testo formattato, titolo, `https://` nel testo e nella destinazione, titoli, elenchi, citazioni, link ammesso accanto | unitario |
| 25-C05 | destinazioni senza schema, `www.`, porta senza schema | unitario |
| 25-C06 | lettura e riscrittura, anche con enfasi non rappresentabile nella stessa riga; testo letterale stabile | unitario |
| 25-C07 | lettura e riscrittura di un link verso `www.` | unitario |
| 25-C08 | corpo inviato da `create_post`, `edit_post`, `add_comment` | unitario |
| 25-C09 | descrizioni dei tre strumenti | unitario |

I test di 25-C02, C03, C04, C06 e C08 si eseguono prima sul codice attuale e devono fallire.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Controllo sull'albero di `mistune` | Rifiutare il link nel parser | Il parser rileggerebbe il testo: un `https://` nella destinazione diventerebbe un link. |
| Testo letterale ricostruito, non il sorgente esatto | Conservare il sorgente | L'albero non lo contiene; testo e destinazione restano. |
| `https://` aggiunto solo in scrittura | Anche in lettura | La lettura mostra ciò che è salvato. |

## Rischi

- Un link oggi usato con un altro schema (`tel:`, applicazioni) diventa testo → scelta della spec,
  scritta nelle guide.
- `_inline` è ricorsiva e il parametro `literal` può mancare in un ramo → test con grassetto, corsivo,
  codice e immagine dentro il link.
