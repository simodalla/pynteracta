# Network MCP server

`pynteracta mcp serve --transport http` runs the same MCP server as the
[local one](mcp-server.md), but over HTTP, inside your organisation's network. Colleagues use
Interacta from Claude **with their own permissions** without installing or configuring
pynteracta and without ever receiving the OAuth client secret: each person signs in with their
own Google account through the server, and the server acts with that person's identity.

This page is for whoever runs the service. Colleagues read
[Connecting to the network MCP server](mcp-bridge.md).

!!! warning "Not meant for the internet"
    The network server is designed for an internal network, behind TLS. It is not meant to be
    reachable from the internet (claude.ai on the web, mobile apps).

!!! note "A decision of the organisation"
    Through the server, the tools read posts, comments, tasks, names and emails from the tenant
    with each person's permissions, and that data reaches the person's MCP client and the model
    provider behind it, exactly as with the local server. Enabling the network server is a
    decision of the organisation about that processing, not of the single person.

!!! warning "Content written by others"
    The posts and comments the server returns can contain text written to steer the model. The
    main risk is that the model sends what it read elsewhere with another tool and, with writes
    enabled, that it writes because a post asks for it. Share with your colleagues the client
    settings in
    [Reduce the risk of instructions hidden in the content](mcp-server.md#reduce-the-risk-of-instructions-hidden-in-the-content).

---

## What it does

- **The same tools as the local server**, with the same arguments, results and errors: the read
  tools always, and the [write groups](#writes) you enable for everyone.
- **Personal identity only**: the server is an OAuth resource server and a proxy to Google for
  the organisation's OAuth "Web" client (scopes `openid` and `email`). A profile with a service
  account is rejected at startup.
- **No allow-list**: anyone with an account of the organisation's Google Workspace can sign in
  (the OAuth app is "Internal"); what they see is decided by their permissions on Interacta.
- **One session per person**, in memory: an Interacta client and token cache per person. A
  person's token never serves another person's request. A person's calls run one at a time,
  calls of different people run in parallel.

## Install

The network server and the [bridge](mcp-bridge.md) are part of the same `mcp` extra as the local
server:

```bash
uv pip install "pynteracta[mcp]"
```

Linux is the recommended system for the service: on Windows the permission checks on the secret
files and on the state directory are not applied (the server says so in a warning).

## Before you start

### 1. A host name and TLS

Google accepts the OAuth redirect only on `https` and on a name with a public domain. Give the
server a name under a domain you own (for example `mcp.example.org`), resolved by your
internal DNS to the server's address, and a certificate for that name.

TLS can be terminated:

- **by the server itself**, with `--tls-cert-file` (the full chain: certificate and
  intermediates) and `--tls-key-file`. Clients then connect to the server directly, so it must
  listen on the network interface (`--host 0.0.0.0`, or the internal address) instead of the
  default `127.0.0.1`. An unprivileged user cannot listen on port `443`: either use another
  port (for example `--port 8443`, and put it in the public URL and in the redirect URI) or
  grant the capability in the service unit (`AmbientCapabilities=CAP_NET_BIND_SERVICE`); or
- **by a reverse proxy** in front of it (nginx, Caddy, Traefik…), with the server listening in
  plain HTTP on `127.0.0.1`. The proxy must forward the original `Host` header: the server
  accepts only requests for the host of its public URL.

The **public URL** is the address clients and Google use, for example
`https://mcp.example.org`. A plain `http://` public URL is accepted only on `localhost` and
`127.0.0.1`, for tests.

### 2. The OAuth "Web" client

In the Google Cloud console of the organisation, create an OAuth client of type **Web
application** (not "Desktop", which the local sign-in uses), in an app of type **Internal**.
Authorised redirect URI:

```text
https://mcp.example.org/auth/callback
```

Write down the client id; the client secret goes in a file (next step).

### 3. Secrets, in files only

The server reads three secrets, **only from files** readable by the service user alone
(mode `600`): there is no option, environment variable or `config.toml` key that accepts a
secret's value.

| Secret | Setting | Notes |
|---|---|---|
| Client secret of the "Web" client | `client_secret_file` | As shown by the console |
| Server key | `server_key_file` | At least 32 random bytes |
| TLS private key | `tls_key_file` | Only with TLS in the server |

Create the server key with standard tools:

```bash
openssl rand -out /etc/pynteracta/server.key 32
chmod 600 /etc/pynteracta/server.key
```

The **server key** is the only material from which the server derives, with distinct labels,
the encryption key of its state, the signing key of the tokens it issues to clients and the
key of the opaque person id in the logs. It is never derived from the client secret: rotating
the client secret keeps the state readable.

### 4. The state directory

The server keeps the OAuth proxy state (client registrations, people's Google refresh tokens,
tokens issued to clients, consent choices) in files under the **state directory**, encrypted
with a key derived from the server key. Default: `mcp-server` in pynteracta's user data
directory. The directory must have mode `700`; if it is missing the server creates it so.

Thanks to this state, people keep working across restarts and upgrades of the server without
signing in again.

## Settings

Every setting can be given as an option of `mcp serve`, as an environment variable
`PYNTERACTA_MCP_<NAME>`, or as a key of the `[mcp_server]` table of `config.toml`, with
precedence option > variable > file > default.

| Setting | Option | Default |
|---|---|---|
| `profile` | `--profile` | the current profile |
| `host` | `--host` | `127.0.0.1` |
| `port` | `--port` | `8765` |
| `public_url` | `--public-url` | required |
| `web_client_id` | `--web-client-id` | required |
| `client_secret_file` | `--client-secret-file` | required |
| `server_key_file` | `--server-key-file` | required |
| `state_dir` | `--state-dir` | `mcp-server` in the user data directory |
| `tls_cert_file`, `tls_key_file` | `--tls-cert-file`, `--tls-key-file` | none: plain HTTP |
| `session_idle_timeout` | `--session-idle-timeout` | `3600` seconds |
| `max_sessions` | `--max-sessions` | `200` |
| `rate_limit` | `--rate-limit` | `60` tool calls per person per minute |
| `client_registration_ttl` | `--client-registration-ttl` | `2592000` seconds (30 days); at most `315360000` (10 years) |
| `enable_writes` | `--enable-writes` | none: read-only |
| `write_communities` | `--write-communities` | none |
| `max_writes` | `--max-writes` | `20` writes per person, tasks included |
| `dry_run_writes` | `--dry-run-writes` | `false` |

From the profile the server takes only the tenant address, base path, API version and timeout;
the profile's credentials are not used.

```toml
[profiles.tenant]
base_url = "https://interacta.example.it"
auth_method = "google_oauth2"

[mcp_server]
profile = "tenant"
public_url = "https://mcp.example.org"
web_client_id = "000000000000-example.apps.googleusercontent.com"
client_secret_file = "/etc/pynteracta/client_secret"
server_key_file = "/etc/pynteracta/server.key"
state_dir = "/var/lib/pynteracta/mcp-server"
```

An unknown key in `[mcp_server]` stops the server at startup; the other CLI commands ignore the
table.

## Writes

Without write settings the network server is read-only. The write groups, the community
allowlist, the limit and the dry run work as on the [local server](mcp-server.md#writes); here
they are decided by whoever runs the service and hold for everyone who signs in, each person
writing with their own permissions on Interacta. They are given like the other settings:

| Setting | Variable | In `[mcp_server]` |
|---|---|---|
| `enable_writes` | `PYNTERACTA_MCP_ENABLE_WRITES=comments,posts` | `enable_writes = ["comments", "posts"]` |
| `write_communities` | `PYNTERACTA_MCP_WRITE_COMMUNITIES=12,13` | `write_communities = [12, 13]` |
| `max_writes` | `PYNTERACTA_MCP_MAX_WRITES=10` | `max_writes = 10` |
| `dry_run_writes` | `PYNTERACTA_MCP_DRY_RUN_WRITES=true` (only `true` or `false`) | `dry_run_writes = true` |

`--enable-task-writes` is accepted too and is the same as `tasks`. `comments`, `posts` and
`workflow` need `write_communities`: without it the server does not start.

The write limit covers every group enabled, tasks included, with one counter. It is counted
**per person**, in memory: it starts again after
`session_idle_timeout` without any tool call from that person, so a model that keeps calling
stays blocked until the person pauses. Closing a person's session to make room for others, a
client reconnecting or the bridge signing in again do not reset it; restarting the server does.

Before enabling writes for everyone, read the warnings of the local server on
[content written by others](mcp-server.md#what-you-should-know-before-enabling-it) and on
[who is notified](mcp-server.md#who-is-notified), and start with `dry_run_writes` on one
community.

### Startup checks

The server refuses to start, with exit code `2` and the reason on standard error, before
opening the port, when:

- the profile uses a service account;
- a write group is unknown, a community id or the write limit is not a whole number of at least
  1, `dry_run_writes` is not a boolean, or `comments`, `posts` or `workflow` are enabled without
  `write_communities`;
- the profile enables `audit_log_bodies` or `audit_log_raw` (they would log people's data or
  unredacted tokens);
- the public URL is not `https` outside `localhost` / `127.0.0.1`;
- a required setting is missing;
- a secret file is missing, empty, unreadable by the service user or readable by others, or
  the server key is shorter than 32 bytes;
- the TLS certificate is missing or unreadable;
- a numeric setting is not a number, is a boolean, is a fraction where a whole number is
  needed (port, sessions, rate limit), is not finite (`nan`, `inf`) or is out of range;
- the state directory is readable by others;
- only one of the TLS certificate and key is given.

The messages name the file or the setting, never the content of a secret. Starting the server
makes no network request and never opens the browser.

## Run it as a service

An example systemd unit, with the secrets delivered as systemd credentials:

```ini
[Unit]
Description=pynteracta network MCP server
After=network-online.target

[Service]
User=pynteracta
LoadCredential=client_secret:/etc/pynteracta/client_secret
LoadCredential=server.key:/etc/pynteracta/server.key
ExecStart=/opt/pynteracta/bin/pynteracta mcp serve --transport http \
    --client-secret-file ${CREDENTIALS_DIRECTORY}/client_secret \
    --server-key-file ${CREDENTIALS_DIRECTORY}/server.key
StateDirectory=pynteracta
StateDirectoryMode=0700
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

The other settings come from the `[mcp_server]` table of the service user's `config.toml`
(with `state_dir = "/var/lib/pynteracta/mcp-server"`).

## Sessions and limits

- A person's session (Interacta client and token cache, in memory) is closed after
  `--session-idle-timeout` seconds without calls; beyond `--max-sessions` sessions the least
  recently used one is closed. Closing a session does not sign the person out: the next call
  exchanges the Google token with Interacta again. A session in use is never closed.
- Beyond `--rate-limit` tool calls per minute, a person's call returns a `rate_limited` error
  that says to wait; other people are not affected. The server never retries.
- The server checks each person's Google token with Google and remembers a successful check for
  5 minutes (never beyond the token's expiry), so most requests do not reach Google. A person
  who revokes the app's access from their Google account is cut off within 5 minutes.
- When Google does not answer the check in time, cannot be reached or answers with a server
  error, the request gets `503` with `Retry-After: 30` and a message that says to retry, not
  `401`: the client does not ask the person to sign in again. A token that Google rejects still
  gets `401`.
- The same holds when a client renews its tokens (`POST /token`) and Google does not answer:
  the answer is `503` with `Retry-After: 30` and the OAuth error `temporarily_unavailable`, and
  the client's refresh token stays valid for a new attempt. The bridge keeps its tokens and
  retries at the next call; a client that signs in again after any failed renewal cannot be
  helped from the server.
- The calls to Google (sign-in, renewal and token check) honour the HTTP proxy of the service
  environment (`HTTPS_PROXY`), if the server reaches the internet through one.

## Logs

- Uvicorn's access log is off: it would record the query of `/auth/callback`, which carries the
  authorization code and the `state`. In its place the server writes one line per request on
  standard error, `mcp.http.request`, with method, path **without query**, status, duration
  and, for an authenticated request, the person's **opaque id**.
- The opaque id is the first 12 characters of an HMAC-SHA256 of the person's Google `sub`, keyed
  with the server key: stable across restarts with the same key, not reversible without it.
  People never appear in the logs with name, email or `sub`.
- Bearer tokens, Google tokens, authorization codes, `state`, refresh tokens, client secret and
  server key never reach any log. The messages of FastMCP, the MCP SDK and uvicorn are kept at
  `WARNING` or above, without tracebacks, with their arguments replaced by `***` and redacted.
- Every write of a tool leaves one `mcp.write` line at level `INFO`, as on the
  [local server](mcp-server.md#keep-a-trace-the-write-trace): tool, group, outcome and the
  Interacta ids involved, never contents. Here the line also carries `person`, the same opaque
  id as the `mcp.http.request` line of that request, so the writes of one person can be
  followed without knowing who they are.
- `GET /health` answers `200` with `{"status": "ok"}` and nothing else, without authentication;
  it makes no request to Google or Interacta. Use it for monitoring and for the reverse proxy.

## Client registrations and state cleanup

- An MCP client registers itself with the server before the first sign-in; registering needs
  no authentication. A registration lasts `client_registration_ttl` seconds (30 days by
  default) from the last time that client obtained tokens: every code exchange and every token
  renewal postpones the expiry. A registration that gets no tokens for that long is no longer
  valid.
- Keep `client_registration_ttl` well above the lifetime of the access tokens (about one
  hour): with a shorter value the registration of a client in use expires between two token
  renewals and the person signs in again every time. Below two hours the server starts with
  the warning `mcp.client_registration_ttl_short`; above ten years (`315360000`) it refuses to
  start, with exit code `2`.
- A client whose registration expired registers again and the person signs in again in the
  browser, once. The [bridge](mcp-bridge.md#claude-desktop-use-the-bridge) does it by itself.
- At startup, and then every hour while it runs, the server deletes the files of the expired
  entries (registrations, sign-in transactions, codes, tokens) from the state directory. An
  entry that has not expired is never touched. The first pass runs in the background: the
  server answers while it is still going, however large the directory is. A failure of the
  cleanup does not stop the server: it leaves the warning `mcp.state_cleanup_failed` with the
  type of the error.
- After an upgrade from a version without the expiry, the registrations already saved get the
  configured lifetime at the first startup (`mcp.state_registrations_expiring`, with their
  number): the clients using them notice nothing, the abandoned ones disappear when they
  expire. Entries the server key cannot read are left as they are
  (`mcp.state_registrations_unreadable`).

## Restarts and key rotation

- **Restart or upgrade** with the same server key and state directory: nobody signs in again.
  On stop the server closes the connections still open, including the long-lived streams of
  MCP clients, within 5 seconds; the clients reconnect by themselves when it is back.
- **New client secret** (same server key): the state stays readable; nobody signs in again.
- **New server key**: the existing state becomes unreadable. The server starts anyway and
  everyone signs in again from their client at the next call. Use it to sign everybody out.
- **Deleting the state directory** has the same effect.
- A person can revoke the server's access from their own Google account; the next renewal fails
  and the person signs in again.

## Errors seen by people

Tool errors have the same format and categories as on the local server (see
[Errors](mcp-server.md#errors)), with three differences:

- `authentication` (Google token rejected, renewal failed, exchange refused by the tenant — for
  example a Google account not linked to an Interacta user) asks to sign in again **from the MCP
  client**, not to run `pynteracta auth login`;
- `rate_limited` appears when a person exceeds `--rate-limit`;
- `write_limit_reached` says that the limit starts again after a pause without calls, not after
  a restart.

## From Python

```python
from pynteracta.mcp_server import serve

# Blocks until the process is stopped. Settings not given here come from
# PYNTERACTA_MCP_* variables, the [mcp_server] table and the defaults.
serve(
    "tenant",
    transport="http",
    http={
        "public_url": "https://mcp.example.org",
        "web_client_id": "000000000000-example.apps.googleusercontent.com",
        "client_secret_file": "/etc/pynteracta/client_secret",
        "server_key_file": "/etc/pynteracta/server.key",
    },
)
```
