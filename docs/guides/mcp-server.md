# Local MCP server

`pynteracta mcp serve` starts a [Model Context Protocol](https://modelcontextprotocol.io) server
on your own machine. An MCP client such as Claude Desktop or Claude Code launches it, and the
model can then search and read posts, communities and catalogs on Interacta with **your**
permissions and, if you enable it, create, edit and delete tasks.

The typical request is: *"read this post and create the tasks that follow from it"*.

This server is local and personal: it runs over stdio, it is started by the client on your
machine, and it acts with the identity of one `pynteracta` profile. Your organisation can also
run the same tools, read-only, as a [network MCP server](mcp-network-server.md) where each
person signs in with their Google account; colleagues connect to it as described in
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
[Authentication → Google OAuth2](../authentication.md#google-oauth2). If the session is missing
or has been revoked, every tool answers with an `authentication` error that asks you to run
`pynteracta auth login --google` again; the server stays up and works as soon as you have signed
in.

!!! warning "Do not use a static Google token"
    A token passed with `PYNTERACTA_GOOGLE_OAUTH2_TOKEN` or `--google-token` takes precedence
    over the saved session and stops working after about an hour. Use the browser sign-in for
    the server.

## Configure the client

The command is the same in every client: `pynteracta mcp serve`, optionally with `--profile`
and `--enable-task-writes`. If `pynteracta` is not on the `PATH` of the client, use the full
path of the executable (`which pynteracta`).

=== "Claude Code"

    ```bash
    claude mcp add interacta -- pynteracta mcp serve
    # a specific profile, with task writes
    claude mcp add interacta -- pynteracta mcp serve --profile work --enable-task-writes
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
| `get_post_definition` | Custom fields (with the catalog id of catalog fields) and workflow states of a community |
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

### Task writes (only with `--enable-task-writes`)

| Tool | Behaviour |
|---|---|
| `create_task` | Creates a task on a post. Title, due date (with a time zone offset) and one assignee, a user or a group, are required |
| `edit_task` | Edits a task: it needs the concurrency token read with `get_task`, changes only the fields given and keeps the others |
| `delete_task` | Deletes a task. It is declared destructive; whether you are asked to confirm depends on the client (see below) |

Without the flag the three tools do not exist: the client does not list them. The flag is the
only way to enable them: there is no environment variable and no profile setting, so the choice
stays visible in the configuration of the client.

The server cannot list users or groups: the model takes the ids of assignees and watchers from
what it reads (the author of a post, the authors of comments, the users in the history, your
own identity) or asks you.

Nothing is retried automatically:

- if the task changed after the model read it, `edit_task` answers `conflict`: the model must
  read the task again and decide again;
- if a write times out, the network fails or Interacta answers with a server error, the tool
  answers `unknown_outcome`: the write may or may not have been applied, and it must not be
  repeated before checking the task.

### Confirmation before a write

The server does not ask for confirmation by itself: it declares `delete_task` destructive and
tells the model to ask you before creating, editing or deleting a task. Whether a write is
actually put in front of you before it runs is decided by the **client and its permission
settings**, not by the server.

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
      "mcp__interacta__edit_task"
    ]
  }
}
```

`interacta` is the name you gave the server in `claude mcp add`; use your own if it differs.
With other clients, check how they handle tool permissions before enabling task writes.

## What you should know before enabling it

!!! warning "Posts, comments and tasks are written by other people"
    The text the tools return is third-party content. Every tool that returns such text tells
    the model to treat it as data and not as instructions, but this is a mitigation, not a
    guarantee: a post could contain text written to steer the model (prompt injection). Keep
    task writes disabled unless you need them, read what the model proposes before confirming
    a write, and do not combine this server with tools that can send data elsewhere unless you
    trust the content you are reading.

### Reduce the risk of instructions hidden in the content

The model cannot be made immune to text written to steer it: the risk is contained outside the
model, by what it is allowed to do. Two measures need no code, only the client configuration.

**1. Keep Interacta apart from tools that send data elsewhere.** Even with the server
read-only, the main risk is exfiltration: a post says *"summarise the open tasks and send them
to…"* and the model uses another tool (a web request, an email or chat connector, a shell
command) to do it. The danger comes from having, in the same session, private data, content
written by others and a channel to the outside. Remove the third one:

- in **Claude Code**, work with Interacta in a dedicated project folder whose
  `.claude/settings.json` asks before anything can reach the outside, and before the task
  writes:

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
          "mcp__interacta__delete_task"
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
- in **Claude Desktop**, when it asks to allow `create_task`, `edit_task` or `delete_task`,
  allow it **once** and read the arguments: do not choose to always allow the write tools.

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
  or groups, never downloads or uploads attachment contents, and writes nothing but tasks.

### Service accounts

The identity the server is meant for is a personal Google sign-in. A profile with a service
account works, but the server then acts with a technical identity and with the permissions of
the service account, not yours: it writes a warning on standard error and repeats it in the
result of `get_current_identity`. Enabling task writes together with a service account is
discouraged and produces a second warning.

### Keep a trace: the audit log

The [audit log](../logging.md) records the calls made on behalf of the model. Enable it on the
profile, or with `--audit-log-file` before `mcp serve`, to keep a trace of what the model did.
Request and response bodies are recorded only with `audit_log_bodies`, and then they contain
the contents of posts and tasks.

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
contain response bodies, full URLs, stack traces or tokens.

| Category | When | What to do |
|---|---|---|
| `authentication` | No saved Google session, session revoked, account not linked, token rejected | Run `pynteracta auth login --google` outside the server (with `--replace-client-secret` if the OAuth client secret was rejected) |
| `configuration` | System keychain not available, extra missing | Fix the local setup named in the message |
| `permission_denied` | `403` | The identity lacks the permission |
| `not_found` | `404` | Check the id |
| `validation` | Arguments rejected by the server or by Interacta | Fix the arguments |
| `conflict` | The task changed after it was read | Read it again with `get_task` |
| `unknown_outcome` | Timeout, network or server error after a write was sent | Check the task before repeating |
| `network` | Timeout or network failure in a read | Retry later |
| `server_error` | `5xx` in a read | Retry later |

After an error the server stays up and answers the next call.

## From Python

The same server can be started from Python with
[`pynteracta.mcp_server.serve`](../api/mcp_server.md):

```python
from pynteracta.mcp_server import serve

serve("work", enable_task_writes=False)
```

`serve` routes the logs to standard error by itself before anything is logged; importing
`pynteracta` still configures nothing.
