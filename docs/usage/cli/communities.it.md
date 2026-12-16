# Community, cataloghi e hashtag { #communities-catalogs-and-hashtags }

Com'è fatta una community: i campi personalizzati, il workflow, i cataloghi da cui i campi
prendono i valori e gli hashtag. Gli id che trovi qui sono quelli richiesti dai comandi
[`posts`](posts.md).

## Esempi { #examples }

### Trovare una community e i suoi campi { #find-a-community-and-its-fields }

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
pynteracta communities post-definition 79
```

```text
               Post Definition — Community 79
┏━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━┳━━━━━━━━━━┓
┃ id   ┃ name        ┃ label             ┃ type ┃ required ┃
┡━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━╇━━━━━━━━━━┩
│ 1411 │ column_1411 │ Procedure type    │ ENUM │ True     │
│ 1413 │ column_1413 │ Mandatory reading │ FLAG │ False    │
└──────┴─────────────┴───────────────────┴──────┴──────────┘
```

`1411` è l'id da usare in `--custom-data` e `--field-filter`. Per un campo `ENUM` i valori ammessi
sono in `enumValues`:

```bash
pynteracta communities post-definition 79 --fields label,enumValues --output json
```

```text
[
  {
    "label": "Procedure type",
    "enumValues": [
      {
        "id": 226,
        "label": "Operating procedure",
        "parentIds": [],
        "deleted": false
      },
      {
        "id": 300,
        "label": "Emergency plan",
        "parentIds": [],
        "deleted": false
      }
    ]
  },
  {
    "label": "Mandatory reading",
    "enumValues": []
  }
]
```

### Trovare gli stati di un workflow { #find-the-states-of-a-workflow }

```bash
pynteracta communities workflow 79 --show states
```

```text
    Workflow states — Community 79
┏━━━━┳━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━┓
┃ id ┃ name      ┃ initial ┃ terminal ┃
┡━━━━╇━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━┩
│ 31 │ Draft     │ True    │ False    │
│ 32 │ In review │ False   │ False    │
│ 33 │ Approved  │ False   │ True     │
└────┴───────────┴─────────┴──────────┘
```

### Aggiungere una voce a un catalogo { #add-an-entry-to-a-catalog }

Prima guarda le voci, poi aggiungi quella che manca. Per scrivere servono i permessi di
amministrazione.

```bash
pynteracta catalogs entries 5
```

```text
       Catalog 5 Entries
┏━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━┓
┃ id  ┃ label   ┃ external_id ┃
┡━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━┩
│ 100 │ Bologna │ BO          │
│ 101 │ Imola   │ IM          │
└─────┴─────────┴─────────────┘
```

```bash
pynteracta catalogs create-entry 5 --label it=Faenza --external-id FA
```

```text
  Entry 102 of catalog 5
          created
┏━━━━━━━━━━━━━━━━┳━━━━━━━━┓
┃ Key            ┃ Value  ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━┩
│ entry_id       │ 102    │
│ catalog_id     │ 5      │
│ label          │ Faenza │
│ external_id    │ FA     │
│ next_occ_token │ 1      │
└────────────────┴────────┘
```

### Elencare gli hashtag { #list-the-hashtags }

```bash
pynteracta hashtags list 79 --fields id,name
```

```text
 Hashtags (community
         79)
