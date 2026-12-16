# Admin forms and workspaces

For administrators: the editable data of workspaces, catalogs and user credentials, and the edit
of a workspace.

## Examples

### Look at a workspace

```bash
pynteracta admin-manage workspace 88
```

```text
            Workspace 88
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Key                 ┃ Value      ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ id                  │ 88         │
│ name                │ Operations │
│ admin_users_count   │ 3          │
│ member_users_count  │ 25         │
│ admin_groups_count  │ 1          │
│ member_groups_count │ 4          │
└─────────────────────┴────────────┘
```

### Add a person to a workspace

```bash
pynteracta admin-manage edit-workspace 88 --add-user 1107
```

```text
        Workspace 88 updated
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┓
┃ Key                 ┃ Value      ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━┩
│ id                  │ 88         │
│ name                │ Operations │
│ admin_users_count   │ 3          │
│ member_users_count  │ 26         │
│ admin_groups_count  │ 1          │
│ member_groups_count │ 4          │
│ occ_token           │ 17         │
└─────────────────────┴────────────┘
```

### Save the state before a change

Keep a copy of the whole form, to compare it or to restore a value later:

```bash
pynteracta admin-manage workspace 88 --full --export workspace-88.json
```

```text
Wrote 1 record to workspace-88.json (json)
```

## How the admin commands work

Admin-only **read-form** helpers: each fetches the editable state of an entity (the
`GET admin/manage/.../edit` endpoints) together with an `occToken` for the write operations. The
user credentials are written with `users edit-credentials`, catalogs and entries with the
`catalogs` write commands, the workspace with `admin-manage edit-workspace`.

`occToken` is **not** shown in the default table of the read commands; it is reachable via
`--full` or `--fields occToken`, in every output format. There is no `--web-url`
flag on these commands (they are admin forms, not user-facing pages).

## `admin-manage workspace WORKSPACE_ID`

```bash
pynteracta admin-manage workspace 88
pynteracta admin-manage workspace 88 --output json --full
pynteracta admin-manage workspace 88 --fields id,name
```

Default table: `id`, `name`, `admin_users_count`, `member_users_count`, `admin_groups_count`,
`member_groups_count`. The editable `contentData` block (name/description/members) is shown with `--full`.

## `admin-manage catalog CATALOG_ID`

```bash
pynteracta admin-manage catalog 5
pynteracta admin-manage catalog 5 --output json
```

Default table: `id`, `name` (i18n map), `deleted`, `community_associations_count`.

## `admin-manage catalog-entry CATALOG_ID ENTRY_ID`

```bash
pynteracta admin-manage catalog-entry 5 100
pynteracta admin-manage catalog-entry 5 100 --output json --full
```

Default table: `id`, `label` (i18n map), `external_id`, `deleted`, `parents_count`.

## `admin-manage user-credentials USER_ID`

```bash
pynteracta admin-manage user-credentials 1042
pynteracta admin-manage user-credentials 1042 --output json
```

Default table: `has_google_credentials`, `has_microsoft_credentials`, `has_custom_credentials`,
`custom_username`, `custom_active`. The full per-provider configuration is shown with `--full`; `occ_token`
is the token for `users edit-credentials --occ-token`.

## `admin-manage edit-workspace WORKSPACE_ID`

Edit a workspace: name, description, members, roles, cover image and logo.

```bash
pynteracta admin-manage edit-workspace 88 --add-user 1042 --remove-group 7
pynteracta admin-manage edit-workspace 88 --name "Operations" --description it="Spazio operazioni"
pynteracta admin-manage edit-workspace 88 --add-user-role 1042=4 --remove-role-association 9
pynteracta admin-manage edit-workspace 88 --cover cover.png --logo logo.png
```

The command is a **patch**: Interacta requires the name on every edit (`400 REQUIRED_FIELD`
otherwise), so it reads the edit form first and sends back the name, the translations and the
description as read, updated by `--name`, `--description LANG=TEXT` (repeatable) and `--json`
(maps merged one language at a time), together with the members and roles you add or remove.
`--add-user-role USER_ID=ROLE_ID` and `--add-group-role GROUP_ID=ROLE_ID` are repeatable; a
malformed pair exits with code **2**. Translations of the name go through `--json`. Without any
option and without `--json` the command exits with code **2** and sends nothing.

`--cover PATH` and `--logo PATH` upload the files first (in this order, with the mechanism of
`attachments upload`) and stop at the first failed upload with exit code **11**, before the edit
is sent. The concurrency token is the one just read, or `--occ-token`. After the edit the form
is read again and shown, because the edit response has no member counts (if that read fails,
the edit stays done: a warning, the edit response and exit code 0).

Table: `id`, `name`, `admin_users_count`, `member_users_count`, `admin_groups_count`,
`member_groups_count`, `occ_token`. `409` → exit code **9** with `Workspace 88 changed since it
was read: fetch it again and retry`; nothing is retried.
