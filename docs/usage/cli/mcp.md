# MCP commands

The MCP server, locally on stdio or as a network server, and the bridge to the network server.
See the guides: [Local MCP server](../../guides/mcp-server.md) (tools, client configuration, task
writes), [Network MCP server](../../guides/mcp-network-server.md) (running the service) and
[Connecting to the network MCP server](../../guides/mcp-bridge.md) (Claude Code and Claude Desktop).

## Examples

The server is started by the MCP client (Claude Desktop, Claude Code), not by hand: these are the
command lines to put in its configuration.

### Let an assistant read Interacta

Without other options the server only reads, with your identity:

```bash
pynteracta mcp serve --profile work
```

### Let it comment and create tasks in one community

```bash
pynteracta mcp serve --profile work --enable-writes tasks,comments --write-communities 79
```

Add `--dry-run-writes` to try it first: every write shows the request it would send, and sends
nothing.

### Use your organization's network server from Claude Desktop

```bash
pynteracta mcp bridge --url https://mcp.example.org/mcp
```

## `mcp serve`

```bash
pynteracta mcp serve
pynteracta mcp serve --profile work
pynteracta mcp serve --profile work --enable-task-writes
pynteracta mcp serve --profile work --enable-writes comments,posts --write-communities 12 --dry-run-writes
pynteracta --log-level DEBUG --audit-log-file ~/pynteracta-mcp-audit.log mcp serve
```

Starts an MCP server on stdio, acting with the identity of the profile. It is meant to be
launched by an MCP client (Claude Desktop, Claude Code), not used interactively: it reads the
protocol on standard input and stays up until the client closes it.

| Flag | Description |
|---|---|
| `--profile TEXT` | Profile to use (default: the current profile; the global `--profile` works too). |
| `--enable-task-writes` | Also expose `create_task`, `edit_task` and `delete_task`: the same as `--enable-writes tasks`. |
| `--enable-writes TEXT` | Write groups to expose: `tasks`, `comments`, `posts`, `workflow`; comma-separated or repeated. Without it (and without `--enable-task-writes`) the server is read-only. |
| `--write-communities TEXT` | Ids of the communities where writes are allowed; comma-separated or repeated. Required by `comments`, `posts` and `workflow`; when given it applies to tasks too. |
| `--max-writes TEXT` | Maximum writes of all the groups enabled, tasks included (default `20`): per process on stdio, per person on the network. |
| `--dry-run-writes` | Every write tool returns the method, path and body it would send, and sends nothing. |

On stdio the write options are the only way to enable writes: there is no environment variable
or profile setting for them. An unknown group, a community id or a limit that is not a whole
number of at least 1, or `comments`, `posts` or `workflow` without `--write-communities`, exit
with code `2` and name the option. See [Writes](../../guides/mcp-server.md#writes) in the guide.

- Needs the `mcp` extra: without it the command exits with code `2` and names
  `pynteracta[mcp]`.
- An unknown profile or an invalid configuration exits with code `2` before the protocol starts.
- Starting the server makes no network request and never opens the browser: sign in first with
  `auth login --google`.
- Standard output carries the protocol only; logs go to standard error, at every `--log-level`.
- With a service-account profile the server starts and warns on standard error that it acts
  with a technical identity.

### Network server: `--transport http`

```bash
pynteracta mcp serve --transport http \
  --public-url https://mcp.example.org \
  --web-client-id 000000000000-example.apps.googleusercontent.com \
  --client-secret-file /etc/pynteracta/client_secret \
  --server-key-file /etc/pynteracta/server.key
```

Starts the same server over HTTP, acting with the personal identity of whoever signs in through
it with their Google account. The write options above work here too, also as
`PYNTERACTA_MCP_ENABLE_WRITES`, `PYNTERACTA_MCP_WRITE_COMMUNITIES`, `PYNTERACTA_MCP_MAX_WRITES`,
`PYNTERACTA_MCP_DRY_RUN_WRITES` or the keys of `[mcp_server]`, and the write limit is per person. Every setting can also come from a
`PYNTERACTA_MCP_<NAME>` variable or from the `[mcp_server]` table of `config.toml` (precedence:
option > variable > file > default); secrets are given only as files.

| Flag | Description |
|---|---|
| `--transport [stdio\|http]` | `stdio` (default) or `http`. The flags below require `http`: with `stdio` they exit with code `2`. |
| `--host TEXT` | Address to listen on (default `127.0.0.1`). |
| `--port INTEGER` | Port to listen on (default `8765`). |
| `--public-url TEXT` | Public `https` URL of the server, as clients and Google reach it (required). |
| `--web-client-id TEXT` | Id of the organisation's Google OAuth "Web" client (required). |
| `--client-secret-file PATH` | File with the "Web" client secret, mode `600` (required). |
| `--server-key-file PATH` | File with the server key, at least 32 bytes, mode `600` (required). |
| `--state-dir PATH` | Directory of the encrypted server state, mode `700` (default `mcp-server` in the user data directory). |
| `--tls-cert-file PATH`, `--tls-key-file PATH` | TLS certificate and key; without them the server speaks plain HTTP behind a reverse proxy. |
| `--session-idle-timeout FLOAT` | Seconds without calls after which a person's session is closed (default `3600`). |
| `--max-sessions INTEGER` | Sessions kept in memory (default `200`). |
| `--rate-limit INTEGER` | Tool calls per person per minute (default `60`). |
| `--client-registration-ttl INTEGER` | Seconds an MCP client registration lasts after its last token (default `2592000`, 30 days; at most `315360000`, 10 years). |

- Refused at startup with code `2`, before opening the port: a service-account profile,
  invalid write settings, `audit_log_bodies` or `audit_log_raw` in the profile, a non-`https`
  public URL outside `localhost`/`127.0.0.1`, missing settings, secret files missing, empty or
  readable by others, a server key shorter than 32 bytes, a state directory readable by others,
  an incomplete TLS pair, an unknown key in `[mcp_server]`.
- See the [Network MCP server](../../guides/mcp-network-server.md) guide.

## `mcp bridge`

```bash
pynteracta mcp bridge --url https://mcp.example.org/mcp
pynteracta mcp bridge --url https://mcp.example.org/mcp --login-timeout 120
pynteracta mcp bridge --logout --url https://mcp.example.org/mcp
```

A local stdio process that forwards everything to a network MCP server, for clients that start
only local processes (Claude Desktop). It is launched by the MCP client.

| Flag | Description |
|---|---|
| `--url TEXT` | URL of the network MCP server (required). |
| `--login-timeout FLOAT` | Seconds to wait for the sign-in in the browser (default `300`). |
| `--logout` | Remove the bridge's tokens for that server from the system keychain, without network, and exit with `0` (a note says when there was nothing to remove). |

- At the first connection it opens the browser to sign in; its tokens stay in the system
  keychain, in entries bound to the URL. Two bridges started together sign in once.
- Without a system keychain (or with a clear-text file backend) it exits with code `2` before
  speaking the protocol; it never writes tokens to a file.
- Standard output carries the protocol only; logs go to standard error.
- Needs the `mcp` extra: without it the command exits with code `2` and names
  `pynteracta[mcp]`.
- See [Connecting to the network MCP server](../../guides/mcp-bridge.md).
