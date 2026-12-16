# Communities, catalogs and hashtags

How a community is set up: its custom fields, its workflow, the catalogs its fields draw from and
its hashtags. The ids you find here are the ones the [`posts`](posts.md) commands ask for.

## Examples

### Find a community and its fields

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

`1411` is the id to use in `--custom-data` and `--field-filter`. For an `ENUM` field the allowed
values are in `enumValues`:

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

### Find the states of a workflow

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

### Add an entry to a catalog

Look at the entries first, then add the missing one. Writing needs admin permissions.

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

### List the hashtags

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

## `communities` commands

Retrieve community configuration settings.

### `communities list`

List all communities the authenticated principal can post in.

```bash
pynteracta communities list
pynteracta communities list --output json
```

### `communities list-by-view-post`

List the communities where the authenticated principal can **view** posts at a given
capability level (`GET communication/settings/communities/view-post`). `--level` takes
`private`, `public` or `all` (case-insensitive); without it the parameter is not sent and the
server decides. Same columns (`id`, `name`) and output options as `communities list`.

```bash
pynteracta communities list-by-view-post
pynteracta communities list-by-view-post --level public --output json
```

On the test tenant, with a service account, every level and no level returned the same 15
communities, while `communities list` (where the principal can post) returned 9.

### `communities details COMMUNITY_ID`

Show details for a single community.

```bash
pynteracta communities details 10
pynteracta communities details 10 --web-url --output json
```

### `communities details-bulk`

Retrieve details for multiple communities in one call.

```bash
pynteracta communities details-bulk --id 10 --id 20
```

### `communities post-definition COMMUNITY_ID`

Show the post structure (custom field definitions) for a community. Includes field type names from the `FieldType` enum.

```bash
pynteracta communities post-definition 10
pynteracta communities post-definition 10 --output json
```

### `communities post-definitions`

Show post definitions for multiple communities.

```bash
pynteracta communities post-definitions --id 10 --id 20
```

### `communities workflow COMMUNITY_ID`

Show the workflow of a community's post definition. `--show` picks what to list:

| `--show` | Columns |
|---|---|
| `fields` (default) | `id`, `label`, `type` (the `FieldType` name, or the number of an unknown type) |
| `states` | `id`, `name`, `initial`, `terminal` |
| `transitions` | `id`, `name`, `from_state`, `to_state` (state names), `has_screen` |

The screen-field ids are the column ids of `posts list --screen-field-filter`; the state ids are
the values of `--workflow-status`. A community without a workflow lists nothing and exits 0.
`--output`, `--full`, `--fields` and `--export` work as in the other commands; with `--full`
each row is the element as Interacta returns it.

```bash
pynteracta communities workflow 79
pynteracta communities workflow 79 --show states
pynteracta communities workflow 79 --show transitions --output json
```

## `catalogs` commands

Retrieve post-definition catalogs and their entries.

### `catalogs list`

List post-definition catalogs by ID.

```bash
pynteracta catalogs list --id 5 --id 8
pynteracta catalogs list --id 5 --load-entries
```

Pass the IDs you need: without `--id` the server answers an empty list, whether you log in with a
service account or with Google OAuth2 (verified on the test tenant). The catalog IDs used by a
community's fields are in the `catalog_id` key of the field metadata in
`communities post-definition ID --full --output json`.

### `catalogs entries CATALOG_ID`

List entries for a catalog. Use `--all` to paginate through all pages.

```bash
pynteracta catalogs entries 5
pynteracta catalogs entries 5 --all --page-size 50
pynteracta catalogs entries 5 --label "Eng" --order-by label --order-asc
pynteracta catalogs entries 5 --output json
```

### Writing catalogs and entries

The write commands need admin permissions. Names and labels are maps by language: pass them as
repeatable `LANG=TEXT` pairs (`--name it=Sedi --name en=Sites` → `{"it": "Sedi", "en":
"Sites"}`); a value without `=` or with an empty language exits with code **2** and sends
nothing. `--json FILE|-` gives the full request body; flags win over its keys, and the language
maps are merged one language at a time. Every command sends **one** write and never retries: a
`409` exits with code **9** (`Catalog 5 changed since it was read: fetch it again and retry`).

Catalogs and entries are never removed: `delete` sets the logical `deleted` flag and `restore`
clears it. A disabled catalog disappears from `catalogs list`: asked for by id, the server
answers `400` (`NOT_EXISTS`).

#### `catalogs create`

```bash
pynteracta catalogs create --name it=Sedi --name en=Sites
pynteracta catalogs create --name it=Province --parent 3
```

Table: `catalog_id`, `name`, `parent_catalog_id`, `next_occ_token`.

#### `catalogs edit CATALOG_ID`

A **patch**: Interacta replaces the whole name map on every edit (the languages you omit lose
their text), so the command reads the edit form first and sends back the name map, updated one
language at a time by `--name`, and the parent, replaced by `--parent`. The `deleted` flag is
never sent: use `delete` and `restore`. The concurrency token is the one just read, or
`--occ-token` (the form is read anyway, for the patch).

```bash
pynteracta catalogs edit 5 --name en=Sites          # keeps the other languages
pynteracta catalogs edit 5 --parent 4 --occ-token 8
```

#### `catalogs delete CATALOG_ID` and `catalogs restore CATALOG_ID`

`delete` reads the catalog and asks `Delete catalog 5 "Sedi"? [y/N]` (the `it` name, or the
first language); `--yes` skips the prompt and is required without an interactive terminal (exit
code **2** otherwise). `restore` asks nothing.

```bash
pynteracta catalogs delete 5            # → Catalog 5 deleted
pynteracta catalogs restore 5           # → Catalog 5 restored
pynteracta --output json catalogs delete 5 --yes   # {"catalog_id": 5, "deleted": true}
```

#### `catalogs create-entry CATALOG_ID`

```bash
pynteracta catalogs create-entry 5 --label it=Bologna --external-id BO
pynteracta catalogs create-entry 5 --label it=Imola --parent-entry 10 --parent-entry 11
```

Table: `entry_id`, `catalog_id`, `label`, `external_id`, `next_occ_token`.

#### `catalogs edit-entry CATALOG_ID ENTRY_ID`

A **patch** like `catalogs edit`: Interacta replaces the label map and clears the external id
and the parent entries missing from the request, so the command sends back the label map
(updated by `--label`), the parent entries (replaced as a whole by `--parent-entry`) and the
external id (replaced by `--external-id`).

```bash
pynteracta catalogs edit-entry 5 100 --label en=Bologna
pynteracta catalogs edit-entry 5 100 --external-id BO2
```

#### `catalogs delete-entry CATALOG_ID ENTRY_ID` and `catalogs restore-entry CATALOG_ID ENTRY_ID`

As `delete` and `restore`, with the prompt `Delete entry 100 "Bologna" of catalog 5? [y/N]` and
the messages `Entry 100 of catalog 5 deleted|restored` (`--output json`: `{"catalog_id": 5,
"entry_id": 100, "deleted": …}`).

## `hashtags` commands

List hashtags for a community. Uses the admin endpoint.

### `hashtags list COMMUNITY_ID`

```bash
pynteracta hashtags list 79
pynteracta hashtags list 79 --name engineering
pynteracta hashtags list 79 --include-deleted --all
pynteracta hashtags list 79 --output json
pynteracta hashtags list 79 --export hashtags.csv
```
