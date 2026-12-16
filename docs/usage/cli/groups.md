# Groups and members

List groups, their members, and fetch group detail. `groups get` uses the
`admin/manage/groups/{groupId}/edit` endpoint (returns members + `occToken`).
`--web-url` on `groups get` deep-links to the admin group page.

## Examples

### See the groups and who belongs to them

```bash
pynteracta groups list
```

```text
                                   Groups
┏━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━┓
┃ id  ┃ name        ┃ email             ┃ members_count ┃ visible ┃ deleted ┃
┡━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━┩
│ 201 │ QA          │ qa@example.it     │ 2             │ True    │ False   │
│ 202 │ Safety team │ safety@example.it │ 5             │ True    │ False   │
└─────┴─────────────┴───────────────────┴───────────────┴─────────┴─────────┘
```

```bash
pynteracta groups members 201
```

```text
                  Members of group 201
┏━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┓
┃ id   ┃ first_name ┃ last_name ┃ email                ┃
┡━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━┩
│ 1042 │ Maria      │ Rossi     │ m.rossi@example.it   │
│ 1099 │ Luca       │ Bianchi   │ l.bianchi@example.it │
└──────┴────────────┴───────────┴──────────────────────┘
```

### Replace a member

Add and remove in a single request. Find the user ids with
[`users list`](users.md#find-the-id-of-a-user).

```bash
pynteracta groups edit-members 201 --add 1107 --remove 1099
```

```text
   Members of group 201 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value         ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━┩
│ group_id       │ 201           │
│ name           │ QA            │
│ email          │ qa@example.it │
│ visible        │ True          │
│ members_count  │ 2             │
│ next_occ_token │ 6             │
└────────────────┴───────────────┘
```

## `groups list`

```bash
pynteracta groups list
pynteracta groups list --filter engineering
pynteracta groups list --order-by name --order-asc --all
pynteracta groups list --status 1 --status 2 --workspace 10   # repeatable filters
pynteracta groups list --web-url                              # adds the admin group URL
pynteracta groups list --output json
```

Sort is via `order_type_id` internally; valid `--order-by` values: `name`, `email`.
`--status INT` (→ `statusFilter`) and `--workspace INT` (→ `workspaceIds`) are repeatable.
`--filter TEXT` here is the **full-text** filter on name and email, not the generic
`KEY=VALUE` passthrough available on `posts list` / `users list`.

## `groups members GROUP_ID`

```bash
pynteracta groups members 201
pynteracta groups members 201 --all --page-size 50
pynteracta groups members 201 --output json
```

## `groups get GROUP_ID`

```bash
pynteracta groups get 201
pynteracta groups get 201 --web-url     # includes admin group URL
pynteracta groups get 201 --output json --full
```

`occ_token` is the concurrency token for `groups edit` and `groups edit-members` (shown as `occToken` with
`--full` or `--fields`). `creation_timestamp` renders as a UTC datetime string in table output and as epoch-ms in
JSON/YAML, consistently with `posts get`.

## `groups create`

Create a group. **Only the fields you give are sent.**

```bash
pynteracta groups create --name QA --email qa@tenant.example.com --member 1042 --member 1099
pynteracta groups create --name "Service accounts" --system      # visible: false
pynteracta groups create --json body.json --output json --full
```

| Option | Request field |
|---|---|
| `--name`, `--email`, `--external-id` | `name`, `email`, `externalId` |
| `--visible` / `--system` | `visible` (`true` = usable in mentions, `false` = system group) |
| `--member ID` (repeatable) | `memberIds` |
| `--json FILE\|-` | any field of `CreateGroupRequestDTO` (unknown keys are rejected) |

The default table shows `group_id`, `name`, `email`, `visible`, `members_count`, `next_occ_token`.

## `groups edit GROUP_ID`

Edit a group. Same flags as `groups create` except `--member`: the members are changed with
`groups edit-members`, never here.

The command behaves like a **patch**: the fields you do not mention keep their value. Interacta's
edit endpoint requires `name` and clears the email, external id and visibility that are missing
from the request, so the command reads the edit form first and sends back its name, email,
external id, visibility **and the member list as read**, overridden by `--json` and then by the
flags. `--json` with `memberIds` replaces the whole list.

```bash
pynteracta groups edit 201 --name "QA team"
pynteracta groups edit 201 --system --occ-token 6     # send token 6 instead of the one read
```

`409` → exit code **9** with `Group 201 changed since it was read: fetch it again and retry`; the
command never retries on its own.

## `groups edit-members [GROUP_ID]`

Add and remove members. With a `GROUP_ID`, `--add ID` and `--remove ID` (repeatable, at least one)
change that group, with the token read from its edit form or the one of `--occ-token` (then
nothing is read):

```bash
pynteracta groups edit-members 201 --add 1042 --add 1099 --remove 1007
pynteracta groups edit-members 201 --add 1042 --occ-token 6
```

Without a `GROUP_ID`, `--json FILE|-` edits several groups in one request
(`EditMultipleGroupsMembersRequestDTO`: `groupMembers`, one `{id, occToken, addUserIds,
deleteUserIds}` per group). The server answers `200` with the groups that succeeded and those
that were changed in the meantime; the output has one row per group with `result` = `success` or
`concurrency_error`, and the command exits with code **9** if any group is in conflict. Nothing is
retried.

```bash
pynteracta groups edit-members --json members.json
pynteracta groups edit-members --json members.json --output json
```

The default table shows `group_id`, `name`, `members_count`, `next_occ_token` (the token returned
by the server, valid for the next members edit) and, in bulk, `result`.

## `groups delete GROUP_ID`

Delete a group. The group is read first and its id and name shown in a confirmation prompt
(`Delete group 201 "QA"? [y/N]`). `--yes` (`-y`) skips the prompt; without an interactive
terminal it is **required** (exit code 2, nothing deleted).

```bash
pynteracta groups delete 201
pynteracta groups delete 201 --yes --output json   # {"group_id": 201}
```
