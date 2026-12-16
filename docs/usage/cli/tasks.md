# Working with tasks

A task always belongs to a post. These commands read, create, edit and delete one.

## Examples

### Assign a task with a deadline

`21269` is the post, `1099` the id of the person who has to do it.

```bash
pynteracta tasks create 21269 --title "Update the floor plan" \
    --assignee-user 1099 --priority 2 --expiration 2026-12-31T18:00
```

```text
     Task 7002 created on post 21269
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key        ┃ Value                     ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id         │ 7002                      │
│ post_id    │ 21269                     │
│ title      │ Update the floor plan     │
│ state      │ 0                         │
│ priority   │ 2                         │
│ expiration │ 2026-12-31T18:00:00+01:00 │
│ assignee   │ Luca Bianchi              │
└────────────┴───────────────────────────┘
```

### Look at a task

```bash
pynteracta tasks get 7002
```

```text
                   Task 7002
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                ┃ Value                   ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id                 │ 7002                    │
│ post_id            │ 21269                   │
│ title              │ Update the floor plan   │
│ state              │ 0                       │
│ priority           │ 2                       │
│ description        │ The east stairs moved.  │
│ attachments_count  │ 0                       │
│ creation_timestamp │ 2026-10-01 08:00:00 UTC │
└────────────────────┴─────────────────────────┘
```

### Change the priority

```bash
pynteracta tasks edit 7002 --priority 1
```

```text
            Task 7002 updated
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key        ┃ Value                     ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id         │ 7002                      │
│ post_id    │ 21269                     │
│ title      │ Update the floor plan     │
│ state      │ 0                         │
│ priority   │ 1                         │
│ expiration │ 2026-12-31T18:00:00+01:00 │
│ assignee   │ Luca Bianchi              │
└────────────┴───────────────────────────┘
```

### Create a task with sub-tasks

Lists do not fit in a flag: send the whole request as JSON, here from standard input.

```bash
echo '{"title": "Prepare the drill", "subTasks": [{"description": "Book the room"}, {"description": "Warn the staff"}]}' \
    | pynteracta tasks create 21269 --json - --assignee-user 1099 --expiration 2026-12-31T18:00
```

## How the task commands work

A task belongs to a post (`post_id`); `--web-url` links to the **parent post**, since tasks have no
page of their own in the web application.

The default table shows curated fields: `id`, `post_id`, `title`, `state`, `priority`,
`description` (truncated `descriptionPlainText`), `attachments_count`, `creation_timestamp`.
`descriptionDelta` (Quill rich-text JSON) and survey payloads (`surveyData`,
`surveyDataCommentsInfo`) are accessible only via `--full` or `--fields`.

## `tasks get TASK_ID`

Fetch a single task by ID.

```bash
pynteracta tasks get 7001
pynteracta tasks get 7001 --output json
pynteracta tasks get 7001 --output json --full
pynteracta tasks get 7001 --web-url        # includes parent-post URL
pynteracta tasks get 7001 --fields id,title,state
pynteracta tasks get 7001 --export tasks.csv
```

`creation_timestamp` renders as a UTC datetime string in table output and as epoch-ms in
JSON/YAML, consistently with `posts get`.

**`state` vs `currentWorkflowState`:** `state` is an integer code representing the task lifecycle
(open/closed/etc.). `currentWorkflowState` is the post's workflow state DTO and is only shown
with `--full`.

## `tasks create POST_ID`

Create a task on a post. Simple fields come from flags; sub-tasks and attachments (references to
files the server already knows) come from `--json FILE`, or `--json -` to read the body from
stdin. Flags override the keys of the JSON body. **Only the fields you give are sent.**

```bash
pynteracta tasks create 21269 --title "Prepare the quarterly report" --priority 2 \
    --assignee-user 1042 --watcher-user 1042 --watcher-user 1099 \
    --expiration 2026-12-31T18:00 --timezone Europe/Rome
pynteracta tasks create 21269 --json body.json            # full request body from a file
echo '{"title": "From stdin", "subTasks": [{"description": "Step 1"}]}' \
    | pynteracta tasks create 21269 --json -
pynteracta tasks create 21269 --title T --output json --full   # whole response, nextOccToken included
```

| Option | Request field |
|---|---|
| `--title` | `title` |
| `--description` | `descriptionPlainText` |
| `--expiration`, `--timezone` | `expiration` (`{datetime, timezone}`) |
| `--priority` | `priority` |
| `--assignee-user`, `--assignee-group` | `assigneeUserId`, `assigneeGroupId` |
| `--watcher-user`, `--watcher-group` (repeatable) | `watcherUserIds`, `watcherGroupIds` |
| `--client-uid` | `clientUid` |
| `--attach PATH` (repeatable) | `attachments` (uploaded file, after those of `--json`) |
| `--json FILE\|-` | any field of `CreateTaskRequestDTO` (unknown keys are rejected) |

`--expiration` is an ISO 8601 date-time. Without an offset it is read in the `--timezone` zone
(IANA name, default `Europe/Rome`); with an explicit offset (`2026-12-31T18:00+01:00`) the value
is sent in UTC. The default table shows `id`, `post_id`, `title`, `state`, `priority`,
`expiration`, `assignee`; `--output json --full` returns the whole server response.

## `tasks edit TASK_ID`

Edit a task. Same flags as `tasks create`, plus `--remove-watcher-user` and `--remove-watcher-group`
(`--watcher-*` add watchers, `--remove-watcher-*` remove them). `--attach PATH` uploads a file and
adds it (`addAttachments`); a failed upload exits with code **11** and the task is not changed.

The command behaves like a **patch**: the fields you do not mention keep their value. Interacta's
edit endpoint replaces the whole task and clears whatever is missing from the request (and rejects
a task without assignee or expiration), so the command reads the task first and sends back its
title, rich-text description, expiration, priority, assignee and sub-tasks, overridden by `--json`
and then by the flags. `--description` replaces the rich-text description with plain text.
Sub-tasks sent back this way are re-created by the server with new ids. Watchers and attachments
are not resent: they have their own add/remove semantics.

```bash
pynteracta tasks edit 7001 --title "Review quarterly report (updated)"
pynteracta tasks edit 7001 --occ-token 3 --priority 1          # send token 3 instead of the one read
pynteracta tasks edit 7001 --watcher-user 1099 --remove-watcher-user 1042
```

Interacta protects edits with an optimistic concurrency token (`occToken`). The command uses the
token it reads; `--occ-token N` sends `N` instead (the read still happens, to keep the other
fields). If the task changed since it was read, the server answers `409` and the command exits
with code **9** and the message `The resource changed since it was read (occToken mismatch): fetch
it again and retry.` The command never retries on its own.

## `tasks delete TASK_ID`

Delete a task. The task is read first and its id and title shown in a confirmation prompt
(`Delete task 7001 "Review quarterly report"? [y/N]`). `--yes` (`-y`) skips the prompt. Without an
interactive terminal `--yes` is **required**: the command refuses (exit code 2) and nothing is
deleted.

```bash
pynteracta tasks delete 7001                 # interactive confirmation
pynteracta tasks delete 7001 --yes           # scripts
pynteracta tasks delete 7001 -y --output json   # {"task_id": 7001, "post_id": 21269}
```
