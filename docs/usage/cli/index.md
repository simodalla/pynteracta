# CLI Reference { #cli-reference }

`pynteracta` works with Interacta from the terminal: it searches and writes posts, manages tasks,
users and groups, and saves the results to a file. This page lists all the commands; each links to
its own page, which opens with examples.

Every command has the same form: the global options go before the command, its own options after.

```text
pynteracta [GLOBAL OPTIONS] GROUP COMMAND [ARGUMENTS] [OPTIONS]
```

Add `--help` at any level to see what is available: `pynteracta --help`, `pynteracta posts --help`,
`pynteracta posts list --help`.

## First commands { #first-commands }

If you have not signed in yet, start from [Sign-in and profiles](access.md). Then find a community,
list its posts and open one:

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

For tasks that need several commands see the [CLI recipes](../../examples/cli-recipes.md).

!!! note "How to read the examples"
    Names, ids and addresses in the examples are invented: replace them with yours. The output is
    what the command writes on standard output; log lines and warnings go to standard error and are
    not shown.

## All the commands { #all-the-commands }

### Global options and output { #global-options }

| Command | What it does |
|---|---|
| [Global options](output.md#global-options) | Tenant, profile, timeout, logs: they go before the command. |
| [`--output`](output.md#output-format){ #output-format } | Table, JSON or YAML. |
| [`--full`](output.md#-full-emit-all-dto-fields){ #-full-emit-all-dto-fields } | All the fields. |
| [`--fields`](output.md#-fields-csv-emit-selected-fields){ #-fields-csv-emit-selected-fields } | Only the fields you choose. |
| [`--full` / `--fields`](output.md#mutual-exclusion){ #mutual-exclusion } | They cannot be used together. |
| [`--web-url`](output.md#interaction-with-output-and-web-url){ #interaction-with-output-and-web-url } | How the output options combine. |
| [`--export`](output.md#-export-path-write-output-to-a-file){ #-export-path-write-output-to-a-file } | Save to a CSV, JSON, YAML or Parquet file. |
| [`--export-format`](output.md#-export-format-csvjsonyamlparquet-explicit-format-override){ #-export-format-csvjsonyamlparquet-explicit-format-override } | Choose the file format yourself. |

### Sign-in: `auth` { #auth }

| Command | What it does |
|---|---|
| [`auth login`](access.md#auth-login){ #auth-login } | Sign in with a service account or with Google. |
| [`auth whoami`](access.md#auth-whoami){ #auth-whoami } | Show the account you are signed in with. |
| [`auth status`](access.md#auth-status){ #auth-status } | Show the active profile, without network calls. |
| [`auth logout`](access.md#auth-logout){ #auth-logout } | Remove the saved token and session. |

### Profiles: `config` { #config }

| Command | What it does |
|---|---|
| [`config set`](access.md#config-set){ #config-set } | Save a setting in a profile. |
| [`config get`](access.md#config-get){ #config-get } | Show one setting. |
| [`config list`](access.md#config-list){ #config-list } | Show the profiles and their settings. |
| [`config use-profile`](access.md#config-use-profile){ #config-use-profile } | Choose the current profile. |
| [`config add-profile`](access.md#config-add-profile){ #config-add-profile } | Add a profile. |
| [`config remove-profile`](access.md#config-remove-profile){ #config-remove-profile } | Remove a profile. |

### Users: `users` { #users }

| Command | What it does |
|---|---|
| [`users list`](users.md#users-list){ #users-list } | Search and filter users (admin). |
| [`users me`](users.md#users-me){ #users-me } | Your account record. |
| [`users profile`](users.md#users-profile){ #users-profile } | Your People profile. |
| [`users get-for-edit`](users.md#users-get-for-edit){ #users-get-for-edit } | The editable data of a user (admin). |
| [`users create`](users.md#users-create){ #users-create } | Create a user (admin). |
| [`users edit`](users.md#users-edit-user_id){ #users-edit-user_id } | Edit a user (admin). |
| [`users edit-credentials`](users.md#users-edit-credentials-user_id){ #users-edit-credentials-user_id } | Add or remove sign-in methods (admin). |
| [`users delete`](users.md#users-delete-user_id){ #users-delete-user_id } | Delete a user (admin). |

### Groups: `groups` { #groups-commands }

| Command | What it does |
|---|---|
| [`groups list`](groups.md#groups-list){ #groups-list } | Search groups. |
| [`groups members`](groups.md#groups-members-group_id){ #groups-members-group_id } | List the members of a group. |
| [`groups get`](groups.md#groups-get-group_id){ #groups-get-group_id } | Detail of a group. |
| [`groups create`](groups.md#groups-create){ #groups-create } | Create a group. |
| [`groups edit`](groups.md#groups-edit-group_id){ #groups-edit-group_id } | Edit name, email and visibility. |
| [`groups edit-members`](groups.md#groups-edit-members-group_id){ #groups-edit-members-group_id } | Add and remove members. |
| [`groups delete`](groups.md#groups-delete-group_id){ #groups-delete-group_id } | Delete a group. |

### Reading posts: `posts` { #posts }

| Command | What it does |
|---|---|
| [`posts list`](posts.md#posts-list){ #posts-list } | Search, filter and sort the posts of a community. |
| [`posts get`](posts.md#posts-get){ #posts-get } | Open a post. |
| [`posts get-by-client-uid`](posts.md#posts-get-by-client-uid){ #posts-get-by-client-uid } | Open a post by the id you gave it. |
| [`posts comments`](posts.md#posts-comments){ #posts-comments } | List the comments. |
| [`posts history`](posts.md#posts-history){ #posts-history } | List the changes. |
| [`posts capabilities`](posts.md#posts-capabilities){ #posts-capabilities } | What you can do with a post. |
| [`posts check-visibility`](posts.md#posts-check-visibility){ #posts-check-visibility } | Which posts you can see. |
| [`posts global-stream`](posts.md#posts-global-stream){ #posts-global-stream } | The latest posts of every community. |
| [`posts community-list`](posts.md#posts-community-list){ #posts-community-list } | All the posts of a community, without filters. |

### Writing posts: `posts` { #writing-posts }

| Command | What it does |
|---|---|
| [`posts create`](posts-write.md#posts-create-community_id){ #posts-create-community_id } | Create a post. |
| [`posts edit`](posts-write.md#posts-edit-post_id){ #posts-edit-post_id } | Edit a post. |
| [`posts edit-custom-data`](posts-write.md#posts-edit-custom-data-post_id){ #posts-edit-custom-data-post_id } | Change only the custom fields. |
| [`posts copy`](posts-write.md#posts-copy-post_id){ #posts-copy-post_id } | Copy a post into a new one. |
| [`posts edit-watchers`](posts-write.md#posts-edit-watchers-post_id){ #posts-edit-watchers-post_id } | Add and remove watchers. |
| [`posts edit-attachments`](posts-write.md#posts-edit-attachments-post_id){ #posts-edit-attachments-post_id } | Add, replace and remove attachments. |
| [`posts delete`](posts-write.md#posts-delete-post_id-and-posts-mark-erasable-post_id){ #posts-delete-post_id-and-posts-mark-erasable-post_id } | Delete a post. |
| [`posts mark-erasable`](posts-write.md#posts-delete-post_id-and-posts-mark-erasable-post_id) | Delete a post and mark it for erasure. |
| [`posts comment`](posts-write.md#posts-comment-post_id){ #posts-comment-post_id } | Add a comment. |
| [`posts get-for-create`](posts-write.md#posts-get-for-create-posts-get-for-edit-posts-get-for-copy){ #posts-get-for-create-posts-get-for-edit-posts-get-for-copy } | The data for a new post. |
| [`posts get-for-edit`](posts-write.md#posts-get-for-create-posts-get-for-edit-posts-get-for-copy) | The data for an edit. |
| [`posts get-for-copy`](posts-write.md#posts-get-for-create-posts-get-for-edit-posts-get-for-copy) | The data for a copy. |
| [`posts workflow-screen`](posts-write.md#workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen){ #workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen } | The screen of a workflow state or transition. |
| [`posts workflow-execute`](posts-write.md#workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen) | Run a workflow transition. |
| [`posts workflow-edit-screen`](posts-write.md#workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen) | Edit the screen of the current state. |

### Event posts: `posts` { #writing-event-posts }

| Command | What it does |
|---|---|
| [`posts create-event`](events.md#posts-create-event-community_id){ #posts-create-event-community_id } | Create an event. |
| [`posts edit-event`](events.md#posts-edit-event-post_id){ #posts-edit-event-post_id } | Edit an event. |
| [`posts copy-event`](events.md#posts-copy-event-post_id){ #posts-copy-event-post_id } | Copy an event into a new one. |
| [`posts participate`](events.md#posts-participate-post_id-yesmaybeno){ #posts-participate-post_id-yesmaybeno } | Answer an invitation. |
| [`posts get-event-for-create`](events.md#posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy){ #posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy } | The data for a new event. |
| [`posts get-event-for-edit`](events.md#posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy) | Date, place and the other data of an event. |
| [`posts get-event-for-copy`](events.md#posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy) | The data for a copy. |

### Communities: `communities` { #communities-commands }

| Command | What it does |
|---|---|
| [`communities list`](communities.md#communities-list){ #communities-list } | The communities where you can post. |
| [`communities list-by-view-post`](communities.md#communities-list-by-view-post){ #communities-list-by-view-post } | The communities whose posts you can see. |
| [`communities details`](communities.md#communities-details-community_id){ #communities-details-community_id } | Detail of a community. |
| [`communities details-bulk`](communities.md#communities-details-bulk){ #communities-details-bulk } | Detail of several communities. |
| [`communities post-definition`](communities.md#communities-post-definition-community_id){ #communities-post-definition-community_id } | The custom fields of the posts. |
| [`communities post-definitions`](communities.md#communities-post-definitions){ #communities-post-definitions } | The custom fields of several communities. |
| [`communities workflow`](communities.md#communities-workflow-community_id){ #communities-workflow-community_id } | States, transitions and fields of the workflow. |

### Catalogs: `catalogs` { #catalogs-commands }

| Command | What it does |
|---|---|
| [`catalogs list`](communities.md#catalogs-list){ #catalogs-list } | Catalogs, by id. |
| [`catalogs entries`](communities.md#catalogs-entries-catalog_id){ #catalogs-entries-catalog_id } | The entries of a catalog. |
| [Writing rules](communities.md#writing-catalogs-and-entries){ #writing-catalogs-and-entries } | Languages, permissions and conflicts (admin). |
| [`catalogs create`](communities.md#catalogs-create){ #catalogs-create } | Create a catalog. |
| [`catalogs edit`](communities.md#catalogs-edit-catalog_id){ #catalogs-edit-catalog_id } | Edit a catalog. |
| [`catalogs delete`](communities.md#catalogs-delete-catalog_id-and-catalogs-restore-catalog_id){ #catalogs-delete-catalog_id-and-catalogs-restore-catalog_id } | Disable a catalog. |
| [`catalogs restore`](communities.md#catalogs-delete-catalog_id-and-catalogs-restore-catalog_id) | Enable it again. |
| [`catalogs create-entry`](communities.md#catalogs-create-entry-catalog_id){ #catalogs-create-entry-catalog_id } | Add an entry. |
| [`catalogs edit-entry`](communities.md#catalogs-edit-entry-catalog_id-entry_id){ #catalogs-edit-entry-catalog_id-entry_id } | Edit an entry. |
| [`catalogs delete-entry`](communities.md#catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id){ #catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id } | Disable an entry. |
| [`catalogs restore-entry`](communities.md#catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id) | Enable it again. |

### Hashtags: `hashtags` { #hashtags-commands }

| Command | What it does |
|---|---|
| [`hashtags list`](communities.md#hashtags-list-community_id){ #hashtags-list-community_id } | The hashtags of a community. |

### Attachments: `attachments` { #attachments-commands }

| Command | What it does |
|---|---|
| [`attachments list`](attachments.md#attachments-list){ #attachments-list } | The attachments of a post. |
| [`attachments get`](attachments.md#attachments-get-attachment_id){ #attachments-get-attachment_id } | Detail of an attachment. |
| [`attachments check-visibility`](attachments.md#attachments-check-visibility-attachment_id){ #attachments-check-visibility-attachment_id } | Which attachments you can see. |
| [`attachments upload`](attachments.md#attachments-upload-path){ #attachments-upload-path } | Upload a file to attach later. |

### Tasks: `tasks` { #tasks-commands }

| Command | What it does |
|---|---|
| [`tasks get`](tasks.md#tasks-get-task_id){ #tasks-get-task_id } | Open a task. |
| [`tasks create`](tasks.md#tasks-create-post_id){ #tasks-create-post_id } | Create a task on a post. |
| [`tasks edit`](tasks.md#tasks-edit-task_id){ #tasks-edit-task_id } | Edit a task. |
| [`tasks delete`](tasks.md#tasks-delete-task_id){ #tasks-delete-task_id } | Delete a task. |

### Administration: `admin-manage` { #admin-manage-commands }

| Command | What it does |
|---|---|
| [`admin-manage workspace`](admin-manage.md#admin-manage-workspace-workspace_id){ #admin-manage-workspace-workspace_id } | The editable data of a workspace. |
| [`admin-manage edit-workspace`](admin-manage.md#admin-manage-edit-workspace-workspace_id){ #admin-manage-edit-workspace-workspace_id } | Edit name, members, roles and images. |
| [`admin-manage catalog`](admin-manage.md#admin-manage-catalog-catalog_id){ #admin-manage-catalog-catalog_id } | The editable data of a catalog. |
| [`admin-manage catalog-entry`](admin-manage.md#admin-manage-catalog-entry-catalog_id-entry_id){ #admin-manage-catalog-entry-catalog_id-entry_id } | The editable data of an entry. |
| [`admin-manage user-credentials`](admin-manage.md#admin-manage-user-credentials-user_id){ #admin-manage-user-credentials-user_id } | The sign-in methods of a user. |

### MCP server: `mcp` { #mcp-commands }

| Command | What it does |
|---|---|
| [`mcp serve`](mcp.md#mcp-serve){ #mcp-serve } | Start the MCP server on this computer. |
| [`mcp serve --transport http`](mcp.md#network-server-transport-http){ #network-server-transport-http } | Start the network server. |
| [`mcp bridge`](mcp.md#mcp-bridge){ #mcp-bridge } | Connect a local client to the network server. |

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Generic CLI error (bad args, I/O) |
| 2 | Configuration error |
| 3 | Authentication error |
| 4 | Permission denied |
| 5 | Not found |
| 6 | Validation error |
| 7 | Transport error |
| 8 | Server error |
| 9 | Conflict: the resource changed since it was read (`409`, `occToken` mismatch) — fetch it again and retry |
| 10 | Unexpected internal error |
| 11 | Upload rejected by the storage (`--attach`, `attachments upload`, `posts edit-attachments`, `posts create-event/edit-event/copy-event --cover`, `admin-manage edit-workspace --cover/--logo`): nothing was written |
