# Writing posts

Create, edit, copy, delete and comment **custom posts**, and drive their workflow. The rules
common to all these commands are in [How the write commands work](#how-the-write-commands-work).

## Examples

### Create a post with custom fields

`--custom-data` takes `FIELD_ID=VALUE`. Ids and allowed values come from
[`communities post-definition`](communities.md#find-a-community-and-its-fields).

```bash
pynteracta posts create 79 --title "Evacuation drill: spring" \
    --description "In force from March." --custom-data 1411=300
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

### Change only the title

```bash
pynteracta posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
```

```text
                Post 21269 updated
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                         ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21269                         │
│ community_id   │ 79                            │
│ title          │ Safety procedures Q4 (rev. 2) │
│ visibility     │ 2                             │
│ current_state  │ In review                     │
│ next_occ_token │ 6                             │
└────────────────┴───────────────────────────────┘
```

### Add a comment

```bash
pynteracta posts comment 21269 --text "Read and approved"
```

```text
    Comment 5503 added to post 21269
┏━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key         ┃ Value                   ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id          │ 5503                    │
│ creator     │ Maria Rossi             │
│ text        │ Read and approved       │
│ creation_ts │ 2026-10-15 08:00:00 UTC │
└─────────────┴─────────────────────────┘
```

### Approve a post

Run a workflow transition. Its id (`12` here) is in the `workflow_operations` of
[`posts capabilities`](posts.md#see-what-you-can-do-with-a-post).

```bash
pynteracta posts workflow-execute 21269 12
```

```text
 Workflow operation 12 executed on
             post 21269
┏━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃ Key                   ┃ Value    ┃
┡━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ new_state             │ Approved │
│ permitted_operations  │          │
│ can_edit_screen_data  │ False    │
│ post_data_has_changed │ True     │
└───────────────────────┴──────────┘
```

### Delete a post from a script

In a terminal the command asks for confirmation; `--yes` skips the question. After that the post
can no longer be read.

```bash
pynteracta posts delete 21275 --yes
```

```text
Post 21275 deleted
```

## How the write commands work

Create, edit, copy, delete and comment **custom posts**, and drive their workflow. Every write
command sends one request and never retries: a `409` (`occToken` mismatch) exits with code **9**
and the message `Post POST_ID changed since it was read: fetch it again and retry.` Simple fields
come from flags; the full request body (attachments, non-scalar values) from `--json FILE`, or
`--json -` for stdin. Flags override the keys of the JSON body. `--attach PATH` (repeatable, on
`create`, `comment`, `edit` and `copy`) uploads a file and attaches it, after the attachments of
`--json`; the uploads happen in order before the write, and the first one that fails stops the
command with exit code **11** and nothing is written.

`--custom-data FIELD_ID=VALUE` and `--screen-data FIELD_ID=VALUE` are repeatable; `true`/`false`
and integers are typed, anything else is a string (use `--json` for lists and objects). They are
merged **field by field**: flags over `--json` over the values read from the server. Values read
from the server that reference catalog entries, users or groups are sent back **as ids** (the
server returns them as objects but only accepts ids); values from flags and `--json` are sent as
given, so write references as ids there too (`--json` with `{"customData": {"2003": [89]}}`).
Rich-text (delta) fields read from the server are sent back unchanged; a new value for a delta
field must be a **Quill delta** JSON, because `deltaAreaFormat` applies to every delta field of the
request. Plain text is possible only with `--json` and `"deltaAreaFormat": 2`, and then every delta
field sent must be plain text too.
`--description` (and `--text` for comments) sends plain text (`descriptionFormat` / `commentFormat`
`2`); use `--json` for a Quill delta. `--scheduled-publication` is an ISO 8601 date-time read in
the `--timezone` zone (IANA name, default `Europe/Rome`) unless it has an offset.

## `posts create COMMUNITY_ID`

```bash
pynteracta posts create 79 --title "Safety procedures Q4" --description "In force from January." \
    --custom-data 1411=226 --custom-data 1413=true --watcher-user 1042 --visibility 1
pynteracta posts create 79 --title Draft --draft --scheduled-publication 2026-12-31T18:00
pynteracta posts create 79 --json body.json --announcement
```

| Option | Request field |
|---|---|
| `--title` | `title` |
| `--description` | `description` + `descriptionFormat: 2` |
| `--custom-data ID=VALUE` (repeatable) | `customData` |
| `--watcher-user` (repeatable) | `watcherUserIds` |
| `--visibility` | `visibility` (`1` private, `2` public) |
| `--announcement` | `announcement` (always sent, `false` by default) |
| `--draft` | `draft` |
| `--scheduled-publication`, `--timezone` | `scheduledPublication` (`{datetime, timezone}`) |
| `--workflow-init-state` | `workflowInitStateId` |
| `--client-uid` | `clientUid` (find the post again with `posts get-by-client-uid`) |
| `--attach PATH` (repeatable) | `attachments` (uploaded file, after those of `--json`) |
| `--json FILE\|-` | any field of `CreateCustomPostRequest` (unknown keys are rejected) |

The table shows `id`, `community_id`, `title`, `visibility`, `current_state`, `next_occ_token`. A
custom value the server rejects exits with code **6** and prints the server's detail.

## `posts edit POST_ID`

Same flags as `posts create` except `--announcement` and `--client-uid`, plus
`--remove-watcher-user` (`--watcher-user` adds watchers) and `--occ-token`. The command is a
**patch**: it reads the post (`post-data-for-edit`) and sends back its title, rich-text
description, custom data and visibility, overridden by `--json` and then by the flags.
`--description` replaces the description with plain text. A draft stays a draft: when the post
as read is a draft the command sends `draft: true` (Interacta would otherwise publish it), and a
scheduled draft keeps its scheduled publication; to publish it, pass `--json` with
`{"draft": false}`. `--attach PATH` uploads a file and
adds it (`addAttachments`). `--occ-token N` sends `N` instead of the token just read (the read
still happens, to keep the other fields).

Custom fields the community declares read-only are not sent back, because Interacta would refuse
the whole edit. To find them the command also reads the post definition, and if that read fails it
stops without writing. A read-only field you give with `--custom-data` or `--json` is sent as it
is, and Interacta decides.

```bash
pynteracta posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
pynteracta posts edit 21269 --custom-data 1411=300 --remove-watcher-user 1042
pynteracta posts edit 21269 --occ-token 5 --visibility 2
```

## `posts edit-custom-data POST_ID`

Changes only the custom fields: the custom data as read are sent back with the fields given by
`--custom-data` or `--json` replaced (one of the two is required).

Read-only custom fields are left out as in `posts edit`.

```bash
pynteracta posts edit-custom-data 21269 --custom-data 1411=300
```

## `posts copy POST_ID`

Copies a post into a new one: same flags as `posts create` except `--client-uid`, plus
`--occ-token`. The post is read (`post-data-for-copy`) and its title, description, custom data,
visibility and announcement flag are copied unless overridden; `--attach PATH` adds an uploaded
file to the copy (`addAttachments`). The table shows the **new** post.

Read-only custom fields are left out as in `posts edit`. When one of them had a value the copy
still succeeds, and a warning on standard error names the fields without their values:
`Read-only fields not copied: 1412 (Ticket).` With `--quiet` there is no warning.

```bash
pynteracta posts copy 21269 --title "Safety procedures Q1"
```

## `posts edit-watchers POST_ID`

```bash
pynteracta posts edit-watchers 21269 --add 1099 --remove 1042
pynteracta posts edit-watchers 21269 --add 1099 --output json   # {"post_id", "added_user_ids", "removed_user_ids"}
```

At least one of `--add` and `--remove` is required.

## `posts edit-attachments POST_ID`

Adds, replaces or removes the attachments of a post in one request (no `occToken` needed).
`--add PATH` uploads a file and attaches it; `--update ID=PATH` uploads `PATH` as a **new
version** of attachment `ID` (the server keeps the id, bumps the version and takes the new file
name); `--remove ID` removes an attachment. All three are repeatable and at least one is
required (exit code 2 otherwise). Files are uploaded first, in order: if one is rejected the
command exits with code **11** and the post is not changed.

```bash
pynteracta posts edit-attachments 21269 --add minutes.pdf
pynteracta posts edit-attachments 21269 --update 9466=report-v2.pdf --remove 9470
```

The table shows `post_id`, `added` and `updated` (as `id name`) and `removed_ids`;
`--output json --full` returns the whole response.

## `posts delete POST_ID` and `posts mark-erasable POST_ID`

`delete` removes the post; `mark-erasable` removes it and marks it for future physical erasure.
After either command the post is no longer readable (`404`). Both print the id of the post you
asked for (the server answers `postId: 0` to `mark-erasable`).
Both read the post first and ask for confirmation with its id and title
(`Delete post 21269 "Safety procedures Q4"? [y/N]`). `--yes` (`-y`) skips the prompt; without an
interactive terminal `--yes` is **required** (exit code 2, nothing is deleted).

```bash
pynteracta posts delete 21269
pynteracta posts mark-erasable 21269 --yes --output json   # {"post_id": 21269}
```

## `posts comment POST_ID`

```bash
pynteracta posts comment 21269 --text "Read and approved"
pynteracta posts comment 21269 --text "Agreed" --parent 5501 --client-uid reply-1
```

`--text` or `--json` is required. `--attach PATH` (repeatable) uploads files and attaches them
to the comment. The table shows `id`, `creator`, `text`, `creation_ts`.

```bash
pynteracta posts comment 21269 --text "Signed copy attached" --attach signed.pdf
```

## `posts get-for-create`, `posts get-for-edit`, `posts get-for-copy`

Show the data the server prepares for a creation form (`posts get-for-create COMMUNITY_ID`), an
edit (`posts get-for-edit POST_ID`) or a copy (`posts get-for-copy POST_ID`). The edit and copy
tables start with `occ_token`, the concurrency token the write needs. `--no-attachments` skips
the attachments; `--output json --full` returns the whole response.

```bash
pynteracta posts get-for-edit 21269
pynteracta posts get-for-copy 21269 --no-attachments --output json --full
```

## Workflow: `posts workflow-screen`, `posts workflow-execute`, `posts workflow-edit-screen`

`posts capabilities POST_ID` lists the permitted transitions (`workflow_operations`, as
`ID name`). `posts workflow-screen POST_ID [--operation ID]` shows the screen of the current state,
or of a transition, with its `screen_occ_token` and one row per field (`screen_data.<id>`).

```bash
pynteracta posts workflow-screen 21269 --operation 12
pynteracta posts workflow-execute 21269 12                         # transition without a screen
pynteracta posts workflow-execute 21269 12 --screen-data 5=approved
pynteracta posts workflow-edit-screen 21269 --screen-data 5=reviewed
```

`workflow-execute` without screen data sends an empty body and reads nothing. With
`--screen-data` or `--json` it reads the transition's screen first, sends back its data with your
fields replaced and the `screen_occ_token` just read; `--screen-occ-token N` sends `N` instead.
`workflow-edit-screen` does the same on the screen of the current state.
