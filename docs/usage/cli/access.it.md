# Accesso e profili { #sign-in-and-profiles }

`auth` esegue l'accesso e mostra chi sei; `config` gestisce i profili, uno per ogni tenant o
identità che usi. Tutto è salvato in `config.toml`: vedi
[Configurazione](../../getting-started/configuration.md).

## Esempi { #examples }

### Preparare un profilo con un service account { #set-up-a-profile-with-a-service-account }

Crea il profilo, rendilo quello corrente e accedi con la chiave JSON del service account:

```bash
pynteracta config add-profile staging --base-url https://interacta.example.it
```

```text
✓ Profile 'staging' added.
```

```bash
pynteracta config use-profile staging
```

```text
✓ Active profile set to 'staging'.
```

```bash
pynteracta auth login --service-account-key sa.json
```

```text
✓ Saved service_account_key for profile 'staging'
✓ Authenticated as: Maria Rossi
```

Da qui in poi tutti i comandi usano questo profilo.

### Controllare che cosa è configurato { #check-what-is-configured }

`auth status` non contatta il tenant. Con `--check` prova anche l'accesso.

```bash
pynteracta auth status
```

```text
                     Auth Status
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Key                 ┃ Value                        ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ profile             │ staging                      │
│ base_url            │ https://interacta.example.it │
│ auth_method         │ service_account              │
│ google_client_id    │                              │
│ keychain            │ available                    │
│ google_session      │ False                        │
│ google_account      │                              │
│ google_login_at     │                              │
│ client_secret_saved │ False                        │
└─────────────────────┴──────────────────────────────┘
```

```bash
pynteracta config list
```

```text
                          Configuration
┏━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ profile   ┃ key                 ┃ value                        ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ staging * │ base_url            │ https://interacta.example.it │
│ staging * │ auth_method         │ service_account              │
│ staging * │ service_account_key │ sa.json                      │
└───────────┴─────────────────────┴──────────────────────────────┘
```

### Accedere con il proprio account Google { #sign-in-with-your-google-account }

Si apre il browser, scegli l'account e i comandi successivi rinnovano la sessione da soli. L'id
del client è quello del client OAuth della tua organizzazione.

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-id 000000000000-example.apps.googleusercontent.com
```

## auth { #auth }

### `auth login` { #auth-login }

Configura un metodo di autenticazione per un profilo e lo verifica ottenendo un token. Senza
`--profile` aggiorna il **profilo corrente** di `config.toml` (`current_profile`), lo stesso che
usano gli altri comandi; il messaggio finale indica il profilo scritto. Scegli **uno** dei due
metodi, che si escludono a vicenda:

**Service account**: salva nel profilo il percorso della chiave.

```bash
pynteracta --base-url https://interacta.example.it auth login --service-account-key sa.json
```

**OAuth2 di Google, dal browser**: senza un token statico, `--google` avvia l'accesso con Google e
salva la sessione nel portachiavi di sistema (servono `pip install "pynteracta[google]"` e il
client id OAuth dell'organizzazione):

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-id 000000000000-example.apps.googleusercontent.com
```

Il client secret viene chiesto una volta con un prompt nascosto (o letto da stdin con
`--client-secret-stdin`) e conservato nel portachiavi di sistema; il profilo e il portachiavi
vengono scritti solo dopo che Interacta ha accettato l'accesso. I comandi successivi rinnovano il
token da soli.

Al posto dell'id e del prompt puoi passare il file JSON che la console di Google Cloud fa
scaricare per un client "Desktop app"; id e secret vengono letti una volta, e dopo l'accesso il
file si può cancellare:

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-file ~/Downloads/client_secret_000000000000-example.apps.googleusercontent.com.json
```

**OAuth2 di Google, token statico**: con `--google-token` o `$PYNTERACTA_GOOGLE_OAUTH2_TOKEN` il
comando salva solo `auth_method = "google_oauth2"`; il token **non viene mai scritto su disco** e
il portachiavi di sistema non si usa:

```bash
export PYNTERACTA_GOOGLE_OAUTH2_TOKEN="ya29.<google-access-token>"
pynteracta --base-url https://interacta.example.it auth login --google

