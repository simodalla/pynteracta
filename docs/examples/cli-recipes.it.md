# Ricette per la CLI { #cli-recipes }

Lavori completi fatti con pochi comandi. Nomi, id e indirizzi sono inventati; ogni comando è
spiegato nel [riferimento della CLI](../usage/cli/index.md).

## Esportare i post di una community in un foglio di calcolo { #export-the-posts-of-a-community-to-a-spreadsheet }

Trova l'id della community:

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

Controlla quanti post corrispondono, prima di scaricarli tutti:

```bash
pynteracta posts list --community 79 --created-from 2026-10-01 --count
```

```text
3
```

Esporta solo le colonne che servono. `--all` scorre tutte le pagine:

```bash
pynteracta posts list --community 79 --created-from 2026-10-01 --all \
    --fields id,title,creatorUser.lastName,commentsCount --export posts.csv
```

```text
Wrote 3 records to posts.csv (csv)
```

```bash
cat posts.csv
```

```text
id,title,creatorUser.lastName,commentsCount
21281,New badge rules,Bianchi,0
21275,Evacuation drill: results,Bianchi,4
21269,Safety procedures Q4,Rossi,2
```

## Cambiare un campo personalizzato e controllare il risultato { #change-a-custom-field-and-check-the-result }

Trova l'id del campo e quello del valore:

```bash
pynteracta communities post-definition 79 --fields id,label,enumValues --output json
```

```text
[
  {
    "id": 1411,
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
    "id": 1413,
    "label": "Mandatory reading",
    "enumValues": []
  }
]
```

Imposta "Procedure type" (`1411`) su "Emergency plan" (`300`):

```bash
pynteracta posts edit-custom-data 21269 --custom-data 1411=300
```

```text
    Custom data of post 21269 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21269                │
│ community_id   │ 79                   │
│ title          │ Safety procedures Q4 │
│ visibility     │ 2                    │
│ current_state  │ In review            │
│ next_occ_token │ 6                    │
└────────────────┴──────────────────────┘
```

Rileggi il post:

```bash
pynteracta posts get 21269 --fields id,title,customData
```

```text
                        Post 21269
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                ┃ customData               ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21269 │ Safety procedures Q4 │ {"1411":300,"1413":true} │
└───────┴──────────────────────┴──────────────────────────┘
```

## Rivedere e approvare un post { #review-and-approve-a-post }

Guarda quali post sono in attesa. `32` è lo stato "In review", preso da
`pynteracta communities workflow 79 --show states`:

```bash
pynteracta posts list --community 79 --workflow-status 32 --all --fields id,title
```

```text
        Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21281 │ New badge rules           │
│ 21275 │ Evacuation drill: results │
│ 21269 │ Safety procedures Q4      │
└───────┴───────────────────────────┘
```

Trova l'id della transizione, in `workflow_operations`:

```bash
pynteracta posts capabilities 21281
```

```text
                 Capabilities (post 21281)
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                           ┃ Value                    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ can_view_detail               │ True                     │
│ can_modify                    │ True                     │
│ can_delete                    │ True                     │
│ can_view_comment              │ True                     │
│ can_add_comment               │ True                     │
│ can_edit_like                 │ True                     │
│ can_edit_follow               │ True                     │
│ can_copy                      │ True                     │
│ can_edit_attachments          │ True                     │
│ can_edit_workflow_screen_data │ False                    │
│ workflow_operations           │ 12 Approve, 13 Send back │
└───────────────────────────────┴──────────────────────────┘
```

Lascia un commento e approva:

```bash
pynteracta posts comment 21281 --text "Read and approved"
```

```text
    Comment 5503 added to post 21281
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value                   ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id          │ 5503                    │
│ creator     │ Maria Rossi             │
│ text        │ Read and approved       │
│ creation_ts │ 2026-10-15 08:00:00 UTC │
└─────────────┴─────────────────────────┘
```

```bash
pynteracta posts workflow-execute 21281 12
```

```text
 Workflow operation 12 executed on
             post 21281
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃ Key                   ┃ Value    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ new_state             │ Approved │
│ permitted_operations  │          │
│ can_edit_screen_data  │ False    │
│ post_data_has_changed │ True     │
└───────────────────────┴──────────┘
```

## Pubblicare un documento e assegnare il seguito { #publish-a-document-and-assign-the-follow-up }

Crea il post con il file allegato:

```bash
pynteracta posts create 79 --title "Evacuation drill: spring" \
    --description "In force from March." --custom-data 1411=300 --attach report.pdf
```

```text
     Post 21290 created in community 79
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                    ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21290                    │
│ community_id   │ 79                       │
│ title          │ Evacuation drill: spring │
│ visibility     │ 2                        │
│ current_state  │ Draft                    │
│ next_occ_token │ 1                        │
└────────────────┴──────────────────────────┘
```

Poi crea il task, sull'id appena stampato:

```bash
pynteracta tasks create 21290 --title "Update the floor plan" \
    --assignee-user 1099 --expiration 2026-12-31T18:00
```

```text
     Task 7002 created on post 21290
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key        ┃ Value                     ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id         │ 7002                      │
│ post_id    │ 21290                     │
│ title      │ Update the floor plan     │
│ state      │ 0                         │
│ priority   │                           │
│ expiration │ 2026-12-31T18:00:00+01:00 │
│ assignee   │ Luca Bianchi              │
└────────────┴───────────────────────────┘
```

## Ripetere un comando su molti post { #repeat-a-command-on-many-posts }

Con `--output json` l'elenco si può leggere con [`jq`](https://jqlang.org/), e i suoi id passare a
un altro comando. Questo commenta tutti i post trovati:

```bash
pynteracta posts list --community 79 --title drill --all --output json \
    | jq -r '.[].id' \
    | while read -r id; do
        pynteracta posts comment "$id" --text "Please confirm by Friday"
      done
```

Esegui prima solo le prime due righe, per vedere quali post verranno cambiati.

## Gestire gli errori in uno script { #handle-errors-in-a-script }

Ogni tipo di errore ha il suo [codice di uscita](../usage/cli/index.md#exit-codes). Le scritture
non si ripetono mai da sole: dopo un timeout controlla il post prima di riprovare, perché la
modifica potrebbe essere stata fatta.

```bash
pynteracta --quiet posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
case $? in
  0) echo "Updated" ;;
  5) echo "The post does not exist" ;;
  7) echo "Network error: check the post before trying again" ;;
  9) echo "Someone changed the post in the meantime: read it and try again" ;;
  *) echo "Failed" ;;
esac
```

## Confrontare due tenant { #compare-two-tenants }

Tieni un profilo per ogni tenant e sceglilo con `--profile`:

```bash
pynteracta --profile production communities list --export production.csv
pynteracta --profile staging communities list --export staging.csv
diff production.csv staging.csv
```
