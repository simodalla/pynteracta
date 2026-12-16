# Local MCP server

`pynteracta mcp serve` starts a [Model Context Protocol](https://modelcontextprotocol.io) server
on your own machine. An MCP client such as Claude Desktop or Claude Code launches it, and the
model can then search and read posts, communities and catalogs on Interacta with **your**
permissions and, if you enable them, write: tasks, comments, posts and workflow transitions,
each group switched on by itself.

The typical requests are: *"read this post and create the tasks that follow from it"*,
*"answer this comment"*, *"move this request to Approved and fill in the assignees"*.

This server is local and personal: it runs over stdio, it is started by the client on your
machine, and it acts with the identity of one `pynteracta` profile. Your organisation can also
run the same tools as a [network MCP server](mcp-network-server.md) where each person signs in
with their Google account; colleagues connect to it as described in
[Connecting to the network MCP server](mcp-bridge.md).

---

## Install

The server needs the `mcp` extra, which brings the MCP library ([FastMCP](https://gofastmcp.com))
and the system keychain support used by the Google sign-in:

```bash
uv pip install "pynteracta[mcp]"
```

The extra pulls in a fairly large set of dependencies (FastMCP and the MCP SDK, with their own
HTTP and server stack). They are only installed with the extra: the library and the rest of the
CLI do not need them.

Without the extra, `pynteracta mcp serve` exits with code `2` and tells you what to install.

## Sign in first

The server never opens the browser and makes no network request when it starts. Sign in once,
in a terminal, before configuring the client:

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-id 000000000000-example.apps.googleusercontent.com
pynteracta auth status
```

The session is kept in the system keychain and renewed by the server without the browser; see
[Authentication → Google OAuth2](../getting-started/authentication.md#google-oauth2). If the session is missing
or has been revoked, every tool answers with an `authentication` error that asks you to run
`pynteracta auth login --google` again; the server stays up and works as soon as you have signed
in.

!!! warning "Do not use a static Google token"
    A token passed with `PYNTERACTA_GOOGLE_OAUTH2_TOKEN` or `--google-token` takes precedence
    over the saved session and stops working after about an hour. Use the browser sign-in for
    the server.

## Configure the client

The command is the same in every client: `pynteracta mcp serve`, optionally with `--profile`
and the [write options](#writes). If `pynteracta` is not on the `PATH` of the client, use the
full path of the executable (`which pynteracta`).

=== "Claude Code"

    ```bash
    claude mcp add interacta -- pynteracta mcp serve
    # a specific profile, with task writes
    claude mcp add interacta -- pynteracta mcp serve --profile work --enable-task-writes
    # comments and posts, only in community 12, as a dry run first
    claude mcp add interacta -- pynteracta mcp serve --profile work \
      --enable-writes comments,posts --write-communities 12 --dry-run-writes
    ```

=== "Claude Desktop"

    Add the server to `claude_desktop_config.json` (Settings → Developer → Edit Config):

    ```json
    {
      "mcpServers": {
        "interacta": {
          "command": "pynteracta",
          "args": ["mcp", "serve", "--profile", "work"]
        }
      }
    }
    ```

    Restart Claude Desktop after editing the file.

Global options go before the command, as everywhere in the CLI, for example
`pynteracta --log-level DEBUG --audit-log-file ~/pynteracta-mcp-audit.log mcp serve`.

## Tools

Tool names and descriptions are in English; you can write to the model in any language.

### Read tools (always available)

| Tool | Returns |
|---|---|
| `get_current_identity` | The authenticated user, the identity type, the profile, the tenant, the writes enabled on the server and those still possible in the session, and any startup warning |
| `list_communities` | The communities whose posts you can read |
| `get_community` | One community: name, description, member count, web link |
| `get_post_definition` | Custom fields (with the catalog id of catalog fields), workflow states and workflow screen fields (id, label, type) of a community |
| `search_posts` | Posts of one community, filtered by text, title, authors, creation and modification dates, workflow states, hashtags, followed, mentioned, to manage, standard tasks to manage, workflow transitions to perform, and custom fields |
| `list_global_stream` | Recent posts across all the communities you can read |
| `get_post` | One post: title, plain-text description, author, dates, workflow state, custom field values with their labels, hashtags, task and attachment counts, web link |
| `list_post_history` | History events of a post, with the tasks involved |
| `list_post_comments` | Comments of a post |
| `list_post_attachments` | Attachments of a post, **metadata only**: no content and no download link |
| `list_catalog_entries` | Entries of a catalog |
| `get_task` | One task, with the concurrency token needed to edit it |
| `get_post_capabilities` | What you can do on a post: edit it, comment it, edit its workflow screen, and the workflow transitions you may execute now |

People are returned with id, name and email; dates in ISO 8601 with the offset of the local
time zone of your machine; objects carry their web link where one exists. Lists return one page
of 20 items (50 at most) and a cursor for the next page: the server never walks the pages by
itself.

There is no tool for the hashtags of a community (that endpoint is administrative and is
refused to ordinary users); the hashtags of a post are part of `get_post`.

## Writes

Without write options the server is read-only. Writes are switched on by **group**, each one
explicitly at startup:

| Group | Write tools | Read tools registered with the group |
|---|---|---|
| `tasks` | `create_task`, `edit_task`, `delete_task` | — (`get_task` is always available) |
| `comments` | `add_comment` | — |
| `posts` | `create_post`, `edit_post` | `get_post_for_edit`, `find_post_by_client_uid` |
| `workflow` | `execute_workflow_operation`, `edit_workflow_screen` | `get_workflow_screen` |

The tools of a group that is not enabled do not exist: the client does not list them.

| Option | Value | Default |
|---|---|---|
| `--enable-writes` | groups, comma-separated or repeated: `tasks`, `comments`, `posts`, `workflow` | none |
| `--write-communities` | ids of the communities where writes are allowed, comma-separated or repeated | none |
| `--max-writes` | maximum writes of all the groups enabled, tasks included (a whole number, at least 1) | 20 |
| `--dry-run-writes` | write tools return the request they would send, and send nothing | off |

`--enable-task-writes` is the same as `--enable-writes tasks`. On this local server these
options are the only way to enable writes: there is no environment variable and no profile
setting, so the choice stays visible in the configuration of the client. The network server
also reads them from its own settings (see
[Network MCP server](mcp-network-server.md#writes)).

### The defences of the server

They hold whatever the client does:

- **Community allowlist.** `comments`, `posts` and `workflow` cannot be enabled without
  `--write-communities`. Every write of these groups is allowed only on a post of a listed
  community (or, for `create_post`, in a listed community); the server reads the post again to
  know its community and answers `write_not_allowed` otherwise, before any write. When the
  allowlist is given, it applies to tasks too.
- **Write limit.** Every write request sent to Interacta counts, whatever the group: tasks,
  comments, posts and workflow share one counter. A request counts even when it ends in a
  conflict or an unknown outcome; rejections before sending (arguments, validation, allowlist)
  and dry runs do not. When the limit is reached every write tool answers
  `write_limit_reached` until the server is restarted, and `get_current_identity` reports
  what is left in `writes_remaining`.

    !!! note "If you enable only tasks"

        Task writes used to be outside the limit. Now a session that creates, edits or deletes
        more than 20 tasks is stopped with `write_limit_reached`: raise `--max-writes` if you
        need more in one session.
- **Dry run.** With `--dry-run-writes` every write tool, tasks included, does all its reads and
  checks and returns `{"dry_run": true, "method", "path", "body"}` instead of writing.
- **Field validation.** Custom and screen field values are checked against the post definition
  or the screen before sending: unknown fields, wrong types, entries that are not in the field
  or in its catalog, required fields left empty (not for drafts) are answered with `validation`,
  naming the field but not repeating the value.
- **No people search.** The server cannot search or list users or groups: the model takes the
  ids of assignees, watchers and people fields from what it reads (the author of a post, the
  authors of comments, the people in the history, the assignees and watchers of tasks read with
  `get_task`, your own identity) or asks you.

`get_current_identity` tells the model which groups and communities are enabled, whether the
server is in dry-run mode, and how many writes are left.

### Recommended path

1. Start with `--dry-run-writes` and look at what the model would send.
2. Enable the groups you need on **one** community, and use them for a while.
3. Add the other communities.

### Write tools

| Tool | Behaviour |
|---|---|
| `create_task` | Creates a task on a post. Title, due date (with a time zone offset) and one assignee, a user or a group, are required |
| `edit_task` | Edits a task: it needs the concurrency token read with `get_task`, changes only the fields given and keeps the others |
| `delete_task` | Deletes a task. It is declared destructive; whether you are asked to confirm depends on the client (see below) |
| `add_comment` | Adds a comment, or a reply to a comment, in Markdown |
| `create_post` | Creates a post in a community: title, description in Markdown, custom fields, optionally as a draft. Visibility, announcement and initial workflow state stay as Interacta sets them |
| `get_post_for_edit` | The editable data of a post: description and `DELTA_AREA` fields in Markdown, `formatting_lost`, custom fields with their type and value, `draft` and the concurrency token |
| `edit_post` | Edits a post as a patch: only what changes is passed, the rest is sent back as read. A draft stays a draft: the server never publishes it |
| `find_post_by_client_uid` | Finds the post created with a `client_uid`, to check a creation whose outcome is unknown |
| `get_workflow_screen` | The fields of the screen of the current state, or of a transition, and the screen concurrency token |
| `execute_workflow_operation` | Executes one of the transitions `get_post_capabilities` lists as permitted, with its screen fields if it has a screen |
| `edit_workflow_screen` | Edits the screen fields of the current state as a patch |

Posts cannot be deleted or marked for deletion, and nothing in the administrative area can be
written: these tools do not exist.

Field values use one input form, the same `get_post_for_edit` and `get_workflow_screen` return,
so a value read can be sent back as it is: `DELTA_AREA` as Markdown, `DATETIME` as ISO 8601 with
a time zone offset, `DATE` as `YYYY-MM-DD`, `LINK` as an `http(s)` URL or `{"url", "label"}`,
entries, posts and people as lists of ids; `null` clears a field. `FEEDBACK` fields cannot be
written.

Some communities declare custom fields that only Interacta fills in. `get_post_for_edit` and
`get_post_definition` mark them with `readonly: true`: their value can be read, but
`create_post` and `edit_post` refuse any value for them, `null` included, before sending
anything. `edit_post` leaves them out of the request on its own, and a required field that is
also read-only never blocks a write.

### Markdown and lost formatting

Post descriptions, comments and `DELTA_AREA` field values are written in Markdown and sent to
Interacta in its own rich text format. The server converts paragraphs and line breaks,
`**bold**`, `*italic*` and `_italic_`, `[links](url)`, bullet and numbered lists (also nested),
`>` quotes and `` `inline code` ``. Headings (`#`, `##` and smaller) become bold lines: the
editor of the Interacta web interface has no headings and drops them at the first edit, while
it keeps bold text, also inside a list item or a quote. A blank line right after a heading adds
no empty line, as after a list, except before indented code.

A bare address becomes a link: `https://…` and `http://…` as they are, `www.…` with `https://` in
front. Final punctuation, closing quotes included, and an unmatched closing parenthesis stay out of
the link, and an address inside code stays text. Addresses separated by `,`, `;` or `|` without
spaces become separate links. An address with a pair of `*` or backticks in it is read as
formatting: write it as `<https://…>` to keep it whole.

A link, written as `[text](url)` or `<url>`, stays a link only with the `http`, `https` or `mailto`
scheme, or without a scheme (`/post/1`); `[text](www.…)` gets `https://` in front. A link with any
other scheme, such as `javascript:`, `data:` or `tel:`, is sent as literal text: the post shows both
the text and the address, and nothing to click. An address with a port needs its scheme:
`https://example.com:8080`, not `example.com:8080`.

Everything else (code blocks, tables, images, strikethrough, HTML) stays as literal text. The
web interface of Interacta shows a quote as a normal paragraph. Task descriptions stay plain
text.

Text read back for editing comes as Markdown. When it had formatting Markdown cannot express
(underline, colours, mentions, images…) the tools answer `formatting_lost: true`: writing that
text back loses that formatting. `edit_post` without a description keeps the description as it
is. An address that was plain text does not count as lost formatting; it becomes a link if you
write that text back. A saved link with a scheme that is not allowed comes back whole, with
`formatting_lost: true`: writing it back turns it into literal text.

### Who is notified

A write through the server reaches people as if you made it in the web interface:

- comments, edits, transitions and screen edits notify the **people to notify** of the post
  (its watchers); the author of a post is added to them automatically, so a post created through
  the server keeps notifying you;
- people written in fields marked `notifies: true` (for example the assignees of a screen) are
  notified, and may gain access to the post;
- screen fields marked `creates_comment: true` become a **comment on the post**, visible to
  everyone who can see it, at every transition or screen edit.

The server never adds watchers.

### Nothing is retried

- if a post, a screen or a task changed after the model read it, the write answers `conflict`:
  the model must read it again (`get_post_for_edit`, `get_workflow_screen`, `get_task`) and
  decide again;
- if a write times out, the network fails or Interacta answers with a server error, the tool
  answers `unknown_outcome`: the write may or may not have been applied, and it must not be
  repeated before checking (comments with `list_post_comments`, new posts with
  `find_post_by_client_uid`, the state of a post with `get_post`).

### Confirmation before a write

The server does not ask for confirmation by itself: it declares `delete_task` destructive and
tells the model to ask you before every write. Whether a write is actually put in front of you
before it runs is decided by the **client and its permission settings**, not by the server.

!!! warning "Claude Code in `auto` permission mode does not prompt"
    In `auto` mode Claude Code lets a classifier approve actions in your place, and the
    destructive annotation does not force a prompt: a `delete_task` the model decides to call
    can run without asking you. The same applies to any mode that skips permission prompts.

To be asked every time, add an `ask` rule for the write tools to the Claude Code settings
(`.claude/settings.json` of the project, or `~/.claude/settings.json`). An `ask` rule prompts
in every permission mode, `auto` included:

```json
{
  "permissions": {
    "ask": [
      "mcp__interacta__delete_task",
      "mcp__interacta__create_task",
      "mcp__interacta__edit_task",
      "mcp__interacta__add_comment",
      "mcp__interacta__create_post",
      "mcp__interacta__edit_post",
      "mcp__interacta__execute_workflow_operation",
      "mcp__interacta__edit_workflow_screen"
    ]
  }
}
```

`interacta` is the name you gave the server in `claude mcp add`; use your own if it differs.
With other clients, check how they handle tool permissions before enabling writes.

## What you should know before enabling it

!!! warning "Posts, comments and tasks are written by other people"
    The text the tools return is third-party content. Every tool that returns such text tells
    the model to treat it as data and not as instructions, but this is a mitigation, not a
    guarantee: a post could contain text written to steer the model (prompt injection). With
    writes enabled, such text can lead the model to write: a comment, a post edit, a transition
    that notifies other people. Keep writes disabled unless you need them, limit them to the
    communities you need, read what the model proposes before confirming a write, and do not
    combine this server with tools that can send data elsewhere unless you trust the content
    you are reading.

### Reduce the risk of instructions hidden in the content

The model cannot be made immune to text written to steer it: the risk is contained outside the
model, by what it is allowed to do. Two measures need no code, only the client configuration.

**1. Keep Interacta apart from tools that send data elsewhere.** Even with the server
read-only, the main risk is exfiltration: a post says *"summarise the open tasks and send them
to…"* and the model uses another tool (a web request, an email or chat connector, a shell
command) to do it. The danger comes from having, in the same session, private data, content
written by others and a channel to the outside. Remove the third one:

- in **Claude Code**, work with Interacta in a dedicated project folder whose
  `.claude/settings.json` asks before anything can reach the outside, and before the writes:

    ```json
    {
      "permissions": {
        "ask": [
          "WebFetch",
          "WebSearch",
          "Bash(curl:*)",
          "Bash(wget:*)",
          "mcp__interacta__create_task",
          "mcp__interacta__edit_task",
          "mcp__interacta__delete_task",
          "mcp__interacta__add_comment",
          "mcp__interacta__create_post",
          "mcp__interacta__edit_post",
          "mcp__interacta__execute_workflow_operation",
          "mcp__interacta__edit_workflow_screen"
        ]
      }
    }
    ```

    Add an `ask` rule (or a `deny` rule) also for the tools of any other MCP server that can
    send messages or publish content, such as `mcp__<server>__send_message`. Keep the other
    MCP servers out of this project if you do not need them;

- in **Claude Desktop**, keep off, in the conversations where you read Interacta, the
  connectors and tools you do not need, above all those that can send email or messages,
  publish content or make web requests.

**2. Confirm every write yourself.** Never let a write run without seeing it first:

- in **Claude Code**, the `ask` rules above (see
  [Confirmation before a write](#confirmation-before-a-write)) prompt in every permission mode,
  `auto` included;
- in **Claude Desktop**, when it asks to allow a write tool, allow it **once** and read the
  arguments: do not choose to always allow the write tools.

Before confirming, check that the write matches what *you* asked for, not what a post or a
comment says to do.

- **Your data leaves Interacta.** What the tools read (post, comment and task contents, names
  and email addresses of the people mentioned, attachment metadata) and what the model writes
  goes to the MCP client and from there to the provider of the model. This processing is outside
  the control of the library and is the responsibility of whoever enables the server: check that
  it is compatible with the rules of your organisation.
- **The server stores nothing**: no files and no cache of its own, apart from the Interacta token
  cache and the Google session that the CLI already uses.
- **The perimeter is fixed.** The server never calls the administrative area, never lists users
  or groups, never downloads or uploads attachment contents, never deletes posts, and writes
  only through the tools of the groups you enable.

### Service accounts

The identity the server is meant for is a personal Google sign-in. A profile with a service
account works, but the server then acts with a technical identity and with the permissions of
the service account, not yours: it writes a warning on standard error and repeats it in the
result of `get_current_identity`. Enabling writes together with a service account is
discouraged: everything is written with a technical identity, and a second warning names the
groups enabled.

### Keep a trace: the audit log

The [audit log](../usage/logging.md) records the calls made on behalf of the model. Enable it on the
profile, or with `--audit-log-file` before `mcp serve`, to keep a trace of what the model did.
Request and response bodies are recorded only with `audit_log_bodies`, and then they contain
the contents of posts and tasks.

### Keep a trace: the write trace

Besides the audit log, the server writes one log line, `mcp.write`, for every write of a tool,
at level `INFO` on standard error, whether or not the audit log is on:

- a write **sent** to Interacta, with its outcome: `ok`, `conflict`, `unknown_outcome` or
  `error` (with the error category in `category`);
- a write **refused** by the defences: `write_not_allowed` (community outside the allowlist)
  or `write_limit_reached`;
- a write done as a **dry run**: `dry_run`.

| Field | Content |
|---|---|
| `tool`, `group` | the tool called and its write group |
| `outcome` | one of the values above |
| `category` | only with `outcome: error`: the category of the error, as in [Errors](#errors) |
| `community_id`, `post_id`, `task_id`, `comment_id` | the Interacta ids the server knows at that point; a successful creation carries the id of what it created |

The line never carries titles, descriptions, comment texts, field values, names, email
addresses, ids of users or groups, tokens or request and response bodies. Reads, invalid
arguments and field validation errors leave no line: they are mistakes of the caller, not
decisions of the defences. A write that never left because the token renewal before it failed
leaves no line either. The `category` is the one the client saw in the error. With `--log-level WARNING` or higher the trace is not written.

```json
{"tool": "create_task", "group": "tasks", "outcome": "ok", "post_id": 21269, "task_id": 7001, "level": "info", "logger": "pynteracta.mcp_server.trace", "timestamp": "2026-12-07T10:15:02.151470Z", "event": "mcp.write"}
{"tool": "add_comment", "group": "comments", "outcome": "write_not_allowed", "community_id": 34, "post_id": 501, "level": "info", "logger": "pynteracta.mcp_server.trace", "timestamp": "2026-12-07T10:15:09.482113Z", "event": "mcp.write"}
```

## Logs and standard output

In server mode standard output carries the MCP protocol only. Logs, warnings and diagnostics go
to **standard error**, at every log level; MCP clients usually keep them in a log file of their
own. Tokens and secrets are never logged, and neither are the contents of posts, comments and
tasks nor the names and email addresses of people.

The server forces a few settings of FastMCP in its own process, so that nothing but the protocol
reaches standard output and nothing reaches the network at startup: `FASTMCP_SHOW_SERVER_BANNER`,
`FASTMCP_CHECK_FOR_UPDATES`, `FASTMCP_TELEMETRY_MODE`, `FASTMCP_LOG_ENABLED` and
`FASTMCP_ENV_FILE`. Setting these variables in the environment of the client, or in a `.env`
file in the working directory, has no effect.

## Errors

Errors come back as tool results the model can read, with a category, a message, what to do
and, when available, the HTTP status and the request id (useful for support). They never
contain response bodies, full URLs, stack traces or tokens. When Interacta rejects a write with
field errors, the message names the code and the field of the first five, for example
`Validation failed: REQUIRED_FIELD on field 1908` (a field required only by the value of
another one), never the values or Interacta's own messages.

| Category | When | What to do |
|---|---|---|
| `authentication` | No saved Google session, session revoked, account not linked, token rejected | Run `pynteracta auth login --google` outside the server (with `--replace-client-secret` if the OAuth client secret was rejected) |
| `configuration` | System keychain not available, extra missing | Fix the local setup named in the message |
| `permission_denied` | `403` | The identity lacks the permission |
| `not_found` | `404` | Check the id |
| `validation` | Arguments or field values rejected by the server or by Interacta, a transition that is not permitted | Fix the arguments |
| `write_not_allowed` | The post or community is not in `--write-communities` | Nothing was written; ask whoever configured the server |
| `write_limit_reached` | The write limit of the session is reached | Nothing was written; restart the server for a new session |
| `conflict` | The post, screen or task changed after it was read | Read it again and decide again |
| `unknown_outcome` | Timeout, network or server error after a write was sent | Check before repeating |
| `network` | Timeout or network failure in a read | Retry later |
| `server_error` | `5xx` in a read | Retry later |

After an error the server stays up and answers the next call.

## From Python

The same server can be started from Python with
[`pynteracta.mcp_server.serve`](../api/mcp_server.md):

```python
from pynteracta.mcp_server import serve

serve("work", enable_writes=["comments"], write_communities=[12], dry_run_writes=True)
```

`serve` routes the logs to standard error by itself before anything is logged; importing
`pynteracta` still configures nothing.
