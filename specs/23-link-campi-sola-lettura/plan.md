# Piano 23 – Indirizzi nudi come link e campi di sola lettura

Stato: approvato
Spec: [spec.md](spec.md)

## Panoramica

Due interventi indipendenti.

**Indirizzi nudi.** Tutto avviene in `mcp_server/delta.py`, in due tempi. Una piccola regola aggiunta
a `mistune` riconosce l'inizio di un indirizzo e lo protegge, così `_` e `__` al suo interno non
diventano corsivo o grassetto. Il link si crea dopo, sul testo già convertito in operazioni del
delta: lì gli escape sono risolti, e grassetto, link, codice e testo letterale sono già distinti.
Commenti, descrizioni e campi `DELTA_AREA` passano tutti da `markdown_to_delta()`, quindi gli
strumenti non cambiano.

**Campi di sola lettura.** `_post_patch.py` riceve una funzione che toglie i campi `readonly` dai
valori riletti, usata da `edit_post` e dai tre comandi della CLI. Il rifiuto dei valori dati dal
modello e l'esenzione degli obbligatori stanno nella validazione di `mcp_server/fields.py`.

## Moduli e file

| File | Nuovo o modificato | Responsabilità |
|---|---|---|
| `src/pynteracta/mcp_server/delta.py` | modificato | Regola di protezione, creazione dei link, confronto della rilettura (23-C01…23-C06) |
| `src/pynteracta/_post_patch.py` | modificato | `readonly_fields(definition)`: id ed etichetta dei campi `readonly`; `drop_readonly(base, ids)`: la base senza quei campi, e senza `customData` se resta vuoto (23-C07, 23-C11) |
| `src/pynteracta/mcp_server/fields.py` | modificato | `FieldSpec.readonly`, rifiuto in `validate_values()`, esenzione in `require_fields()` (23-C08, 23-C10) |
| `src/pynteracta/mcp_server/tools_posts.py` | modificato | `edit_post` usa `drop_readonly()`; `readonly` in `get_post_for_edit`; testi degli strumenti (23-C07…23-C09) |
| `src/pynteracta/mcp_server/results.py`, `tools_read.py` | modificati | `readonly` in `get_post_definition` e nella sua descrizione (23-C09) |
| `src/pynteracta/cli/posts_write.py` | modificato | Lettura della definizione nei tre comandi, avviso di `posts copy` (23-C11…23-C13) |
| `tests/unit/test_mcp_delta.py` | modificato | 23-C01…23-C05 |
| `tests/unit/test_mcp_server_posts.py`, `test_mcp_fields.py`, `test_mcp_server_read.py`, `test_post_patch.py` | modificati | 23-C06…23-C10 |
| `tests/unit/test_cli_posts_write.py` | modificato | 23-C11…23-C13; i test esistenti dei tre comandi simulano anche la definizione |
| `tests/unit/__snapshots__/` | modificati | Descrizioni e risultati con `readonly` |
| `docs/guides/mcp-server.md`, `docs/cli.md` e le traduzioni `.it.md` | modificati | Indirizzi nudi, campi di sola lettura, avviso della copia |
| `specs/prd.md`, `PROGRESS.md`, `ROADMAP.md` | modificati | Chiusura |

Il swagger non cambia: nessun modello da rigenerare. `docs/index.md` e `README.md` non cambiano,
perché la superficie resta la stessa.

## Modello dati e migrazioni

Nessuna modifica.

## Flussi

```
markdown_to_delta(testo)
  mistune + regola "bare_address"
    http:// | https:// | www.  → token proprio con il testo, escape risolti
    si ferma a: spazio, * ` [ ] ( ) < !   e non prende i "_" finali
  → _DeltaBuilder: ogni operazione sa se è testo letterale
      (blocchi di codice, codice rientrato, immagini, HTML)
  → _link_addresses(operazioni)
      salta: letterale, già link, codice in linea
      cerca gli indirizzi interi, toglie la coda (punteggiatura, parentesi spaiate)
      controlla il carattere precedente anche se sta nell'operazione prima
      www. → link con https:// davanti
  → unione delle operazioni con gli stessi attributi, come oggi

delta_to_markdown(delta)
  → _reads_back(): un link nato da un indirizzo nudo non conta come differenza
    quando il testo originale non era un link

edit_post
  rilettura → definizione → validate_values (campo readonly dato → validation)
  → edit_base → drop_readonly → unione con i valori dati → require_fields → send_write

posts edit | edit-custom-data
  rilettura → definizione (solo se ci sono campi custom riletti) → drop_readonly
  → unione con --json e --custom-data → upload → scrittura

posts copy
  post-data-for-copy → post-detail (per la community) → definizione → drop_readonly
  → unione → upload → copia → risultato su stdout → avviso su stderr
