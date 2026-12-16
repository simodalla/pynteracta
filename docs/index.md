# pynteracta

> *pynteracta is an unofficial third-party Python client for the Interacta™ platform by
> Dinova S.r.l. / Maggioli S.p.A. It is neither sponsored nor endorsed by the vendor.*

`pynteracta` is a Python 3.12+ library and CLI providing a Pythonic, type-safe interface to the
Interacta REST API (`external_v2`). It is synchronous, with full read access and a write surface
that grows one resource group at a time; the current version and its contents are listed in the
[changelog](https://github.com/simodalla/pynteracta/blob/main/CHANGELOG.md).

## What's included

- **Authentication** — service-account RS512 JWT assertion with token lifecycle and file/memory
  cache (POSIX `0o600`/`0o700` enforcement), and Google OAuth2: sign in once from the
  browser (`auth login --google`, with the `pynteracta[google]` extra; the session stays in the
  system keychain and is renewed automatically) or exchange a Google access token you already
  hold.
- **Reusable Google login** — other packages can reuse the Google sign-in for their own
  Google services, with their own scopes and their own entries in the system keychain,
  through a [public, stable interface](getting-started/authentication.md#using-the-google-login-from-another-package).
- **Read resources** — `auth`, `users`, `posts`, `communities`, `catalogs`, `attachments`,
  `tasks`, `groups`, `hashtags`, `admin_manage` (manage/edit forms). Each response is wrapped in a
  hand-written facade with a `.raw` escape hatch to the generated DTO.
- **Write operations** — `tasks` create, edit and delete; custom `posts` create, edit, copy,
  custom data, watchers, attachments, delete and mark-as-erasable, comments and workflow
  transitions and screen data; event posts create, edit, copy (dates, time zone, location,
  invitees, cover) and the answer to the invitation; admin `users` create, edit, delete and
  credentials; admin `groups` create, edit, delete and members; admin `catalogs` and catalog
  entries create, edit, logical delete and restore; the admin workspace edit (name,
  description, members, roles, cover and logo). In the library (explicit kwargs plus `*_raw`
  variants) and in the CLI (`tasks create|edit|delete`,
  `posts create|edit|copy|comment|delete|workflow-execute|…`,
  `posts create-event|edit-event|copy-event|participate`,
  `users create|edit|edit-credentials|delete`, `groups create|edit|edit-members|delete`,
  `catalogs create|edit|delete|restore` and their `*-entry` variants, `admin-manage
  edit-workspace`, with confirmation for destructive commands). Optimistic concurrency is
  surfaced as `ConcurrencyError` / exit code `9`; a write that fails with an unknown outcome is
  never retried automatically.
- **Attachment upload** — `client.attachments.upload()` sends a file to the tenant's storage
  and returns a reference that post, comment and task writes accept; in the CLI `--attach` on
  the write commands, `attachments upload` and `posts edit-attachments`.
- **Local MCP server** — `pynteracta mcp serve` (with the `pynteracta[mcp]` extra) lets an MCP
  client such as Claude Desktop or Claude Code search and read posts, communities and catalogs
  with your own permissions and, with the write groups you switch on, write tasks, comments,
  posts and workflow transitions, only in the communities you allow, with a write limit and a
  dry-run mode. It runs on your machine over stdio; see the [guide](guides/mcp-server.md).
- **Network MCP server** — the same tools over HTTP in your organisation's network, with the
  write groups its operator enables
  (`pynteracta mcp serve --transport http`): each person signs in with their own Google account
  through the server, which acts with their permissions; Claude Code connects directly, Claude
  Desktop through the local `pynteracta mcp bridge`. See the
  [operator guide](guides/mcp-network-server.md) and the [guide for colleagues](guides/mcp-bridge.md).
- **Filtering & sorting** — curated kwargs and CLI flags for posts and users, custom-field and
  workflow screen-field filters, a label-based filter builder, opt-in validation against the
  community post-definition.
- **Lazy pagination** — `iterate*()` helpers fetch pages on demand; the CLI offers `--all`,
  `--page-token` and `--count`.
- **4-level configuration** — built-in defaults → config file profiles → `PYNTERACTA_*` env vars →
  CLI flags.
- **Structured logging** with token redaction, plus an opt-in API call audit log.
- **Typer CLI** with `table` / `json` / `yaml` output, `--full` / `--fields` selection, `--web-url`
  deep links and `--export` to csv/json/yaml/parquet.

## What's out of scope for now

- An MCP server reachable from the internet; deleting posts, marking them for deletion and the
  admin area through MCP.
- Async client, alternate auth methods (Microsoft OAuth2, username/password), automatic
  retry/backoff — tracked under *Deferred / future* in the roadmap, no target version.
- Strict-semver 1.0.

## Quick links

- [Quickstart](getting-started/quickstart.md) — up and running in 5 minutes.
- [CLI Reference](usage/cli/index.md) — all commands, flags and exit codes, with examples.
- [CLI recipes](examples/cli-recipes.md) — complete jobs from the terminal.
- Guides — [Filtering and sorting posts](guides/filtering-posts.md),
  [Filtering and sorting users](guides/filtering-users.md),
  [Local MCP server](guides/mcp-server.md), [Network MCP server](guides/mcp-network-server.md),
  [Connecting to the network MCP server](guides/mcp-bridge.md).
- [Authentication](getting-started/authentication.md), [Configuration](getting-started/configuration.md),
  [Audit Logging](usage/logging.md), [URL Construction](usage/urls.md).
- [API Reference](api/client.md) — auto-rendered module docs, one page per resource.
- [Testing](development/testing.md) and [Development Workflow](development/development-workflow.md).
