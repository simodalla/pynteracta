# Configuration

## Precedence (highest wins)

1. **CLI flags** — e.g. `--base-url`, `--profile`.
2. **Environment variables** — `PYNTERACTA_*` prefixed.
3. **Config file profile** — selected by `--profile`, else by `current_profile` in the file.
4. **Built-in defaults** — e.g. `base_path = "/portal"`, `timeout_seconds = 30.0`.

## Config file

Location:

- Linux/macOS: `$XDG_CONFIG_HOME/pynteracta/config.toml`, i.e. `~/.config/pynteracta/config.toml`
  by default (XDG convention on both platforms — **not** `~/Library/Application Support` on macOS).
- Windows: `platformdirs.user_config_dir("pynteracta")`, i.e. `%LOCALAPPDATA%\pynteracta\pynteracta\config.toml`.
- Override the path with `PYNTERACTA_CONFIG_FILE` or `--config-file`.

```toml
current_profile = "default"

[profiles.default]
base_url        = "https://interacta.example.it"
base_path       = "/portal"
api_version     = 2
service_account_key = "~/.config/pynteracta/sa.json"
token_cache     = "file"
timeout_seconds = 30.0
log_level       = "INFO"

[profiles.staging]
base_url        = "https://staging.interacta.example.it"
service_account_key = "~/.config/pynteracta/sa-staging.json"

[profiles.personal]
base_url         = "https://interacta.example.it"
auth_method      = "google_oauth2"
google_client_id = "000000000000-example.apps.googleusercontent.com"
```

The `personal` profile signs in with a Google account from the browser
(`pynteracta --profile personal auth login --google`): the session and the client secret are
kept in the system keychain, never in this file. See [Authentication](authentication.md).

## Managing profiles

```bash
pynteracta config add-profile staging --base-url https://staging.interacta.example.it
pynteracta config use-profile staging
pynteracta config set service_account_key ~/.config/pynteracta/sa-staging.json
pynteracta config list
```

Every profile needs a `base_url`, from the file, `PYNTERACTA_BASE_URL` or `--base-url`. Without
one, a command that uses the profile stops with exit code `2` and shows the command that sets it.
A profile that is incomplete or has a wrong value stops only the commands that use it.

## Environment variables

| Variable | Profile field |
|---|---|
| `PYNTERACTA_BASE_URL` | `base_url` |
| `PYNTERACTA_BASE_PATH` | `base_path` |
| `PYNTERACTA_API_VERSION` | `api_version` |
| `PYNTERACTA_AUTH_METHOD` | `auth_method` (`service_account` or `google_oauth2`) |
| `PYNTERACTA_SERVICE_ACCOUNT_KEY` | `service_account_key` |
| `PYNTERACTA_GOOGLE_OAUTH2_TOKEN` | `google_oauth2_token` (not persisted to config) |
| `PYNTERACTA_GOOGLE_CLIENT_ID` | `google_client_id` — OAuth client for the browser sign-in |
| `PYNTERACTA_TOKEN_CACHE` | `token_cache` (`file` or `memory`) |
| `PYNTERACTA_TOKEN_CACHE_DIR` | `token_cache_dir` |
| `PYNTERACTA_TIMEOUT` | `timeout_seconds` |
| `PYNTERACTA_LOG_LEVEL` | `log_level` — used by the CLI when `--log-level` is not given |
| `PYNTERACTA_AUDIT_LOG` | `audit_log` — enable audit logging |
| `PYNTERACTA_AUDIT_LOG_FILE` | `audit_log_file` — rotating file path (implies audit on) |
| `PYNTERACTA_AUDIT_LOG_BODIES` | `audit_log_bodies` — capture request/response bodies |
| `PYNTERACTA_AUDIT_LOG_RAW` | `audit_log_raw` — bypass redaction (unsafe) |
| `PYNTERACTA_AUDIT_LOG_MAX_BYTES` | `audit_log_max_bytes` — max bytes per log file |
| `PYNTERACTA_AUDIT_LOG_BACKUPS` | `audit_log_backups` — rotated file count |
| `PYNTERACTA_CONFIG_FILE` | config file path override |

The network MCP server reads its own settings from `PYNTERACTA_MCP_<NAME>` variables (for
example `PYNTERACTA_MCP_PUBLIC_URL`) and from the `[mcp_server]` table described below; they are
not profile fields.

## Profile fields

| Field | Type | Default | Description |
|---|---|---|---|
| `base_url` | `HttpUrl` | — (required) | Interacta tenant URL |
| `base_path` | `str` | `/portal` | URL path prefix |
| `api_version` | `int` | `2` | API version |
| `auth_method` | `"service_account"` or `"google_oauth2"` | `service_account` | Authentication method |
| `service_account_key` | `Path` | `None` | Path to SA key JSON |
| `google_oauth2_token` | `str` | `None` | Google access token; supply via env/flag, **not** persisted to config |
| `google_client_id` | `str` | `None` | Id of the organization's "Desktop app" OAuth client used by `auth login --google`; not a secret (the client secret stays in the system keychain) |
| `token_cache` | `"file"` or `"memory"` | `file` | Cache backend |
| `token_cache_dir` | `Path` | `~/.config/pynteracta/tokens/` (XDG) | Override cache directory |
| `timeout_seconds` | `float` | `30.0` | HTTP timeout |
| `log_level` | `DEBUG`/`INFO`/`WARNING`/`ERROR` | `INFO` | Log verbosity for the CLI; `--log-level` overrides it |
| `audit_log` | `bool` | `false` | Enable API call audit logging |
| `audit_log_file` | `path` | _(none)_ | Rotating JSON-lines audit file path |
| `audit_log_bodies` | `bool` | `false` | Capture request/response bodies (opt-in) |
| `audit_log_raw` | `bool` | `false` | Bypass redaction — **unsafe, never use in production** |
| `audit_log_max_bytes` | `int` | `10000000` | Max bytes per audit log file before rotation |
| `audit_log_backups` | `int` | `5` | Number of rotated backup files to keep |

## Network MCP server: `[mcp_server]`

The settings of `pynteracta mcp serve --transport http` can live in a dedicated table of
`config.toml`; the option of the command wins over the `PYNTERACTA_MCP_<NAME>` variable, which
wins over the table. Secrets are given only as paths of files readable by the service user
alone: no key accepts a secret's value.

```toml
[mcp_server]
profile = "tenant"
public_url = "https://mcp.example.org"
web_client_id = "000000000000-example.apps.googleusercontent.com"
client_secret_file = "/etc/pynteracta/client_secret"
server_key_file = "/etc/pynteracta/server.key"
state_dir = "/var/lib/pynteracta/mcp-server"
rate_limit = 60
```

Accepted keys: `profile`, `host`, `port`, `public_url`, `web_client_id`, `client_secret_file`,
`server_key_file`, `state_dir`, `tls_cert_file`, `tls_key_file`, `session_idle_timeout`,
`max_sessions`, `rate_limit`. An unknown key stops the network server at startup; the other
commands ignore the table. See the [Network MCP server](../guides/mcp-network-server.md) guide.