```

Se la community del post manca nella risposta, la CLI non può leggere la definizione e rimanda i
campi come oggi. Le letture stanno prima di ogni upload (23-C12).

## Interfaccia

Testi in inglese, come il resto di CLI e strumenti MCP.

- Errore MCP: `field 1412 (Ticket): the field is read-only`.
- Avviso di `posts copy`, su stderr: `Read-only fields not copied: 1412 (Ticket).` Con `--quiet` non
  compare, come ogni messaggio che non è un errore.
- `readonly: true|false` nei campi di `get_post_for_edit` e `get_post_definition`. Non compare in
  `get_workflow_screen`.
- Le descrizioni degli strumenti dicono che gli indirizzi nudi diventano link e che i campi
  `readonly` non si scrivono. L'aiuto di `posts edit`, `edit-custom-data` e `copy` cita i campi di
  sola lettura.

## Configurazione

Nessuna.

## Sicurezza e dati personali

- Errori e avvisi portano solo id ed etichetta del campo, mai il valore (23-C08, 23-C13).
- Nessun log nuovo: gli indirizzi non compaiono in log né in errori.
- Nessuna ripetizione: le letture in più precedono la scrittura, che resta una sola. Un esito
  incerto risale come oggi.
- Le difese sul server restano uguali: allowlist, tetto e modalità di prova non si toccano.

## Test di caratterizzazione

| Codice esistente | Comportamento da fissare | Test previsto |
|---|---|---|
| `get_workflow_screen` e validazione degli screen | Un campo di screen con `readonly: true` si comporta come oggi: nessuna chiave `readonly`, valore accettato. | Nuovo, in `test_mcp_fields.py` e `test_mcp_server_posts.py`, verde prima della modifica |
| Conversione di codice, immagini, link, HTML ed email con un indirizzo | Delta attuale (23-C04). | Nuovo, in `test_mcp_delta.py`, verde prima della modifica |

Il resto è coperto: `test_mcp_delta.py` (131 casi), i test `15-C26`…`15-C28` per `edit_post` e
`03-C32`…`03-C35` per la CLI.

## Strategia di test

| Criterio | Test previsto | Tipo |
|---|---|---|
| 23-C01 | Tabella di casi: solo, in mezzo al testo, due per riga, in grassetto, corsivo, titolo, elenco, citazione, `HTTPS://`, `__init__.py` nel percorso | unitario |
| 23-C02 | `www.esempio.it/a` → `https://`; `www.esempio`, `https://` restano testo | unitario |
| 23-C03 | Ogni carattere di punteggiatura, parentesi spaiate e bilanciate | unitario |
| 23-C04 | I casi della caratterizzazione, invariati | unitario |
| 23-C05 | Indirizzi con `_`, `*`, `&`, `[`, `\`: lettura senza `formatting_lost`, riscrittura con testo e destinazione esatti; indirizzo attaccato a testo in grassetto | unitario |
| 23-C06 | Corpo della richiesta di `create_post`, `edit_post` e `add_comment`; `edit_post` senza descrizione rimanda il delta letto | unitario |
| 23-C07 | `edit_post` con `1412` vuoto e pieno: assente dal corpo, altri campi uguali; stesso corpo in prova | unitario |
| 23-C08 | Valore e `null` su `1412` in `edit_post` e `create_post`: `validation`, nessuna scrittura, `writes_remaining` invariato, valore assente dal messaggio | unitario |
| 23-C09 | `readonly` nei due risultati; definizione senza l'attributo → `false` | unitario |
| 23-C10 | Campo obbligatorio e `readonly` vuoto: la scrittura parte; obbligatorio normale vuoto: rifiutata | unitario |
| 23-C11 | I tre comandi con `1412` riletto; `1412` dato con `--custom-data` e con `--json`; tutti `readonly` → niente `customData`; post senza campi custom → definizione non letta | unitario |
| 23-C12 | Definizione che risponde `403` e `500`: codice di uscita dell'errore, nessuna scrittura né upload | unitario |
| 23-C13 | Avviso su stderr con campo pieno; nessun avviso con campo vuoto o dato dalla persona; stdout uguale | unitario |

I test usano `post_definition_attivita.json`, la definizione della community 17, che contiene già
"Ticket" come `readonly`. La verifica manuale sul tenant segue la spec.

## Scelte tecniche

| Scelta | Alternative scartate | Motivo |
|---|---|---|
| Protezione in `mistune` e link creati dopo, sul delta | Una sola regola in `mistune` che crea il link; il plugin `url` di `mistune` | Provato: la regola unica si mangia i delimitatori e rompe `**https://a.it**` e `[https://a.it](https://b.it)`. Il plugin non copre `www.` né le parentesi bilanciate. |
| Token con un tipo nostro, non `text` | `process_text(…, parse_emphasis=False)` | L'argomento manca in `mistune` 3.1, che il progetto ammette. Il token proprio funziona con 3.1, 3.2 e 3.4. |
| La rilettura usa la stessa conversione della scrittura e ignora solo i link nati da indirizzi nudi | Un secondo convertitore senza indirizzi nudi | Un solo percorso: se la riscrittura alterasse il testo, la lettura se ne accorgerebbe. |
| `FieldSpec.readonly` si riempie solo dalla definizione dei post | Leggerlo anche dagli screen | Gli screen sono fuori ambito e non devono cambiare. |
| `posts copy` ricava la community da `post-detail` | `post-data-for-edit` | Su un post completato `post-data-for-edit` risponde `403`, mentre la copia è permessa. |
| `drop_readonly()` sta in `_post_patch.py`, e i chiamanti leggono la definizione | `edit_base()` la legge da sé | `_post_patch` resta senza chiamate di rete, e `edit_post` la definizione l'ha già. |

## Rischi

- Interacta azzera un campo `readonly` compilato quando è omesso → verifica manuale, punto 3. I campi
  normali omessi conservano il valore.
- La definizione dei post è grande e la CLI la legge a ogni modifica → una richiesta in più, due per
  la copia, solo se il post ha campi custom.
- Una versione futura di `mistune` cambia le regole in linea → i test di 23-C01…23-C05 lo rilevano
  all'aggiornamento.
- I tre test `test_emphasis_that_markdown_cannot_hold_is_lost_not_written` falliscono già oggi con
  `mistune` 3.1 (non con la 3.4 bloccata in `uv.lock`) → fuori ambito, da annotare in `PROGRESS.md`.
