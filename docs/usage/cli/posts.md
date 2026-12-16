# Reading posts

The `posts` commands that read: search the posts of a community, open one, see its comments, its
history and what you can do with it. To create and change posts see [Writing posts](posts-write.md)
and [Event posts](events.md).

## Examples

### Search the posts of a community

`--community` is required; find the id with
[`communities list`](communities.md#find-a-community-and-its-fields).

```bash
pynteracta posts list --community 79
```

```text
                             Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃ community_id ┃ creation_ts             ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21281 │ New badge rules           │ 79           │ 2026-10-13 08:00:00 UTC │
│ 21275 │ Evacuation drill: results │ 79           │ 2026-10-07 08:00:00 UTC │
│ 21269 │ Safety procedures Q4      │ 79           │ 2026-10-01 08:00:00 UTC │
└───────┴───────────────────────────┴──────────────┴─────────────────────────┘
```

Narrow the search with the filters, which can be combined:

```bash
pynteracta posts list --community 79 --title drill --created-from 2026-10-01
```

```text
                             Posts (community 79)
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                     ┃ community_id ┃ creation_ts             ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21275 │ Evacuation drill: results │ 79           │ 2026-10-07 08:00:00 UTC │
└───────┴───────────────────────────┴──────────────┴─────────────────────────┘
```

### Count the posts to review

`--count` prints only the number, ready for a script. Here `32` is the id of the workflow state
"In review", taken from
[`communities workflow`](communities.md#find-the-states-of-a-workflow).

```bash
pynteracta posts list --community 79 --workflow-status 32 --count
```

```text
3
```

### Open a post and read its comments

```bash
pynteracta posts get 21269
```

```text
                 Post 21269
┏━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key            ┃ Value                   ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ id             │ 21269                   │
│ title          │ Safety procedures Q4    │
│ community_id   │ 79                      │
│ description    │ In force from January.  │
│ creation_ts    │ 2026-10-01 08:00:00 UTC │
│ last_modify_ts │ 2026-10-01 08:00:00 UTC │
│ comments_count │ 2                       │
│ likes_count    │                         │
│ draft          │ False                   │
│ publication_ts │ 2026-10-01 08:00:00 UTC │
└────────────────┴─────────────────────────┘
```

```bash
pynteracta posts comments 21269
```

```text
                     Comments (post 21269)
┏━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id   ┃ text                        ┃ creation_ts             ┃
┡━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 5501 │ Clear, thank you!           │ 2026-10-02 08:00:00 UTC │
│ 5502 │ The floor plan is attached. │ 2026-10-03 08:00:00 UTC │
└──────┴─────────────────────────────┴─────────────────────────┘
```

### Get the link to a post

```bash
pynteracta posts get 21269 --web-url --fields id,title,web_url
```

```text
                                   Post 21269
┏━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ id    ┃ title                ┃ web_url                                        ┃
┡━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 21269 │ Safety procedures Q4 │ https://interacta.example.it/portal/post/21269 │
└───────┴──────────────────────┴────────────────────────────────────────────────┘
```

### See what you can do with a post

`workflow_operations` lists the transitions you can run, with the id that
[`posts workflow-execute`](posts-write.md#approve-a-post) needs.

```bash
pynteracta posts capabilities 21269
```

```text
                 Capabilities (post 21269)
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

## `posts get`

Fetches a post by ID.

```bash
pynteracta posts get 21269
pynteracta posts get 21269 --web-url --output json
```

The table also shows `draft` (draft or published) and `publication_ts` (publication time, shown
like `creation_ts`). With `--fields` use the raw names: `--fields draft,publicationTimestamp`.

## `posts list`

Lists posts in a community. `--community` is required.

```bash
pynteracta posts list --community 79
pynteracta posts list --community 79 --all --web-url
pynteracta posts list --community 79 --page-size 20 --output json

# Ordering
pynteracta posts list --community 79 --order-by postLastModifyAndCommentTimestamp --desc
pynteracta posts list --community 79 --order-by postTitle --asc
pynteracta posts list --community 79 --order-by postCustomField-1954 --desc --pinned-first

# Text and creator filters
pynteracta posts list --community 79 --title "Incident" --contains-text "CVE-2025"
pynteracta posts list --community 79 --created-by 101 --created-by 102

# Date range (ISO-8601, epoch-ms, or datetime all accepted by the Python API)
pynteracta posts list --community 79 --created-from 2025-01-01T00:00:00+00:00
pynteracta posts list --community 79 --created-from 2025-01-01 --created-to 2025-06-30

# Hashtag, post type, workflow filters
pynteracta posts list --community 79 --hashtag 5 --hashtag 12
pynteracta posts list --community 79 --post-type 1
pynteracta posts list --community 79 --workflow-status 3 --workflow-status 4

# Custom-field filters (COLUMN:TYPEID:VAL[,VAL])
pynteracta posts list --community 79 --field-filter 1411:4:226
pynteracta posts list --community 79 --field-filter "1954:2:1780264800000,1780955999999"
pynteracta posts list --community 79 --field-filter 1957:3:firewall

# Multiple custom-field filters
pynteracta posts list --community 79 \
    --field-filter 1411:4:226,512 \
    --field-filter 1957:3:error

# Workflow screen-field filters (same grammar, targets screenFieldFilters)
pynteracta posts list --community 79 --screen-field-filter 2001:1:7
pynteracta posts list --community 79 \
    --field-filter 1411:4:226 \
    --screen-field-filter 2001:4:7,9

# Personal and pinned filters
pynteracta posts list --community 79 --followed-by-me --only-pinned
pynteracta posts list --community 79 --to-manage --mentioned
pynteracta posts list --community 79 --to-manage-standard-tasks --to-manage-processes

# Description, creator group, modification date range, visibility
pynteracta posts list --community 79 --description "budget" --visibility 1
pynteracta posts list --community 79 --created-by-group 12 --modified-from 2026-01-01
pynteracta posts list --community 79 --hashtag 3 --hashtag 5 --hashtags-and   # AND instead of OR

# Generic passthrough (for long-tail communityPostFilters fields)
pynteracta posts list --community 79 --filter draft_type=1

# Count matching posts (prints just the number), resume from a page token
pynteracta posts list --community 79 --mentioned --count
pynteracta posts list --community 79 --page-size 50 --page-token eyJwYWdlIjoyfQ
```

**Paging flags:**

| Flag | Description |
|---|---|
| `--page-size INT` | Items per page. |
| `--all` | Walk every page. Mutually exclusive with `--page-token` and `--count` (exit 2). |
| `--page-token TEXT` | Fetch one specific page. When the response has a follow-up page, `Next page token: <token>` is printed on **stderr** (suppressed by `--quiet`); stdout stays the plain payload. |
| `--count` | Print **only** the total number of matching items (`totalItemsCount`) and exit 0. All filter flags apply; rendering flags are ignored. Exit 1 if the server returns no total. |

**Ordering flags:**

| Flag | Description |
|---|---|
| `--order-by TEXT` | Sort field (see table below). |
| `--desc / --asc` | Sort direction. Descending is the default; `orderBy` (default `postLastModifyAndCommentTimestamp`) and `orderDesc` are always sent. |
| `--pinned-first / --no-pinned-first` | Pinned posts appear before others. |

Valid `--order-by` values: `postCustomId`, `postTitle`, `postCreatorUser`,
`postCreationTimestamp`, `postLastModifyUser`, `postLastModifyTimestamp`,
`postLastModifyAndCommentTimestamp`, `postViewedByMeTimestamp`, `postModifiedByMeTimestamp`,
`postCommentedByMeTimestamp`, `postScheduledPublication`, `postRecency`,
`postCustomField-{id}`. Invalid values exit with code 6 (`EXIT_VALIDATION`).

**Filter flags:**

| Flag | Description |
|---|---|
| `--title TEXT` | Filter by post title (partial match). |
| `--contains-text TEXT` | Full-text search across title + body. |
| `--created-by INT` | Filter by creator user ID. Repeatable. |
| `--hashtag INT` | Filter by hashtag ID. Repeatable. |
| `--post-type INT` | Filter by post type (1=CUSTOM, 2=EVENTO, 3=QUESTIONARIO). Repeatable. |
| `--workflow-status INT` | Filter by workflow status ID. Repeatable. |
| `--created-from TEXT` | Creation date lower bound (ISO-8601 string or epoch-ms integer). |
| `--created-to TEXT` | Creation date upper bound. |
| `--followed-by-me / --no-followed-by-me` | Only posts followed by the current user. |
| `--to-manage / --no-to-manage` | Only posts the current user needs to manage. |
| `--to-manage-standard-tasks / --no-to-manage-standard-tasks` | Only posts with standard tasks the current user has to manage. |
| `--to-manage-processes / --no-to-manage-processes` | Only posts with workflow transitions the current user has to perform. |
| `--only-pinned / --no-only-pinned` | Only pinned posts. |
| `--description TEXT` | Filter by post description (partial match). |
| `--created-by-group INT` | Filter by creator group ID. Repeatable. |
| `--modified-from TEXT` | Last-modification lower bound (ISO-8601 string or epoch-ms integer). |
| `--modified-to TEXT` | Last-modification upper bound. |
| `--hashtags-and / --no-hashtags-and` | Combine `--hashtag` values with AND (default: OR). |
| `--visibility INT` | Filter by visibility id. |
| `--mentioned / --no-mentioned` | Only posts where the current user is mentioned. |

**Custom-field filter (`--field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Format: `COLUMN_ID:TYPE_ID:VALUE[,VALUE]` — all three segments are required.

| `TYPE_ID` | Operator | `VALUE` |
|---|---|---|
| `1` | EQUAL | single value |
| `2` | INTERVAL | two epoch-ms integers (`from,to`) |
| `3` | LIKE | substring |
| `4` | IN | one or more enum/entity IDs |
| `5` | CONTAINS | single value |
| `6` | IS_NULL_OR_IN | one or more IDs |
| `7` | IS_EMPTY | empty, but the third segment is mandatory: `COLUMN:7:` (trailing colon) |

Tokens that look like integers are coerced to `int`; others remain `str`. The flag is repeatable.
A malformed value (fewer than three segments, or a non-integer `COLUMN`/`TYPE_ID`) exits with
code 1 and names the offending flag; the same applies to `--screen-field-filter`.

**Workflow screen-field filter (`--screen-field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Identical grammar, parser and `TYPE_ID` table as `--field-filter`, but the entries are sent as
`screenFieldFilters` (workflow screen fields) instead of `postFieldFilters` (custom post fields).
The two flags can be combined freely and are both repeatable. Column ids for screen fields are
the workflow screen-field ids defined in the community's post-definition (list them with
`communities workflow COMMUNITY_ID`). Values are passed through without client-side validation,
like `--field-filter`.

**Opt-in validation (`--validate`):**

With `--validate`, the command fetches the community post-definition once and checks every
`--field-filter` / `--screen-field-filter` before sending: the column id must exist (among the
custom fields for `--field-filter`, among the workflow screen fields for
`--screen-field-filter`), the
`TYPE_ID` must match the field type where the pairing is known, and enum parameters must be
valid enum value ids. A failing check exits with code 6 (`EXIT_VALIDATION`) and no list call is
made. Without field filters the flag is a no-op (no extra request).

```bash
pynteracta posts list --community 79 --field-filter 1411:4:226 --validate
```

**Generic passthrough (`--filter KEY=VALUE`):**

For `communityPostFilters` fields not exposed as explicit flags, pass `KEY=VALUE`. The key is
converted from `snake_case` to `camelCase`. Values are typed: `true`/`false` (any case) become
booleans, integer literals become integers, everything else stays a string. Repeatable.

See [Filtering and sorting posts](../../guides/filtering-posts.md) for a complete example-driven guide
including the Python API, custom-field discovery, builder API, and opt-in validation.

## `posts get-by-client-uid`

Fetches a post by its client UID (the `customId` field set by the API consumer).

```bash
pynteracta posts get-by-client-uid MY-UID-001
pynteracta posts get-by-client-uid MY-UID-001 --web-url --output json
```

## `posts capabilities`

Shows per-post capability flags for the authenticated principal (can view, modify, delete,
comment, like, follow, etc.).

```bash
pynteracta posts capabilities 21269
pynteracta posts capabilities 21269 --output json
```

Curated table shows the core flags (`can_view_detail`, `can_modify`, `can_delete`,
`can_view_comment`, `can_add_comment`, `can_edit_like`, `can_edit_follow`). Use `--full` to
expose all flags including `canEditComment`, `canEditWorkflowScreenData`, etc.

## `posts history`

Lists edit/event history entries for a post.

```bash
pynteracta posts history 21269
pynteracta posts history 21269 --all --page-size 50
pynteracta posts history 21269 --output json
```

## `posts global-stream`

Cross-community home feed stream. Returns posts created/modified/touched/deleted across all
communities the principal has access to.

```bash
pynteracta posts global-stream
pynteracta posts global-stream --all
pynteracta posts global-stream --sync-token <token>
```

## `posts community-list`

Lists posts in a community using the `data/community-list/{communityId}` endpoint
(`ListCommunityPostsRequestDTO`). The CLI command exposes **paging only** (`--page-size`,
`--all`) plus `--web-url` and the rendering flags: it has no filter or ordering flags. The
endpoint's own filters (title, description, date ranges, workflow status, …) are reachable from
Python via `client.posts.community_list(community_id, **filters)` or `community_list_raw()`.

**Distinction from `posts list`:** `posts list` calls `data/list/community/{communityId}` with
`ListCommunityPostsFilteredRequestDTO` and is the command with the full filter/sort surface
(curated flags, custom-field filters, `--validate`, `--count`, `--page-token`). Use `posts list`
whenever you need to filter; use `posts community-list` only to page through a community's posts
as the other endpoint returns them.

```bash
pynteracta posts community-list --community 79
pynteracta posts community-list --community 79 --all --page-size 50
pynteracta posts community-list --community 79 --output json
```

## `posts check-visibility`

Checks which of the requested posts are visible to the current principal.
Pass `--with-comments` to also resolve comment visibility per post.

```bash
pynteracta posts check-visibility 21269 21270
pynteracta posts check-visibility 21269 21270 --with-comments
pynteracta posts check-visibility 21269 --output json
```

## `posts comments`

Lists comments for a post.

```bash
pynteracta posts comments 21269
pynteracta posts comments 21269 --all --output json
```
