# Audit log { #audit-logging }

`pynteracta` può registrare ogni chiamata all'API in uscita, con gli header di richiesta e risposta e, a richiesta, i body, sulla console e/o in un file JSON-lines a rotazione.

L'audit log è **spento per impostazione predefinita**.  Tutto l'output dell'audit passa dalla redaction; l'output raw richiede un'attivazione esplicita, accompagnata da un avviso ben visibile.

---

## Cosa viene registrato { #what-is-captured }

| Sempre (con l'audit acceso) | Su richiesta (`audit_log_bodies`) |
|---|---|
| Metodo HTTP | Body della richiesta (payload JSON) |
| URL redacted | Body della risposta (JSON interpretato / testo troncato) |
| Header della richiesta redacted | — |
| Header della risposta redacted | — |
| Codice di stato, durata, `X-Request-Id` | — |

I body delle risposte più grandi di 64 KB sono troncati con il marcatore `...[truncated]`.

---

## Attivazione dal file di configurazione { #enabling-via-config-file }

```toml
[profiles.default]
base_url = "https://your-tenant.interacta.cloud"
audit_log = true
audit_log_file = "/var/log/pynteracta/audit.log"
audit_log_bodies = true          # body su richiesta esplicita
audit_log_max_bytes = 10000000   # 10 MB per file
audit_log_backups = 5            # conserva 5 file ruotati
```

## Attivazione con le variabili d'ambiente { #enabling-via-environment-variables }

| Variabile | Predefinito | Descrizione |
|---|---|---|
| `PYNTERACTA_AUDIT_LOG` | `false` | Attiva l'audit log |
| `PYNTERACTA_AUDIT_LOG_FILE` | _(nessuno)_ | Percorso del file di log a rotazione; impostarlo implica `AUDIT_LOG=true` |
| `PYNTERACTA_AUDIT_LOG_BODIES` | `false` | Registra i body di richieste e risposte |
| `PYNTERACTA_AUDIT_LOG_RAW` | `false` | Salta la redaction (**non sicuro**, vedi sotto) |
| `PYNTERACTA_AUDIT_LOG_MAX_BYTES` | `10000000` | Byte massimi per file di log prima della rotazione |
| `PYNTERACTA_AUDIT_LOG_BACKUPS` | `5` | Numero di file ruotati da conservare |

## Attivazione con le opzioni della CLI { #enabling-via-cli-flags }

```bash
pynteracta --audit-log \
           --audit-log-file /tmp/audit.log \
           --audit-bodies \
           users list
```

Impostare `--audit-log-file` implica automaticamente `--audit-log`.

---

## Formato del log { #log-format }

Ogni voce è un singolo oggetto JSON su una riga propria (JSON-lines / NDJSON), scritto con il `RotatingFileHandler` di Python.  Esempio:

```json
{"event": "audit.request", "log_level": "debug", "logger": "pynteracta.audit", "timestamp": "2026-06-02T10:00:00Z", "method": "GET", "url": "https://tenant.interacta.cloud/.../core/auth/current-user-data", "headers": {"User-Agent": "pynteracta/0.9.1 ...", "Authorization": "***REDACTED***"}, "body": null}
{"event": "audit.response", "log_level": "debug", "logger": "pynteracta.audit", "timestamp": "2026-06-02T10:00:00Z", "status": 200, "url": "...", "headers": {"content-type": "application/json;charset=utf-8", "set-cookie": "interacta_auth_refresh_token=***REDACTED***; Secure; HttpOnly; SameSite=Strict; Path=/portal/api/core/auth/refresh-token/; Expires=Thu, 02-Jul-2026 16:06:04 GMT"}, "duration_ms": 134.2, "request_id": "abc-123", "body": {"userId": 42, ...}}
```

---

## Garanzie di redaction { #redaction-guarantees }

- L'header `Authorization` è **sempre** sostituito da `***REDACTED***`.
- **Header redacted per nome** (dalla 0.9.5): `Authorization`, `Proxy-Authorization` e ogni header il cui nome contiene `token`, `secret`, `password` o `api-key` (senza distinzione tra maiuscole e minuscole, per esempio `X-Api-Key`, `X-Auth-Token`) perdono **tutto il valore**, qualunque forma abbia.
- **Cookie** (dalla 0.9.5): in `Cookie` e `Set-Cookie` ogni cookie conserva **nome e attributi** (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Expires`, …) e perde il **valore**, che diventa `***REDACTED***`; vedi l'esempio di `set-cookie` qui sopra. Un header di cookie che non si può interpretare con certezza (senza `=`, con valori tra virgolette) passa per intero dalla redaction: nel dubbio, si fa redaction.
- Ogni valore che corrisponde al formato di un JWT (`eyJ…`) è sostituito, negli header, nei body e nei campi di testo.
- Le chiavi dei body che corrispondono a `token`, `password`, `secret`, `privatekey`, `assertion`, `jwt`, `signature` o `policy` (senza distinzione tra maiuscole e minuscole), a **qualunque livello di annidamento**, sono sostituite: `signature` e `policy` sono i campi della policy di upload firmata restituita da `upload-new-attachment`.
- **I concurrency token (optimistic concurrency) restano leggibili** (dalla 0.13.1): le chiavi `occToken`, `nextOccToken`, `screenOccToken` e `nextScreenOccToken` (e le loro grafie snake_case, come `occ_token`) **non** passano dalla redaction, anche se contengono `token`. Sono contatori di versione dell'entità, non credenziali, e con `audit_log_bodies` permettono di capire quale token una scrittura ha letto e quale ha inviato. L'eccezione vale solo per questi nomi esatti (senza distinzione tra maiuscole e minuscole): ogni altra chiave che contiene `token`, come `accessToken`, `nextPageToken` o `userOccToken`, è comunque sostituita.
- **URL firmati**: in ogni URL, il valore di un parametro di query il cui nome contiene `signature`, `token`, `secret`, `password` o `key` è sostituito, mentre il suo nome e gli altri parametri restano: `…?GoogleAccessId=…&Expires=1791633600&Signature=***REDACTED***`. Questo copre i link temporanei di download e di anteprima degli allegati, negli URL, nei body e nei messaggi delle eccezioni.
- **I file caricati** non raggiungono mai i log, l'audit log o gli hook: la richiesta allo storage è registrata solo con URL e stato, senza body, anche con `audit_log_bodies`; non porta mai il token di Interacta.
- La redaction avviene in modo indipendente **sia** sull'handler della console sia su quello del file; nessuno dei due canali riceve mai un token in chiaro.
- **I payload delle risposte passano dalla redaction dentro il transport**, prima che li veda qualunque osservatore. Questo conta per il canale degli hook: un'implementazione di `ClientHooks.on_response` riceve direttamente `ResponseInfo` e, poiché la libreria non configura mai il logging al posto tuo, nessuna configurazione del logging avrebbe potuto ripulirlo. Dalla v0.9.3 la garanzia vale per entrambi i canali senza alcuna configurazione da parte tua.

## `--audit-raw`: aggirare la redaction, in modo non sicuro { #-audit-raw-unsafe-redaction-bypass }

```bash
pynteracta --audit-log --audit-raw users list
```

Con `--audit-raw` la redaction è **disattivata sul canale dell'audit** (il logger `pynteracta.audit`).  Viene emesso una sola volta un `WARNING`:

```
audit.redaction_disabled: --audit-raw is active — raw tokens and sensitive data MAY appear in audit output. Never use this in production.
```

> **Non usare mai `--audit-raw` in produzione.**  Espone in chiaro i bearer token e le chiavi dei service account.

`--audit-raw` riguarda solo il canale di **logging** dell'audit. **Non** aggira la redaction a livello di transport descritta sopra, quindi il `ResponseInfo` passato a `ClientHooks.on_response` resta redacted in ogni caso.

---

## Log in modalità server MCP { #logs-in-mcp-server-mode }

`pynteracta mcp serve` e `pynteracta.mcp_server.serve()` riservano lo standard output al
protocollo MCP: i log applicativi, l'audit log su console e ogni avviso vanno sullo **standard
error**, dalla prima riga e a ogni livello di log. `serve()` lo configura da sé quando viene
chiamata; importare la libreria continua a non configurare nulla.

L'audit log è la traccia consigliata di ciò che un modello ha fatto attraverso il server:
attivalo sul profilo o con `--audit-log-file` prima di `mcp serve`. Vedi la guida al
[server MCP locale](../guides/mcp-server.md).

Indipendentemente dall'audit log, il server scrive una riga di log applicativo, `mcp.write`, a
livello `INFO` per ogni scrittura di uno strumento: inviata (`ok`, `conflict`, `unknown_outcome`,
`error`), rifiutata dalle difese (`write_not_allowed`, `write_limit_reached`) o fatta in modalità
di prova (`dry_run`). Riporta lo strumento, il suo gruppo di scrittura, l'esito e gli id di
Interacta coinvolti (`community_id`, `post_id`, `task_id`, `comment_id`), mai contenuti, nomi o
token; sul server di rete riporta anche `person`, l'id opaco del log di accesso. Vedi
[la traccia delle scritture](../guides/mcp-server.md#keep-a-trace-the-write-trace).

---

## Usare il logger dell'audit dal codice della libreria { #using-the-audit-logger-from-library-code }

Quando chiami `setup_default_logging(audit=True, ...)`, il logger dedicato `pynteracta.audit` viene collegato in modo indipendente dal logger principale `pynteracta`.  Gli eventi di audit (`audit.request`, `audit.response`) sono emessi a livello `DEBUG` e non si propagano al logger radice `pynteracta` (nessuna stampa doppia).

```python
from pathlib import Path

from pynteracta.logging import setup_default_logging

setup_default_logging(
    level="INFO",
    audit=True,
    audit_file=Path("/tmp/audit.log"),
    audit_bodies=True,
)
```