┏━━━━━┳━━━━━━━━━━━━━┓
┃ id  ┃ name        ┃
┡━━━━━╇━━━━━━━━━━━━━┩
│ 301 │ drill       │
│ 302 │ fire-safety │
└─────┴─────────────┘
```

## Comandi `communities` { #communities-commands }

Leggono le impostazioni di configurazione delle community.

### `communities list` { #communities-list }

Elenca tutte le community in cui il principal può pubblicare.

```bash
pynteracta communities list
pynteracta communities list --output json
```

### `communities list-by-view-post` { #communities-list-by-view-post }

Elenca le community in cui il principal può **vedere** i post a un dato livello di
capacità (`GET communication/settings/communities/view-post`). `--level` accetta `private`,
`public` o `all` (senza distinzione tra maiuscole e minuscole); senza, il parametro non viene
inviato e decide il server. Stesse colonne (`id`, `name`) e stesse opzioni di output di
`communities list`.

```bash
pynteracta communities list-by-view-post
pynteracta communities list-by-view-post --level public --output json
```

Sul tenant di prova, con un service account, ogni livello e l'assenza di livello hanno restituito
le stesse 15 community, mentre `communities list` (dove il soggetto può pubblicare) ne ha
restituite 9.

### `communities details COMMUNITY_ID` { #communities-details-community_id }

Mostra i dettagli di una singola community.

```bash
pynteracta communities details 10
pynteracta communities details 10 --web-url --output json
```

### `communities details-bulk` { #communities-details-bulk }

Legge i dettagli di più community in una sola chiamata.

```bash
pynteracta communities details-bulk --id 10 --id 20
```

### `communities post-definition COMMUNITY_ID` { #communities-post-definition-community_id }

Mostra la struttura dei post (definizioni dei campi personalizzati) di una community. Comprende i nomi dei tipi di campo dell'enum `FieldType`.

```bash
pynteracta communities post-definition 10
pynteracta communities post-definition 10 --output json
```

### `communities post-definitions` { #communities-post-definitions }

Mostra le definizioni dei post di più community.

```bash
pynteracta communities post-definitions --id 10 --id 20
```

### `communities workflow COMMUNITY_ID` { #communities-workflow-community_id }

Mostra il workflow della definizione dei post di una community. `--show` sceglie che cosa
elencare:

| `--show` | Colonne |
|---|---|
| `fields` (predefinito) | `id`, `label`, `type` (il nome del `FieldType`, o il numero di un tipo non noto) |
| `states` | `id`, `name`, `initial`, `terminal` |
| `transitions` | `id`, `name`, `from_state`, `to_state` (nomi degli stati), `has_screen` |

Gli id dei campi delle schermate sono gli id di colonna di `posts list --screen-field-filter`;
gli id degli stati sono i valori di `--workflow-status`. Una community senza workflow non elenca
nulla e termina con 0. `--output`, `--full`, `--fields` ed `--export` funzionano come negli
altri comandi; con `--full` ogni riga è l'elemento come lo restituisce Interacta.

```bash
pynteracta communities workflow 79
pynteracta communities workflow 79 --show states
pynteracta communities workflow 79 --show transitions --output json
```

## Comandi `catalogs` { #catalogs-commands }

Leggono i cataloghi della definizione dei post e le loro voci.

### `catalogs list` { #catalogs-list }

Elenca i cataloghi della definizione dei post dati i loro id.

```bash
pynteracta catalogs list --id 5 --id 8
pynteracta catalogs list --id 5 --load-entries
```

Passa gli id che ti servono: senza `--id` il server risponde con un elenco vuoto, sia che tu
acceda con un service account sia con OAuth2 di Google (verificato sul tenant di prova). Gli id
dei cataloghi usati dai campi di una community stanno nella chiave `catalog_id` dei metadati del
campo in `communities post-definition ID --full --output json`.

### `catalogs entries CATALOG_ID` { #catalogs-entries-catalog_id }

Elenca le voci di un catalogo. Usa `--all` per scorrere tutte le pagine.

```bash
pynteracta catalogs entries 5
pynteracta catalogs entries 5 --all --page-size 50
pynteracta catalogs entries 5 --label "Eng" --order-by label --order-asc
pynteracta catalogs entries 5 --output json
```

### Scrivere cataloghi e voci { #writing-catalogs-and-entries }

I comandi di scrittura richiedono i permessi di amministratore. Nomi ed etichette sono mappe per
lingua: passale come coppie ripetibili `LANG=TEXT` (`--name it=Sedi --name en=Sites` →
`{"it": "Sedi", "en": "Sites"}`); un valore senza `=` o con la lingua vuota termina con codice
**2** e non invia niente. `--json FILE|-` dà il body completo della richiesta; le opzioni
prevalgono sulle sue chiavi, e le mappe per lingua vengono unite una lingua alla volta. Ogni
comando invia **una** scrittura e non riprova mai: un `409` termina con codice **9**
(`Catalog 5 changed since it was read: fetch it again and retry`).

Cataloghi e voci non vengono mai rimossi: `delete` imposta l'indicatore logico `deleted` e
`restore` lo toglie. Un catalogo disattivato sparisce da `catalogs list`: se lo chiedi per id, il
server risponde `400` (`NOT_EXISTS`).

#### `catalogs create` { #catalogs-create }

```bash
pynteracta catalogs create --name it=Sedi --name en=Sites
pynteracta catalogs create --name it=Province --parent 3
```

Tabella: `catalog_id`, `name`, `parent_catalog_id`, `next_occ_token`.

#### `catalogs edit CATALOG_ID` { #catalogs-edit-catalog_id }

Una **patch**: Interacta sostituisce l'intera mappa dei nomi a ogni modifica (le lingue che ometti
perdono il loro testo), quindi il comando legge prima il form di modifica e rimanda la mappa dei
nomi, aggiornata una lingua alla volta da `--name`, e il catalogo padre, sostituito da `--parent`.
L'indicatore `deleted` non viene mai inviato: usa `delete` e `restore`. Il concurrency token è
quello appena letto, oppure `--occ-token` (il form viene letto comunque, per la patch).

```bash
pynteracta catalogs edit 5 --name en=Sites          # conserva le altre lingue
pynteracta catalogs edit 5 --parent 4 --occ-token 8
```

#### `catalogs delete CATALOG_ID` e `catalogs restore CATALOG_ID` { #catalogs-delete-catalog_id-and-catalogs-restore-catalog_id }

`delete` legge il catalogo e chiede `Delete catalog 5 "Sedi"? [y/N]` (il nome `it`, o la prima
lingua); `--yes` salta la conferma ed è obbligatorio senza un terminale interattivo (altrimenti
codice di uscita **2**). `restore` non chiede niente.

```bash
pynteracta catalogs delete 5            # → Catalog 5 deleted
pynteracta catalogs restore 5           # → Catalog 5 restored
pynteracta --output json catalogs delete 5 --yes   # {"catalog_id": 5, "deleted": true}
```

#### `catalogs create-entry CATALOG_ID` { #catalogs-create-entry-catalog_id }

```bash
pynteracta catalogs create-entry 5 --label it=Bologna --external-id BO
pynteracta catalogs create-entry 5 --label it=Imola --parent-entry 10 --parent-entry 11
```

Tabella: `entry_id`, `catalog_id`, `label`, `external_id`, `next_occ_token`.

#### `catalogs edit-entry CATALOG_ID ENTRY_ID` { #catalogs-edit-entry-catalog_id-entry_id }

Una **patch** come `catalogs edit`: Interacta sostituisce la mappa delle etichette e svuota l'id
esterno e le voci padre che mancano nella richiesta, quindi il comando rimanda la mappa delle
etichette (aggiornata da `--label`), le voci padre (sostituite per intero da `--parent-entry`) e
l'id esterno (sostituito da `--external-id`).

```bash
pynteracta catalogs edit-entry 5 100 --label en=Bologna
pynteracta catalogs edit-entry 5 100 --external-id BO2
```

#### `catalogs delete-entry CATALOG_ID ENTRY_ID` e `catalogs restore-entry CATALOG_ID ENTRY_ID` { #catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id }

Come `delete` e `restore`, con la conferma `Delete entry 100 "Bologna" of catalog 5? [y/N]` e i
messaggi `Entry 100 of catalog 5 deleted|restored` (`--output json`: `{"catalog_id": 5,
"entry_id": 100, "deleted": …}`).

## Comandi `hashtags` { #hashtags-commands }

Elencano gli hashtag di una community. Usano l'endpoint dell'area admin.

### `hashtags list COMMUNITY_ID` { #hashtags-list-community_id }

```bash
pynteracta hashtags list 79
pynteracta hashtags list 79 --name engineering
pynteracta hashtags list 79 --include-deleted --all
pynteracta hashtags list 79 --output json
pynteracta hashtags list 79 --export hashtags.csv
```