# oppure passalo direttamente:
pynteracta --base-url https://interacta.example.it auth login --google-token "ya29.<...>"
```

| Opzione | Descrizione |
|---|---|
| `--service-account-key PATH` | Usa l'autenticazione con service account; salva il percorso della chiave. |
| `--google` | Usa OAuth2 di Google: accesso dal browser, o il token statico se ce n'è uno. |
| `--google-token TOKEN` | Access token Google statico (implica `--google`). |
| `--profile NAME` | Profilo da aggiornare (predefinito: il profilo corrente). |
| `--google-client-id ID` | Client id OAuth per l'accesso dal browser; salvato nel profilo come `google_client_id`. |
| `--google-client-file PATH` | Legge client id e secret dal JSON scaricato dalla console di Google Cloud (solo client "Desktop app"). Il percorso non viene salvato e il file resta com'è. Non si combina con `--client-secret-stdin` né con un `--google-client-id` diverso. |
| `--client-secret-stdin` | Legge il client secret OAuth dalla prima riga di stdin (per gli script). Non esiste un'opzione che prenda il secret come valore. |
| `--replace-client-secret` | Chiede di nuovo il client secret anche se ce n'è uno salvato; sostituisce il vecchio solo se l'accesso riesce. |
| `--no-browser` | Stampa l'URL di accesso invece di aprire il browser. |
| `--login-timeout SECONDS` | Quanto attendere l'accesso dal browser (predefinito 300). |

Le ultime sei opzioni riguardano l'accesso dal browser: combinate con un token statico (opzione o
variabile d'ambiente) sono un errore d'uso (codice di uscita `2`). Codici di uscita: `2` per una
configurazione mancante (nessun `google_client_id`, nessun `pynteracta[google]`, nessun
portachiavi di sistema, nessun client secret in un'esecuzione non interattiva, un file del client
illeggibile o non valido), `3` quando l'accesso fallisce (consenso negato, tempo scaduto, account
Google non collegato a un utente Interacta), `7` per gli errori di rete.

Vedi [Autenticazione → OAuth2 di Google](../../getting-started/authentication.md#google-oauth2) per i requisiti, per
come creare il client OAuth e per come si rinnova la sessione.

### `auth whoami` { #auth-whoami }

Stampa i dati dell'account dell'utente autenticato (chiama `GET /core/auth/current-user-data`).

```bash
pynteracta auth whoami
pynteracta auth whoami --output json
```

### `auth status` { #auth-status }

Descrive il profilo attivo senza chiamate di rete e senza mostrare segreti: profilo, tenant,
metodo di autenticazione, client id OAuth, se il portachiavi di sistema è leggibile, se c'è una
sessione Google salvata, per quale account e da quando, e se il client secret è salvato. Termina
sempre con `0`; quando mancano l'extra o il portachiavi dice il perché. L'output passa per i
formati comuni (`--output`, `--full`, `--fields`, `--export`).

```bash
pynteracta auth status
pynteracta auth status --output json
pynteracta auth status --check
```

`auth status --check` fa anche l'autenticazione (per una sessione Google: rinnovo e scambio),
aggiunge le righe `check` e `authenticated_as`, e termina con `3` se l'autenticazione fallisce.

### `auth logout` { #auth-logout }

Svuota la cache del token del profilo corrente e, per un profilo `google_oauth2`, toglie la
sessione Google salvata dal portachiavi di sistema. Nessuna chiamata di rete; il client secret
resta. La voce di cache rimossa è quella che il client usa per l'`auth_method` del profilo, anche
se il profilo ha ancora un `service_account_key` di una configurazione precedente. "Token cache
cleared" compare solo quando un token in cache è stato davvero rimosso; altrimenti una nota dice
che non c'era niente da svuotare.

```bash
pynteracta auth logout
pynteracta auth logout --forget-client-secret
pynteracta auth logout --revoke
```

| Opzione | Descrizione |
|---|---|
| `--forget-client-secret` | Toglie anche il client secret del client OAuth del profilo. |
| `--revoke` | Revoca prima la sessione presso Google. La revoca ritira il consenso dato al client OAuth, quindi chiude anche le sessioni dello stesso account su altri profili e altri computer. Se fallisce, la sessione locale viene tolta comunque e il comando termina con il codice dell'errore. |

Quando `--revoke` o `--forget-client-secret` non trovano niente su cui agire (nessuna sessione
Google, nessun client secret salvato, oppure un profilo con service account) il comando lo dice in
una nota e termina comunque con `0`: controlla `--profile` se ti aspettavi una sessione.

## config { #config }

### `config set` { #config-set }

Salva un'impostazione in un profilo. Senza `--profile` scrive nel profilo di nome `default`, anche
quando quello corrente è un altro.

```bash
pynteracta config set base_url https://interacta.example.it
pynteracta config set service_account_key ~/keys/sa.json --profile staging
```

### `config get` { #config-get }

Mostra una singola impostazione del profilo corrente, o di quello indicato con `--profile`.

```bash
pynteracta config get base_url
```

### `config list` { #config-list }

Mostra le impostazioni di tutti i profili, o di uno solo. `*` indica il profilo corrente.

```bash
pynteracta config list              # tutti i profili
pynteracta config list --profile staging
```

### `config use-profile` { #config-use-profile }

Sceglie il profilo corrente, quello usato quando manca `--profile`.

```bash
pynteracta config use-profile staging
```

### `config add-profile` { #config-add-profile }

Aggiunge un profilo. Non diventa quello corrente.

```bash
pynteracta config add-profile staging --base-url https://staging.interacta.example.it
```

Senza `--base-url` il profilo è incompleto: imposta `base_url` prima di usarlo.

### `config remove-profile` { #config-remove-profile }

Rimuove un profilo da `config.toml`.

```bash
pynteracta config remove-profile staging
```
