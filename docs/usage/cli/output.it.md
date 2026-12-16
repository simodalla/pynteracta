# Opzioni globali e output { #global-options-and-output }

Le opzioni che valgono per tutti i comandi: quale tenant e quale profilo usare, come mostrare il
risultato e come salvarlo in un file.

## Esempi { #examples }

### Gli stessi dati in tabella o in JSON { #the-same-data-as-a-table-or-as-json }

La tabella serve per leggere, il JSON per gli script e gli altri programmi.

```bash
pynteracta communities list
```

```text
         Communities
┏━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id ┃ name                  ┃
┡━━━━╇━━━━━━━━━━━━━━━━━━━━━━━┩
│ 79 │ Safety and procedures │
│ 85 │ Company news          │
└────┴───────────────────────┘
```

```bash
pynteracta communities list --output json
```

```text
[
  {
    "id": 79,
    "name": "Safety and procedures"
  },
  {
    "id": 85,
    "name": "Company news"
  }
]
```

### Solo le colonne che servono { #only-the-columns-you-need }

`--fields` accetta i nomi dei campi dell'API, in camelCase. Per vedere tutti i nomi disponibili
per un comando, eseguilo una volta con `--full`.

```bash
pynteracta posts list --community 79 --fields id,title,commentsCount
```

```text
                Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃ commentsCount ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━┩
│ 21281 │ New badge rules           │ 0             │
│ 21275 │ Evacuation drill: results │ 4             │
│ 21269 │ Safety procedures Q4      │ 2             │
└───────┴───────────────────────────┴───────────────┘
```

### Salvare il risultato in un foglio di calcolo { #save-the-result-to-a-spreadsheet }

Con `--export` è l'estensione del file a decidere il formato. Un `.csv` si apre con Excel e con
Fogli Google.

```bash
pynteracta posts list --community 79 --all --fields id,title,commentsCount --export posts.csv
```

```text
Wrote 3 records to posts.csv (csv)
```

```bash
cat posts.csv
```

```text
id,title,commentsCount
21281,New badge rules,0
21275,Evacuation drill: results,4
21269,Safety procedures Q4,2
```

### Usare un altro profilo per un solo comando { #use-another-profile-for-one-command }

Le opzioni globali vanno **prima** del comando. Questo legge con il profilo `staging` senza
cambiare quello corrente:

```bash
pynteracta --profile staging communities list
```

## Opzioni globali { #global-options }

```
pynteracta [OPTIONS] COMMAND [ARGS]...

Options:
  --version, -V                Print the pynteracta version and exit
  --profile TEXT               Profile name from config file
  --config-file PATH           Override config file path
  --base-url TEXT              Interacta tenant URL
  --base-path TEXT             URL base path (default: /portal)
  --api-version INTEGER        API version (default: 2)
  --service-account-key PATH   Path to service-account key JSON
  --token-cache TEXT           Token cache backend: file or memory (validated, exit 2 otherwise)
  --token-cache-dir PATH       Override token cache directory
  --timeout FLOAT              HTTP timeout in seconds
  --output [table|json|yaml]   Output format (default: table)
  --log-level TEXT             DEBUG, INFO, WARNING or ERROR (default: profile/env value, else INFO)
  --no-color                   Disable rich color output
  --quiet                      Suppress non-essential output
  --audit-log                  Enable API call audit logging
  --audit-log-file PATH        Path for rotating JSON-lines audit log file
  --audit-bodies               Include request/response bodies in audit log
  --audit-raw                  Bypass redaction (unsafe — never use in production)
  --audit-max-bytes INTEGER    Max bytes per audit log file before rotation (default: 10000000)
  --audit-backups INTEGER      Number of rotated audit log files to keep (default: 5)
```

Vedi [Audit log](../logging.md) per tutti i dettagli sulle garanzie di redaction, sul formato del file e sugli aspetti di sicurezza.

## Formato dell'output { #output-format }

`--output` decide il formato di presentazione. Si può mettere **prima** del percorso del comando
(posizione globale) oppure **dopo** un comando che produce dati (posizione del comando). La forma
breve `-o` esiste **solo** nella posizione del comando. Quando ci sono entrambe vince il valore
dato al comando.

```bash
# Posizione globale (prima del percorso del comando)
pynteracta --output json communities list

# Posizione del comando (dopo il nome del comando)
pynteracta communities details 79 --output json

# Funziona anche l'opzione breve
pynteracta communities details 79 -o yaml
```

Ogni comando che produce dati (`auth whoami`, `auth status` e tutti i sottocomandi di `users`,
`posts`, `communities`, `catalogs`, `attachments`, `tasks`, `groups`, `hashtags`, `admin-manage`)
accetta direttamente `--output` / `-o`, insieme a `--full`, `--fields`, `--export` ed
`--export-format`. I comandi di configurazione (`config set`, `config get` e così via) non lo
accettano; usa la forma globale se ti serve decidere il formato del loro output.

## `--full`: tutti i campi del DTO { #-full-emit-all-dto-fields }

