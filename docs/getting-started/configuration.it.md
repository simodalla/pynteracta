# Configurazione { #configuration }

## Precedenza (vince il più alto) { #precedence-highest-wins }

1. **Opzioni della CLI**: per esempio `--base-url`, `--profile`.
2. **Variabili d'ambiente**: quelle con prefisso `PYNTERACTA_*`.
3. **Profilo del file di configurazione**: scelto con `--profile`, altrimenti con `current_profile` nel file.
4. **Valori predefiniti**: per esempio `base_path = "/portal"`, `timeout_seconds = 30.0`.

## File di configurazione { #config-file }

Posizione:

- Linux/macOS: `$XDG_CONFIG_HOME/pynteracta/config.toml`, cioè `~/.config/pynteracta/config.toml`
  per impostazione predefinita (convenzione XDG su entrambe le piattaforme, quindi su macOS
  **non** `~/Library/Application Support`).
- Windows: `platformdirs.user_config_dir("pynteracta")`, cioè `%LOCALAPPDATA%\pynteracta\pynteracta\config.toml`.
- Il percorso si cambia con `PYNTERACTA_CONFIG_FILE` o con `--config-file`.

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

Il profilo `personal` accede con un account Google dal browser
(`pynteracta --profile personal auth login --google`): la sessione e il client secret restano
nel portachiavi di sistema, mai in questo file. Vedi [Autenticazione](authentication.md).

## Gestione dei profili { #managing-profiles }

```bash
pynteracta config add-profile staging --base-url https://staging.interacta.example.it
pynteracta config use-profile staging
pynteracta config set service_account_key ~/.config/pynteracta/sa-staging.json
pynteracta config list
```

Ogni profilo ha bisogno di un `base_url`, preso dal file, da `PYNTERACTA_BASE_URL` o da
`--base-url`. Se manca, un comando che usa il profilo si ferma con codice di uscita `2` e mostra
il comando per impostarlo. Un profilo incompleto o con un valore sbagliato ferma solo i comandi
che lo usano.

## Variabili d'ambiente { #environment-variables }

| Variabile | Campo del profilo |
|---|---|
| `PYNTERACTA_BASE_URL` | `base_url` |
| `PYNTERACTA_BASE_PATH` | `base_path` |
| `PYNTERACTA_API_VERSION` | `api_version` |
| `PYNTERACTA_AUTH_METHOD` | `auth_method` (`service_account` o `google_oauth2`) |
| `PYNTERACTA_SERVICE_ACCOUNT_KEY` | `service_account_key` |
| `PYNTERACTA_GOOGLE_OAUTH2_TOKEN` | `google_oauth2_token` (non salvato nella configurazione) |
| `PYNTERACTA_GOOGLE_CLIENT_ID` | `google_client_id`: client OAuth per l'accesso dal browser |
| `PYNTERACTA_TOKEN_CACHE` | `token_cache` (`file` o `memory`) |
| `PYNTERACTA_TOKEN_CACHE_DIR` | `token_cache_dir` |
| `PYNTERACTA_TIMEOUT` | `timeout_seconds` |
| `PYNTERACTA_LOG_LEVEL` | `log_level`: usato dalla CLI quando manca `--log-level` |
| `PYNTERACTA_AUDIT_LOG` | `audit_log`: attiva l'audit log |
| `PYNTERACTA_AUDIT_LOG_FILE` | `audit_log_file`: percorso del file a rotazione (attiva l'audit) |
| `PYNTERACTA_AUDIT_LOG_BODIES` | `audit_log_bodies`: registra i body di richieste e risposte |
| `PYNTERACTA_AUDIT_LOG_RAW` | `audit_log_raw`: salta la redaction (non sicuro) |
| `PYNTERACTA_AUDIT_LOG_MAX_BYTES` | `audit_log_max_bytes`: byte massimi per file di log |
| `PYNTERACTA_AUDIT_LOG_BACKUPS` | `audit_log_backups`: numero di file ruotati |
| `PYNTERACTA_CONFIG_FILE` | percorso alternativo del file di configurazione |

Il server MCP di rete legge le proprie impostazioni dalle variabili `PYNTERACTA_MCP_<NAME>` (per
esempio `PYNTERACTA_MCP_PUBLIC_URL`) e dalla tabella `[mcp_server]` descritta più sotto; non sono
campi del profilo.

## Campi del profilo { #profile-fields }

| Campo | Tipo | Predefinito | Descrizione |
|---|---|---|---|
| `base_url` | `HttpUrl` | — (obbligatorio) | URL del tenant Interacta |
| `base_path` | `str` | `/portal` | Prefisso del percorso degli URL |
| `api_version` | `int` | `2` | Versione dell'API |
| `auth_method` | `"service_account"` o `"google_oauth2"` | `service_account` | Metodo di autenticazione |
| `service_account_key` | `Path` | `None` | Percorso del JSON con la chiave del service account |
| `google_oauth2_token` | `str` | `None` | Access token Google; da fornire con variabile d'ambiente o opzione, **non** salvato nella configurazione |
| `google_client_id` | `str` | `None` | Id del client OAuth "Desktop app" dell'organizzazione usato da `auth login --google`; non è un segreto (il client secret resta nel portachiavi di sistema) |
| `token_cache` | `"file"` o `"memory"` | `file` | Tipo di cache |
| `token_cache_dir` | `Path` | `~/.config/pynteracta/tokens/` (XDG) | Cartella alternativa della cache |
| `timeout_seconds` | `float` | `30.0` | Timeout HTTP |
| `log_level` | `DEBUG`/`INFO`/`WARNING`/`ERROR` | `INFO` | Livello di dettaglio dei log della CLI; `--log-level` lo sostituisce |
| `audit_log` | `bool` | `false` | Attiva l'audit log delle chiamate all'API |
| `audit_log_file` | `path` | _(nessuno)_ | Percorso del file di audit a rotazione, in JSON-lines |
| `audit_log_bodies` | `bool` | `false` | Registra i body di richieste e risposte (su richiesta esplicita) |
| `audit_log_raw` | `bool` | `false` | Salta la redaction: **non sicuro, mai in produzione** |
| `audit_log_max_bytes` | `int` | `10000000` | Byte massimi per file di audit prima della rotazione |
| `audit_log_backups` | `int` | `5` | Numero di file ruotati da conservare |

## Server MCP di rete: `[mcp_server]` { #network-mcp-server-mcp_server }

Le impostazioni di `pynteracta mcp serve --transport http` possono stare in una tabella dedicata
di `config.toml`; l'opzione del comando vince sulla variabile `PYNTERACTA_MCP_<NAME>`, che vince
sulla tabella. I segreti si danno solo come percorsi di file leggibili dal solo utente del
servizio: nessuna chiave accetta il valore di un segreto.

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

Chiavi accettate: `profile`, `host`, `port`, `public_url`, `web_client_id`, `client_secret_file`,
`server_key_file`, `state_dir`, `tls_cert_file`, `tls_key_file`, `session_idle_timeout`,
`max_sessions`, `rate_limit`. Una chiave sconosciuta ferma il server di rete all'avvio; gli altri
comandi ignorano la tabella. Vedi la guida al [server MCP di rete](../guides/mcp-network-server.md).
