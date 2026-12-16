# File e allegati { #files-and-attachments }

Elencare gli allegati di un post, guardarne uno e caricare file.

## Esempi { #examples }

### Vedere gli allegati di un post { #see-the-attachments-of-a-post }

```bash
pynteracta attachments list --post 21269
```

```text
                  Attachments (post 21269)
┏━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━┓
┃ id   ┃ name           ┃ content_mime_type ┃ size   ┃ type ┃
┡━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━┩
│ 9466 │ report.pdf     │ application/pdf   │ 204800 │ 1    │
│ 9470 │ floor-plan.png │ image/png         │ 512000 │ 1    │
└──────┴────────────────┴───────────────────┴────────┴──────┘
```

### Allegare un file e toglierne uno vecchio { #attach-a-file-and-remove-an-old-one }

Per allegare un file a un post che esiste già non serve `attachments upload`: il comando
[`posts edit-attachments`](posts-write.md#posts-edit-attachments-post_id) lo carica e lo allega in
un colpo solo.

```bash
pynteracta posts edit-attachments 21269 --add minutes.pdf --remove 9470
```

```text
Attachments of post 21269 updated
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value            ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━┩
│ post_id     │ 21269            │
│ added       │ 9481 minutes.pdf │
│ updated     │                  │
│ removed_ids │ 9470             │
└─────────────┴──────────────────┘
```

### Sostituire un file con una nuova versione { #replace-a-file-with-a-new-version }

`9466` è l'id dell'allegato, preso dall'elenco qui sopra: resta lo stesso.

```bash
pynteracta posts edit-attachments 21269 --update 9466=report-v2.pdf
```

```text
 Attachments of post 21269 updated
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value              ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ post_id     │ 21269              │
│ added       │                    │
│ updated     │ 9466 report-v2.pdf │
│ removed_ids │                    │
└─────────────┴────────────────────┘
```

### Ottenere i link per scaricare { #get-the-download-links }

I link sono temporanei e non compaiono nella tabella predefinita:

```bash
pynteracta attachments list --post 21269 --fields name,temporaryContentDownloadLink --output json
```

## Come funzionano i comandi degli allegati { #how-the-attachment-commands-work }

Leggono i metadati degli allegati, il dettaglio di un singolo allegato e la loro visibilità.

> **Nota sul raggruppamento delle risorse:** tutti e tre gli endpoint degli allegati
> stanno nel gruppo `attachments` della CLI, anche se `attachments get` chiama un percorso
> dell'API sotto `communication/posts/data/attachment-detail-by-id/{id}`. Il prefisso dell'URL è
> un dettaglio di implementazione del server; il gruppo di risorse è `attachments`.

> **`--web-url` manca di proposito:** gli allegati da soli non hanno un URL di
> collegamento diretto canonico nell'applicazione web di Interacta. `--output`, `--full`,
> `--fields` ed `--export` si combinano come al solito.

> **Tabella predefinita = solo metadati:** la tabella predefinita mostra `id`,
> `name`, `content_mime_type`, `size` e `type` (con `--fields` usa il camelCase `contentMimeType`).
> Gli URL di scaricamento e di anteprima `temporaryContent*Link`, di breve durata, si vedono solo
> con `--full` o `--fields`, in tutti i formati di output.

## `attachments list` { #attachments-list }

Elenca tutti gli allegati di un post.

```bash
pynteracta attachments list --post 21269
pynteracta attachments list --post 21269 --all --page-size 50
pynteracta attachments list --post 21269 --output json --full
pynteracta attachments list --post 21269 --type 1 --mime-category multimedia
pynteracta attachments list --post 21269 --order-by name --order-asc
```

Opzioni di filtro:

| Opzione | Descrizione |
|---|---|
| `--type INT` | Filtra per tipo di allegato (1=STORAGE, 2=DRIVE). Ripetibile. |
| `--entity-type INT` | Filtra per tipo di entità (1=POST, 2=TASK, 3=COMMENT, 4=POST_FILE_PICKER, 5=SCREEN_FILE_PICKER). Ripetibile. |
| `--mime-type TEXT` | Filtra per tipo MIME. Ripetibile. |
| `--mime-category TEXT` | Filtra per categoria MIME: `multimedia` o `other`. |
| `--order-by TEXT` | Campo di ordinamento: `name`, `mimeType`, `size`, `creatorUserId`, `creationTimestamp`, `entityType`. |
| `--order-desc / --order-asc` | Direzione dell'ordinamento (predefinita: decrescente). |

I filtri più di nicchia (`aiSupportedFilter`, `postFilePickerFieldId`,
`wfScreenFilePickerFieldId`, `language`) non hanno un'opzione nella CLI; per quelli usa l'API
Python `list_for_post_raw(req)`.

## `attachments get ATTACHMENT_ID` { #attachments-get-attachment_id }

Legge un singolo allegato dato il suo id.

```bash
pynteracta attachments get 3001
pynteracta attachments get 3001 --output json --full
```

La risposta comprende le informazioni di base del post a cui appartiene (`post_id` nella tabella
selezionata). I link temporanei al contenuto si vedono con `--full` o `--fields`.

## `attachments check-visibility ATTACHMENT_ID...` { #attachments-check-visibility-attachment_id }

Controlla quali degli id di allegato indicati sono visibili al soggetto corrente.

```bash
pynteracta attachments check-visibility 3001 3002
pynteracta attachments check-visibility 3001 --output json
```

## `attachments upload PATH` { #attachments-upload-path }

Carica un file nello storage temporaneo del tenant e stampa il suo riferimento: `name`,
`content_ref` e `temporary_download_url` (un link firmato che scade). Il riferimento si può
allegare con `--json` (`{"attachments": [{"name": …, "contentRef": …}]}`); `--attach` sui comandi
di scrittura fa il caricamento al posto tuo. `--name` carica il file con un altro nome. Un file
rifiutato dallo storage termina con codice **11**; non si riprova niente.

```bash
pynteracta attachments upload report.pdf
pynteracta attachments upload report.pdf --name "Q4 report.pdf" --output json
```

`--output json --full` stampa la risposta completa del server, compresi i campi della policy di
caricamento firmata: sono credenziali temporanee, tieni riservato quell'output.