`--full` è un'opzione **del comando**, disponibile su tutti i comandi che producono dati (si
scrive dopo il comando, come `--web-url`). Riversa l'insieme completo dei campi del DTO dell'API
sottostante con `model_dump(by_alias=True, mode="json", exclude_none=True)`: chiavi camelCase
native dell'API, struttura annidata conservata, campi nulli o assenti omessi.

```bash
pynteracta users list --full --output json
pynteracta posts get 21269 --full
pynteracta communities list --full --output yaml
```

Con `--output table`, `--full` passa a una **disposizione verticale per record**: ogni record è
stampato come una propria tabella chiave/valore (Field | Value), con i record separati a vista. I
valori annidati compaiono nella cella come JSON compatto.

## `--fields <csv>`: solo i campi scelti { #-fields-csv-emit-selected-fields }

`--fields` è un'opzione **del comando** che accetta un elenco di nomi di campo separati da virgola,
in camelCase (le chiavi dell'output completo). Per i valori annidati si possono usare
percorsi con il punto (per esempio `attachments.0.name`, `customData.123`).

```bash
pynteracta users list --fields id,firstName,contactEmail
pynteracta posts get 21269 --output json --fields id,title,communityId
```

- **Valori nulli**: i campi chiesti con `--fields` compaiono sempre nell'output, anche quando il
  loro valore è nullo (stringa vuota in tabella, `null` in JSON/YAML).
- **Campo sconosciuto**: se un campo di primo livello chiesto non esiste nell'output
  completo, il comando termina con codice 2 (`EXIT_CONFIG`) e stampa un messaggio con l'elenco
  delle chiavi di primo livello valide.

## Esclusione reciproca { #mutual-exclusion }

`--full` e `--fields` non si possono usare insieme. Se le dai entrambe il comando termina con
codice 2 (`EXIT_CONFIG`) e un messaggio che spiega il motivo.

## Combinazione con `--output` e `--web-url` { #interaction-with-output-and-web-url }

`--full` / `--fields` si combinano con `--output` e `--web-url`:

| opzioni | `--output table` | `--output json/yaml` |
|-------|------------------|----------------------|
| nessuna delle due | colonne selezionate (predefinito) | dizionario/elenco selezionato |
| `--full` | disposizione verticale per record | output annidato completo |
| `--fields a,b` | tabella ristretta (colonne scelte) | oggetti con le chiavi scelte |

Con `--web-url` l'URL calcolato si aggiunge all'output come campo in più, qualunque sia la
modalità attiva.

## `--export PATH`: output su file { #-export-path-write-output-to-a-file }

`--export` è un'opzione **del comando**, disponibile su tutti i comandi che producono dati. Scrive
i dati ottenuti in un file esterno invece di stamparli sulla console. Su stdout compare un
riepilogo di una riga (`Wrote N records to <path> (<format>)`), che `--quiet` nasconde.

```bash
pynteracta posts list --community 79 --export posts.json
pynteracta users list --full --export users.csv
pynteracta posts get 21269 --export post.yaml
```

**Formato dedotto**: il formato si ricava dall'estensione del file.

| Estensione | Formato |
|-----------|--------|
| `.csv` | CSV |
| `.json` | JSON |
| `.yaml`, `.yml` | YAML |
| `.parquet` | Parquet |

Se l'estensione è sconosciuta o manca, usa `--export-format` per indicare il formato in modo
esplicito:

```bash
pynteracta posts list --community 79 --export data.out --export-format csv
```

Un'estensione sconosciuta senza `--export-format` fa terminare il comando con codice 2
(`EXIT_CONFIG`). Anche un valore di `--export-format` sconosciuto termina con codice 2.
`--export-format` senza `--export` viene ignorato senza avvisi.

**Combinazione con `--full` / `--fields` / `--web-url`**: l'esportazione rispetta tutte e tre le
opzioni, con lo stesso significato che hanno sull'output in console. Il contenuto del file dipende
sempre dal formato di esportazione; `--output` non tocca il file (decide solo la presentazione in
console, e con `--export` i dati non vengono mostrati in console).

**Oggetto singolo o elenco**: i comandi su un singolo oggetto (per esempio `posts get`,
`users me`) esportano esattamente un record. In JSON e YAML il file contiene un oggetto singolo,
non racchiuso in un array. I comandi di elenco (per esempio `posts list`, `users list`) esportano
sempre un array.

**Particolarità di CSV e Parquet**: entrambi i formati sono sempre per righe (un oggetto singolo
diventa header più una riga). L'insieme delle colonne è l'unione ordinata delle chiavi di
tutti i record, nell'ordine in cui compaiono la prima volta. I valori annidati (dizionari ed
elenchi) diventano stringhe JSON compatte nella cella. Una chiave che manca in una riga dà una
cella vuota. `None` diventa una stringa vuota (CSV) o `null` (Parquet).

**Creazione del file**: i file esistenti vengono sovrascritti, come con una redirezione della
shell. Le cartelle mancanti del percorso vengono create da sole.

## `--export-format {csv,json,yaml,parquet}`: formato esplicito { #-export-format-csvjsonyamlparquet-explicit-format-override }

Opzione facoltativa del comando che sostituisce il formato dedotto dall'estensione del file.
Vedi `--export` qui sopra per le regole complete.
