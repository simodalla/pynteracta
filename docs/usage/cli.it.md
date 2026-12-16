# Riferimento della CLI { #cli-reference }

## Opzioni globali { #global-options }

```
pynteracta [OPTIONS] COMMAND [ARGS]...

Options:
  --version, -V                Print the pynteracta version and exit
  --profile TEXT               Profile name from config file
  --config-file PATH           Override config file path
  --base-url TEXT              Interacta tenant URL
  --base-path TEXT             URL base path (default: /portal)
  --api-version INTEGER        API version (default: 2)
  --service-account-key PATH   Path to service-account key JSON
  --token-cache TEXT           Token cache backend: file or memory (validated, exit 2 otherwise)
  --token-cache-dir PATH       Override token cache directory
  --timeout FLOAT              HTTP timeout in seconds
  --output [table|json|yaml]   Output format (default: table)
  --log-level TEXT             DEBUG, INFO, WARNING or ERROR (default: profile/env value, else INFO)
  --no-color                   Disable rich color output
  --quiet                      Suppress non-essential output
  --audit-log                  Enable API call audit logging
  --audit-log-file PATH        Path for rotating JSON-lines audit log file
  --audit-bodies               Include request/response bodies in audit log
  --audit-raw                  Bypass redaction (unsafe — never use in production)
  --audit-max-bytes INTEGER    Max bytes per audit log file before rotation (default: 10000000)
  --audit-backups INTEGER      Number of rotated audit log files to keep (default: 5)
```

Vedi [Audit log](logging.md) per tutti i dettagli sulle garanzie di redaction, sul formato del file e sugli aspetti di sicurezza.

### Formato dell'output { #output-format }

`--output` decide il formato di presentazione. Si può mettere **prima** del percorso del comando
(posizione globale) oppure **dopo** un comando che produce dati (posizione del comando). La forma
breve `-o` esiste **solo** nella posizione del comando. Quando ci sono entrambe vince il valore
dato al comando.

```bash
# Posizione globale (prima del percorso del comando)
pynteracta --output json communities list

# Posizione del comando (dopo il nome del comando)
pynteracta communities details 79 --output json

# Funziona anche l'opzione breve
pynteracta communities details 79 -o yaml
```

Ogni comando che produce dati (`auth whoami`, `auth status` e tutti i sottocomandi di `users`,
`posts`, `communities`, `catalogs`, `attachments`, `tasks`, `groups`, `hashtags`, `admin-manage`)
accetta direttamente `--output` / `-o`, insieme a `--full`, `--fields`, `--export` ed
`--export-format`. I comandi di configurazione (`config set`, `config get` e così via) non lo
accettano; usa la forma globale se ti serve decidere il formato del loro output.

### `--full`: tutti i campi del DTO { #-full-emit-all-dto-fields }

`--full` è un'opzione **del comando**, disponibile su tutti i comandi che producono dati (si
scrive dopo il comando, come `--web-url`). Riversa l'insieme completo dei campi del DTO dell'API
sottostante con `model_dump(by_alias=True, mode="json", exclude_none=True)`: chiavi camelCase
native dell'API, struttura annidata conservata, campi nulli o assenti omessi.

```bash
pynteracta users list --full --output json
pynteracta posts get 21269 --full
pynteracta communities list --full --output yaml
```

Con `--output table`, `--full` passa a una **disposizione verticale per record**: ogni record è
stampato come una propria tabella chiave/valore (Field | Value), con i record separati a vista. I
valori annidati compaiono nella cella come JSON compatto.

### `--fields <csv>`: solo i campi scelti { #-fields-csv-emit-selected-fields }

`--fields` è un'opzione **del comando** che accetta un elenco di nomi di campo separati da virgola,
in camelCase (le chiavi dell'output completo). Per i valori annidati si possono usare
percorsi con il punto (per esempio `attachments.0.name`, `customData.123`).

```bash
pynteracta users list --fields id,firstName,contactEmail
pynteracta posts get 21269 --output json --fields id,title,communityId
```

- **Valori nulli**: i campi chiesti con `--fields` compaiono sempre nell'output, anche quando il
  loro valore è nullo (stringa vuota in tabella, `null` in JSON/YAML).
- **Campo sconosciuto**: se un campo di primo livello chiesto non esiste nell'output
  completo, il comando termina con codice 2 (`EXIT_CONFIG`) e stampa un messaggio con l'elenco
  delle chiavi di primo livello valide.

### Esclusione reciproca { #mutual-exclusion }

`--full` e `--fields` non si possono usare insieme. Se le dai entrambe il comando termina con
codice 2 (`EXIT_CONFIG`) e un messaggio che spiega il motivo.

### Combinazione con `--output` e `--web-url` { #interaction-with-output-and-web-url }

`--full` / `--fields` si combinano con `--output` e `--web-url`:

| opzioni | `--output table` | `--output json/yaml` |
|-------|------------------|----------------------|
| nessuna delle due | colonne selezionate (predefinito) | dizionario/elenco selezionato |
| `--full` | disposizione verticale per record | output annidato completo |
| `--fields a,b` | tabella ristretta (colonne scelte) | oggetti con le chiavi scelte |

Con `--web-url` l'URL calcolato si aggiunge all'output come campo in più, qualunque sia la
modalità attiva.

### `--export PATH`: output su file { #-export-path-write-output-to-a-file }

`--export` è un'opzione **del comando**, disponibile su tutti i comandi che producono dati. Scrive
i dati ottenuti in un file esterno invece di stamparli sulla console. Su stdout compare un
riepilogo di una riga (`Wrote N records to <path> (<format>)`), che `--quiet` nasconde.

```bash
pynteracta posts list --community 79 --export posts.json
pynteracta users list --full --export users.csv
pynteracta posts get 21269 --export post.yaml
```

**Formato dedotto**: il formato si ricava dall'estensione del file.

| Estensione | Formato |
|-----------|--------|
| `.csv` | CSV |
| `.json` | JSON |
| `.yaml`, `.yml` | YAML |
| `.parquet` | Parquet |

Se l'estensione è sconosciuta o manca, usa `--export-format` per indicare il formato in modo
esplicito:

```bash
pynteracta posts list --community 79 --export data.out --export-format csv
```

Un'estensione sconosciuta senza `--export-format` fa terminare il comando con codice 2
(`EXIT_CONFIG`). Anche un valore di `--export-format` sconosciuto termina con codice 2.
`--export-format` senza `--export` viene ignorato senza avvisi.

**Combinazione con `--full` / `--fields` / `--web-url`**: l'esportazione rispetta tutte e tre le
opzioni, con lo stesso significato che hanno sull'output in console. Il contenuto del file dipende
sempre dal formato di esportazione; `--output` non tocca il file (decide solo la presentazione in
console, e con `--export` i dati non vengono mostrati in console).

**Oggetto singolo o elenco**: i comandi su un singolo oggetto (per esempio `posts get`,
`users me`) esportano esattamente un record. In JSON e YAML il file contiene un oggetto singolo,
non racchiuso in un array. I comandi di elenco (per esempio `posts list`, `users list`) esportano
sempre un array.

**Particolarità di CSV e Parquet**: entrambi i formati sono sempre per righe (un oggetto singolo
diventa header più una riga). L'insieme delle colonne è l'unione ordinata delle chiavi di
tutti i record, nell'ordine in cui compaiono la prima volta. I valori annidati (dizionari ed
elenchi) diventano stringhe JSON compatte nella cella. Una chiave che manca in una riga dà una
cella vuota. `None` diventa una stringa vuota (CSV) o `null` (Parquet).

**Creazione del file**: i file esistenti vengono sovrascritti, come con una redirezione della
shell. Le cartelle mancanti del percorso vengono create da sole.

### `--export-format {csv,json,yaml,parquet}`: formato esplicito { #-export-format-csvjsonyamlparquet-explicit-format-override }

Opzione facoltativa del comando che sostituisce il formato dedotto dall'estensione del file.
Vedi `--export` qui sopra per le regole complete.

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

Vedi [Autenticazione → OAuth2 di Google](../getting-started/authentication.md#google-oauth2) per i requisiti, per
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

```bash
pynteracta config set base_url https://interacta.example.it
pynteracta config set service_account_key ~/keys/sa.json --profile staging
```

### `config get` { #config-get }

```bash
pynteracta config get base_url
```

### `config list` { #config-list }

```bash
pynteracta config list              # tutti i profili
pynteracta config list --profile staging
```

### `config use-profile` { #config-use-profile }

```bash
pynteracta config use-profile staging
```

### `config add-profile` { #config-add-profile }

```bash
pynteracta config add-profile staging --base-url https://staging.interacta.example.it
```

### `config remove-profile` { #config-remove-profile }

```bash
pynteracta config remove-profile staging
```

## users { #users }

### `users list` { #users-list }

Elenca gli utenti di sistema. Servono i permessi di amministratore.

```bash
pynteracta users list
pynteracta users list --all                  # pagina in automatico
pynteracta users list --full-text rossi --page-size 20
pynteracta users list --all --web-url        # aggiunge la colonna dell'URL web
pynteracta users list --output json

# Filtri per stato, workspace, community (tutti ripetibili)
pynteracta users list --status 1 --status 2
pynteracta users list --workspace 10 --community 20 --community 21
pynteracta users list --role ADMIN

# Intervallo di date (l'API Python accetta ISO-8601, epoch-ms o datetime)
pynteracta users list --created-from 2025-01-01 --created-to 2025-06-30

# Utenti che non accedono dal 2026-01-01
pynteracta users list --last-access-to 2026-01-01

# Ordinamento
pynteracta users list --order-by lastName --desc
pynteracta users list --order-by lastName --asc

# Passaggio generico per i filtri meno comuni (true/false e gli interi vengono tipizzati)
pynteracta users list --filter external_id_full_text_filter=EXT-1 --filter reduced_profile=false

# Conta gli utenti trovati (stampa solo il numero), riprendi da un page token
pynteracta users list --status 2 --count
pynteracta users list --page-size 50 --page-token eyJwYWdlIjoyfQ
```

`--page-token` e `--count` si comportano esattamente come in `posts list` (vedi lì la tabella
delle opzioni di paginazione): il token della pagina successiva va su stderr, `--count` stampa
solo il totale, e nessuno dei due si combina con `--all`.

Vedi [Filtrare e ordinare gli utenti](../guides/filtering-users.md) per la controparte nell'API
Python di ogni opzione, per i campi del passaggio generico e per gli schemi di paginazione.

**Opzioni di filtro e ordinamento:**

| Opzione | Descrizione |
|---|---|
| `--full-text TEXT` | Filtro full-text su nome, cognome ed email (`fullTextFilter`). |
| `--status INT` | Filtra per id dello stato dell'utente (`statusFilter`). Ripetibile. |
| `--workspace INT` | Filtra per id del workspace (`workspaceIds`). Ripetibile. |
| `--community INT` | Filtra per id della community (`communityIds`). Ripetibile. |
| `--role TEXT` | Filtra per ruolo (`role`). |
| `--created-from TEXT` | Limite inferiore della data di creazione (stringa ISO-8601 o intero epoch-ms). |
| `--created-to TEXT` | Limite superiore della data di creazione. |
| `--last-access-from TEXT` | Limite inferiore della data dell'ultimo accesso (stringa ISO-8601 o intero epoch-ms). |
| `--last-access-to TEXT` | Limite superiore della data dell'ultimo accesso. |
| `--order-by TEXT` | Id del campo di ordinamento (passato come `orderTypeId`, senza alcuna convalida lato client). |
| `--desc / --asc` | Direzione dell'ordinamento (`orderDesc`). Inviata solo se indicata. |

**Passaggio generico (`--filter KEY=VALUE`):**

Per i campi di `ListSystemUsersRequestDTO` che non hanno un'opzione dedicata (per esempio
`business_unit_ids`, `area_ids`, `manager_ids`, `lang`, `login_provider_filter`, i prefissi di
nome ed email), passa `KEY=VALUE`. La chiave viene convertita da `snake_case` a `camelCase`. I
valori vengono tipizzati: `true`/`false` diventano booleani, i letterali interi diventano interi,
tutto il resto resta una stringa. I campi di tipo elenco si raggiungono solo con le opzioni
ripetibili dedicate qui sopra. Ripetibile.

### `users me` { #users-me }

Restituisce il **record di account e identità** del principal.
Chiama `GET /core/auth/current-user-data` (`CurrentUserDataResponseDTO`).

*Usalo quando* ti servono i dati dell'account: chi ha fatto l'accesso, stato dell'account, id
dell'account.

```bash
pynteracta users me
pynteracta users me --output json
```

### `users profile` { #users-profile }

Restituisce il **profilo dell'elenco delle persone** del principal.
Chiama `GET /core/user-profile/info` (`UserProfileInfoDTO`).

*Usalo quando* ti servono i campi più ricchi del profilo mostrati nella sezione Persone di
Interacta: avatar, ruolo aziendale, recapiti, visibilità del profilo.

```bash
pynteracta users profile
pynteracta users profile --output json
```

!!! note "me o profile"
    `users me` e `users profile` chiamano due endpoint diversi e restituiscono dati di forma
    diversa. `me` è il record di identità e autenticazione; `profile` è il record dell'elenco
    delle persone.

### `users get-for-edit` { #users-get-for-edit }

Legge il record modificabile di un utente dato il suo id. **Servono i permessi di amministratore
sull'utente.**

```bash
pynteracta users get-for-edit 5225
pynteracta users get-for-edit 5225 --web-url
```

### `users create` { #users-create }

Crea un utente (area admin). I campi semplici vengono dalle opzioni; preferenze, info,
impostazioni e foto del profilo vengono da `--json FILE`, oppure da `--json -` per leggere il body
da stdin. Le opzioni prevalgono sulle chiavi del body JSON. **Vengono inviati solo i campi che
indichi.**

```bash
pynteracta users create --first-name Maria --last-name Rossi \
    --contact-email m.rossi@tenant.example.com \
    --username m.rossi@tenant.example.com --generate-password
pynteracta users create --first-name Maria --last-name Rossi --username m.rossi@tenant.example.com \
    --password-stdin < password.txt            # la prima riga di stdin è la password
pynteracta users create --first-name Maria --last-name Rossi --username m.rossi@tenant.example.com \
    --password-stdin                           # in un terminale: prompt nascosto, chiesto due volte
pynteracta users create --json body.json --google-account m.rossi@tenant.example.com
pynteracta users create --first-name M --last-name R --output json --full   # risposta completa
```

| Opzione | Campo della richiesta |
|---|---|
| `--first-name`, `--last-name` | `firstname`, `lastname` |
| `--contact-email`, `--private-email`, `--external-id` | `contactEmail`, `privateEmail`, `externalId` |
| `--google-account EMAIL`, `--microsoft-account EMAIL` | `userCredentialsConfiguration.google` / `.microsoft` (`enabled: true`) |
| `--username U` | `userCredentialsConfiguration.custom` (`active: true`) |
| `--generate-password`, `--password-stdin` | `resetUserCustomCredentialsCommand.generatePassword` / `.password` |
| `--force-password-change` | `resetUserCustomCredentialsCommand.forceCredentialsExpiration` |
| `--notify-email ADDR` (ripetibile) | `resetUserCustomCredentialsCommand.emailNotifyRecipients` |
| `--json FILE\|-` | qualunque campo di `CreateUserRequestDTO` (le chiavi sconosciute vengono rifiutate) |

**Password.** Non esiste `--password VALUE`: un argomento finisce nella cronologia della shell e
in `ps`. `--password-stdin` legge la prima riga dello standard input quando non è un terminale, e
la chiede con un prompt nascosto (ripetuto per conferma) quando lo è; `--generate-password` la fa
generare al server. Le due opzioni insieme, o `--password-stdin` con `--json -`, sono errori d'uso
(codice di uscita 2) e non viene inviato niente. La password si può impostare solo alla creazione.

La tabella predefinita mostra `user_id`, `next_occ_token`, `generated_password`,
`expired_credentials`, `sent_email_notify`. La password generata compare **nell'output** (tabella e
`json`) perché devi consegnarla; log, audit log e hook la sottopongono a redaction.

!!! warning "`--export` scrive nel file la password generata"
    `users create --generate-password --export users.csv` salva la password in chiaro in quel
    file. Trattalo come un segreto, oppure esporta senza `--generate-password`.

Gli username e gli id degli account Google/Microsoft devono appartenere al dominio del tenant,
altrimenti il server risponde `400` (`INVALID_DOMAIN`, codice di uscita 6).

### `users edit USER_ID` { #users-edit-user_id }

Modifica un utente. Stesse opzioni anagrafiche di `users create` (niente credenziali: vedi `users
edit-credentials`), più `--json` e `--occ-token`.

Il comando si comporta come una **patch**: i campi che non indichi mantengono il loro valore.
L'endpoint di modifica di Interacta vuole `firstname` e `lastname` e svuota l'email di contatto,
l'email privata e l'id esterno che mancano nella richiesta (preferenze, info e impostazioni
restano), quindi il comando legge prima il form di modifica e rimanda nome, cognome, email di
contatto, email privata, id esterno, preferenze, info e impostazioni (ridotte alle chiavi che il
DTO di modifica accetta), sostituiti prima da `--json` e poi dalle opzioni. Un campo assente dal
form non viene inventato.

```bash
pynteracta users edit 5225 --last-name Rossi-Bianchi
pynteracta users edit 5225 --json preferences.json          # userPreferences, userInfo, userSettings
pynteracta users edit 5225 --occ-token 43 --external-id HR-77   # invia il token 43 invece di quello letto
```

Interacta protegge le modifiche con un optimistic concurrency token (`occToken`). Il comando
usa il token che legge; `--occ-token N` invia invece `N` (la lettura avviene comunque, per
conservare gli altri campi). Se l'utente è cambiato dopo la lettura, il server risponde `409` e il
comando termina con codice **9** e il messaggio `User 5225 changed since it was read: fetch it
again and retry`. Il comando non riprova mai da solo. La tabella predefinita mostra `user_id`,
`next_occ_token`, `account_photo_url`.

### `users edit-credentials USER_ID` { #users-edit-credentials-user_id }

Modifica le credenziali di un utente: **vengono inviati solo i blocchi che indichi**, il server
conserva gli altri.

```bash
pynteracta users edit-credentials 5225 --google-account m.rossi@tenant.example.com
pynteracta users edit-credentials 5225 --username m.rossi@tenant.example.com   # custom, attive
pynteracta users edit-credentials 5225 --no-custom          # chiede conferma, poi rimuove
pynteracta users edit-credentials 5225 --no-google --yes    # per gli script
pynteracta users edit-credentials 5225 --json creds.json --occ-token 13   # nessuna lettura
```

| Opzione | Blocco della richiesta |
|---|---|
| `--google-account EMAIL` | `google: {googleAccountId, enabled: true}` |
| `--microsoft-account EMAIL` | `microsoft: {microsoftAccountId, enabled: true}` |
| `--username U` | `custom: {username, active: true}` |
| `--no-google`, `--no-microsoft` | `google` / `microsoft: {enabled: false}`: **rimuove** le credenziali |
| `--no-custom` (o `--custom-inactive`) | `custom: {active: false}`: **rimuove** le credenziali custom |
| `--json FILE\|-` | `userCredentialsConfiguration` di `EditUserCredentialsRequestDTO`; le opzioni lo sostituiscono blocco per blocco |
| `--yes`, `-y` | salta la conferma chiesta per ogni blocco rimosso |
| `--occ-token N` | invia `N` e salta la lettura del form delle credenziali |

Il server non ha credenziali "disattivate", solo rimosse: uno username o un id di account insieme
ad `active`/`enabled` falso viene rifiutato (`400` `INVALID_VALUE`). Ogni `--no-*` chiede
`Remove the custom credentials of user 5225? [y/N]`; senza un terminale interattivo serve `--yes`
(codice di uscita 2, non viene inviato niente). Un'opzione che imposta e una che rimuove sullo
stesso blocco, o nessun blocco, sono errori d'uso (codice di uscita 2). Qui la password non si
può cambiare. `409` → codice di uscita **9**, come per `users edit`.

### `users delete USER_ID` { #users-delete-user_id }

Elimina un utente. L'utente viene prima letto, e il suo id e il suo nome compaiono in una
richiesta di conferma (`Delete user 5225 "Maria Rossi"? [y/N]`). `--yes` (`-y`) salta la
conferma. Senza un terminale interattivo `--yes` è **obbligatorio**: il comando si rifiuta (codice
di uscita 2) e non viene eliminato niente. Un utente sconosciuto termina con codice 5: il tenant
risponde al form di modifica con `204` e un body vuoto, che la CLI tratta come "non trovato".

```bash
pynteracta users delete 5225                 # conferma interattiva
pynteracta users delete 5225 --yes           # per gli script
pynteracta users delete 5225 -y --output json   # {"user_id": 5225}
```

## posts { #posts }

### `posts get` { #posts-get }

Legge un post dato il suo id.

```bash
pynteracta posts get 21269
pynteracta posts get 21269 --web-url --output json
```

La tabella mostra anche `draft` (bozza o pubblicato) e `publication_ts` (momento della
pubblicazione, mostrato come `creation_ts`). Con `--fields` usa i nomi originali:
`--fields draft,publicationTimestamp`.

### `posts list` { #posts-list }

Elenca i post di una community. `--community` è obbligatoria.

```bash
pynteracta posts list --community 79
pynteracta posts list --community 79 --all --web-url
pynteracta posts list --community 79 --page-size 20 --output json

# Ordinamento
pynteracta posts list --community 79 --order-by postLastModifyAndCommentTimestamp --desc
pynteracta posts list --community 79 --order-by postTitle --asc
pynteracta posts list --community 79 --order-by postCustomField-1954 --desc --pinned-first

# Filtri sul testo e sull'autore
pynteracta posts list --community 79 --title "Incident" --contains-text "CVE-2025"
pynteracta posts list --community 79 --created-by 101 --created-by 102

# Intervallo di date (l'API Python accetta ISO-8601, epoch-ms o datetime)
pynteracta posts list --community 79 --created-from 2025-01-01T00:00:00+00:00
pynteracta posts list --community 79 --created-from 2025-01-01 --created-to 2025-06-30

# Filtri per hashtag, tipo di post, workflow
pynteracta posts list --community 79 --hashtag 5 --hashtag 12
pynteracta posts list --community 79 --post-type 1
pynteracta posts list --community 79 --workflow-status 3 --workflow-status 4

# Filtri sui campi personalizzati (COLUMN:TYPEID:VAL[,VAL])
pynteracta posts list --community 79 --field-filter 1411:4:226
pynteracta posts list --community 79 --field-filter "1954:2:1780264800000,1780955999999"
pynteracta posts list --community 79 --field-filter 1957:3:firewall

# Più filtri sui campi personalizzati
pynteracta posts list --community 79 \
    --field-filter 1411:4:226,512 \
    --field-filter 1957:3:error

# Filtri sui campi delle schermate di workflow (stessa grammatica, vanno in screenFieldFilters)
pynteracta posts list --community 79 --screen-field-filter 2001:1:7
pynteracta posts list --community 79 \
    --field-filter 1411:4:226 \
    --screen-field-filter 2001:4:7,9

# Filtri personali e sui post fissati
pynteracta posts list --community 79 --followed-by-me --only-pinned
pynteracta posts list --community 79 --to-manage --mentioned
pynteracta posts list --community 79 --to-manage-standard-tasks --to-manage-processes

# Descrizione, gruppo dell'autore, intervallo della data di modifica, visibilità
pynteracta posts list --community 79 --description "budget" --visibility 1
pynteracta posts list --community 79 --created-by-group 12 --modified-from 2026-01-01
pynteracta posts list --community 79 --hashtag 3 --hashtag 5 --hashtags-and   # AND invece di OR

# Passaggio generico (per i campi meno comuni di communityPostFilters)
pynteracta posts list --community 79 --filter draft_type=1

# Conta i post trovati (stampa solo il numero), riprendi da un page token
pynteracta posts list --community 79 --mentioned --count
pynteracta posts list --community 79 --page-size 50 --page-token eyJwYWdlIjoyfQ
```

**Opzioni di paginazione:**

| Opzione | Descrizione |
|---|---|
| `--page-size INT` | Elementi per pagina. |
| `--all` | Scorre tutte le pagine. Esclude `--page-token` e `--count` (codice 2). |
| `--page-token TEXT` | Legge una pagina precisa. Quando la risposta ha una pagina successiva, `Next page token: <token>` viene stampato su **stderr** (nascosto da `--quiet`); stdout resta il solo contenuto. |
| `--count` | Stampa **solo** il numero totale di elementi trovati (`totalItemsCount`) e termina con 0. Valgono tutte le opzioni di filtro; quelle di presentazione vengono ignorate. Termina con 1 se il server non restituisce il totale. |

**Opzioni di ordinamento:**

| Opzione | Descrizione |
|---|---|
| `--order-by TEXT` | Campo di ordinamento (vedi la tabella qui sotto). |
| `--desc / --asc` | Direzione dell'ordinamento. Il decrescente è il predefinito; `orderBy` (predefinito `postLastModifyAndCommentTimestamp`) e `orderDesc` vengono sempre inviati. |
| `--pinned-first / --no-pinned-first` | I post fissati compaiono prima degli altri. |

Valori validi di `--order-by`: `postCustomId`, `postTitle`, `postCreatorUser`,
`postCreationTimestamp`, `postLastModifyUser`, `postLastModifyTimestamp`,
`postLastModifyAndCommentTimestamp`, `postViewedByMeTimestamp`, `postModifiedByMeTimestamp`,
`postCommentedByMeTimestamp`, `postScheduledPublication`, `postRecency`,
`postCustomField-{id}`. I valori non validi terminano con codice 6 (`EXIT_VALIDATION`).

**Opzioni di filtro:**

| Opzione | Descrizione |
|---|---|
| `--title TEXT` | Filtra per titolo del post (corrispondenza parziale). |
| `--contains-text TEXT` | Ricerca full-text su titolo e corpo. |
| `--created-by INT` | Filtra per id dell'utente autore. Ripetibile. |
| `--hashtag INT` | Filtra per id dell'hashtag. Ripetibile. |
| `--post-type INT` | Filtra per tipo di post (1=CUSTOM, 2=EVENTO, 3=QUESTIONARIO). Ripetibile. |
| `--workflow-status INT` | Filtra per id dello stato del workflow. Ripetibile. |
| `--created-from TEXT` | Limite inferiore della data di creazione (stringa ISO-8601 o intero epoch-ms). |
| `--created-to TEXT` | Limite superiore della data di creazione. |
| `--followed-by-me / --no-followed-by-me` | Solo i post seguiti dall'utente corrente. |
| `--to-manage / --no-to-manage` | Solo i post che l'utente corrente deve gestire. |
| `--to-manage-standard-tasks / --no-to-manage-standard-tasks` | Solo i post con task standard che l'utente corrente deve gestire. |
| `--to-manage-processes / --no-to-manage-processes` | Solo i post con transizioni di workflow che l'utente corrente deve eseguire. |
| `--only-pinned / --no-only-pinned` | Solo i post fissati. |
| `--description TEXT` | Filtra per descrizione del post (corrispondenza parziale). |
| `--created-by-group INT` | Filtra per id del gruppo dell'autore. Ripetibile. |
| `--modified-from TEXT` | Limite inferiore dell'ultima modifica (stringa ISO-8601 o intero epoch-ms). |
| `--modified-to TEXT` | Limite superiore dell'ultima modifica. |
| `--hashtags-and / --no-hashtags-and` | Combina i valori di `--hashtag` in AND (predefinito: OR). |
| `--visibility INT` | Filtra per id della visibilità. |
| `--mentioned / --no-mentioned` | Solo i post in cui l'utente corrente è menzionato. |

**Filtro sui campi personalizzati (`--field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Formato: `COLUMN_ID:TYPE_ID:VALUE[,VALUE]`; tutti e tre i segmenti sono obbligatori.

| `TYPE_ID` | Operatore | `VALUE` |
|---|---|---|
| `1` | EQUAL | valore singolo |
| `2` | INTERVAL | due interi epoch-ms (`from,to`) |
| `3` | LIKE | sottostringa |
| `4` | IN | uno o più id di enum o di entità |
| `5` | CONTAINS | valore singolo |
| `6` | IS_NULL_OR_IN | uno o più id |
| `7` | IS_EMPTY | vuoto, ma il terzo segmento è obbligatorio: `COLUMN:7:` (con i due punti finali) |

I token che sembrano interi diventano `int`; gli altri restano `str`. L'opzione è ripetibile. Un
valore malformato (meno di tre segmenti, oppure `COLUMN`/`TYPE_ID` non interi) termina con codice
1 e indica l'opzione sbagliata; lo stesso vale per `--screen-field-filter`.

**Filtro sui campi delle schermate di workflow (`--screen-field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Stessa grammatica, stesso parser e stessa tabella dei `TYPE_ID` di `--field-filter`, ma le voci
vengono inviate come `screenFieldFilters` (campi delle schermate di workflow) invece che come
`postFieldFilters` (campi personalizzati del post). Le due opzioni si combinano liberamente e sono
entrambe ripetibili. Gli id di colonna dei campi di schermata sono gli id dei campi delle
schermate di workflow definiti nella definizione dei post della community (li elenca
`communities workflow COMMUNITY_ID`). I valori passano senza convalida lato client, come per
`--field-filter`.

**Convalida facoltativa (`--validate`):**

Con `--validate`, il comando legge una volta la definizione dei post della community e controlla
ogni `--field-filter` / `--screen-field-filter` prima dell'invio: l'id di colonna deve esistere
(tra i campi personalizzati per `--field-filter`, tra i campi delle schermate di workflow per
`--screen-field-filter`),
il `TYPE_ID` deve corrispondere al tipo di campo quando l'abbinamento è noto, e i parametri di
tipo enum devono essere id di valori validi. Un controllo fallito termina con codice 6
(`EXIT_VALIDATION`) e la chiamata di elenco non parte. Senza filtri sui campi l'opzione non fa
niente (nessuna richiesta in più).

```bash
pynteracta posts list --community 79 --field-filter 1411:4:226 --validate
```

**Passaggio generico (`--filter KEY=VALUE`):**

Per i campi di `communityPostFilters` che non hanno un'opzione dedicata, passa `KEY=VALUE`. La
chiave viene convertita da `snake_case` a `camelCase`. I valori vengono tipizzati: `true`/`false`
(maiuscole o minuscole) diventano booleani, i letterali interi diventano interi, tutto il resto
resta una stringa. Ripetibile.

Vedi [Filtrare e ordinare i post](../guides/filtering-posts.md) per una guida completa con esempi,
che copre l'API Python, la scoperta dei campi personalizzati, l'API del costruttore e la convalida
facoltativa.

### `posts get-by-client-uid` { #posts-get-by-client-uid }

Legge un post dato il suo client UID (il campo `customId` impostato da chi usa l'API).

```bash
pynteracta posts get-by-client-uid MY-UID-001
pynteracta posts get-by-client-uid MY-UID-001 --web-url --output json
```

### `posts capabilities` { #posts-capabilities }

Mostra le capacità del principal su un post (vedere, modificare, eliminare,
commentare, mettere like, seguire e così via).

```bash
pynteracta posts capabilities 21269
pynteracta posts capabilities 21269 --output json
```

La tabella selezionata mostra le capacità principali (`can_view_detail`, `can_modify`,
`can_delete`, `can_view_comment`, `can_add_comment`, `can_edit_like`, `can_edit_follow`). Usa
`--full` per vederle tutte, compresi `canEditComment`, `canEditWorkflowScreenData` e così via.

### `posts history` { #posts-history }

Elenca le voci della cronologia delle modifiche e degli eventi di un post.

```bash
pynteracta posts history 21269
pynteracta posts history 21269 --all --page-size 50
pynteracta posts history 21269 --output json
```

### `posts global-stream` { #posts-global-stream }

Flusso della home trasversale alle community. Restituisce i post creati, modificati, toccati o
eliminati in tutte le community a cui il soggetto ha accesso.

```bash
pynteracta posts global-stream
pynteracta posts global-stream --all
pynteracta posts global-stream --sync-token <token>
```

### `posts community-list` { #posts-community-list }

Elenca i post di una community con l'endpoint `data/community-list/{communityId}`
(`ListCommunityPostsRequestDTO`). Il comando della CLI offre **solo la paginazione**
(`--page-size`, `--all`) più `--web-url` e le opzioni di presentazione: non ha opzioni di filtro
né di ordinamento. I filtri propri dell'endpoint (titolo, descrizione, intervalli di date, stato
del workflow, …) si raggiungono da Python con `client.posts.community_list(community_id, **filters)`
o con `community_list_raw()`.

**Differenza da `posts list`:** `posts list` chiama `data/list/community/{communityId}` con
`ListCommunityPostsFilteredRequestDTO` ed è il comando con tutti i filtri e gli ordinamenti
(opzioni selezionate, filtri sui campi personalizzati, `--validate`, `--count`, `--page-token`).
Usa `posts list` ogni volta che devi filtrare; usa `posts community-list` solo per scorrere i post
di una community così come li restituisce l'altro endpoint.

```bash
pynteracta posts community-list --community 79
pynteracta posts community-list --community 79 --all --page-size 50
pynteracta posts community-list --community 79 --output json
```

### `posts check-visibility` { #posts-check-visibility }

Controlla quali dei post richiesti sono visibili al soggetto corrente.
Passa `--with-comments` per conoscere anche la visibilità dei commenti di ogni post.

```bash
pynteracta posts check-visibility 21269 21270
pynteracta posts check-visibility 21269 21270 --with-comments
pynteracta posts check-visibility 21269 --output json
```

### `posts comments` { #posts-comments }

Elenca i commenti di un post.

```bash
pynteracta posts comments 21269
pynteracta posts comments 21269 --all --output json
```

### Scrivere i post { #writing-posts }

Crea, modifica, copia, elimina e commenta i **post personalizzati**, e fai avanzare il loro
workflow. Ogni comando di scrittura invia una sola richiesta e non riprova mai: un `409` (`occToken`
non corrispondente) termina con codice **9** e il messaggio `Post POST_ID changed since it was
read: fetch it again and retry.` I campi semplici vengono dalle opzioni; il body completo della
richiesta (allegati, valori non scalari) da `--json FILE`, oppure da `--json -` per stdin. Le
opzioni prevalgono sulle chiavi del body JSON. `--attach PATH` (ripetibile, su `create`,
`comment`, `edit` e `copy`) carica un file e lo allega, dopo gli allegati di `--json`; i
caricamenti avvengono in ordine prima della scrittura, e il primo che fallisce ferma il comando
con codice di uscita **11** senza scrivere niente.

`--custom-data FIELD_ID=VALUE` e `--screen-data FIELD_ID=VALUE` sono ripetibili; `true`/`false` e
gli interi vengono tipizzati, tutto il resto è una stringa (usa `--json` per elenchi e oggetti).
Vengono uniti **campo per campo**: le opzioni prevalgono su `--json`, che prevale sui valori letti
dal server. I valori letti dal server che fanno riferimento a voci di catalogo, utenti o gruppi
vengono rimandati **come id** (il server li restituisce come oggetti ma accetta solo id); i valori
delle opzioni e di `--json` vengono inviati così come sono, quindi anche lì scrivi i riferimenti
come id (`--json` con `{"customData": {"2003": [89]}}`). I campi rich text (delta) letti
dal server vengono rimandati senza modifiche; un nuovo valore per un campo delta deve essere un
JSON **delta di Quill**, perché `deltaAreaFormat` vale per tutti i campi delta della richiesta. Il
testo semplice è possibile solo con `--json` e `"deltaAreaFormat": 2`, e allora anche tutti gli
altri campi delta inviati devono essere testo semplice.
`--description` (e `--text` per i commenti) invia testo semplice (`descriptionFormat` /
`commentFormat` `2`); usa `--json` per un delta di Quill. `--scheduled-publication` è una data e
ora ISO 8601 letta nel fuso di `--timezone` (nome IANA, predefinito `Europe/Rome`), a meno che non
abbia uno scostamento.

#### `posts create COMMUNITY_ID` { #posts-create-community_id }

```bash
pynteracta posts create 79 --title "Safety procedures Q4" --description "In force from January." \
    --custom-data 1411=226 --custom-data 1413=true --watcher-user 1042 --visibility 1
pynteracta posts create 79 --title Draft --draft --scheduled-publication 2026-12-31T18:00
pynteracta posts create 79 --json body.json --announcement
```

| Opzione | Campo della richiesta |
|---|---|
| `--title` | `title` |
| `--description` | `description` + `descriptionFormat: 2` |
| `--custom-data ID=VALUE` (ripetibile) | `customData` |
| `--watcher-user` (ripetibile) | `watcherUserIds` |
| `--visibility` | `visibility` (`1` privato, `2` pubblico) |
| `--announcement` | `announcement` (sempre inviato, `false` se non indicato) |
| `--draft` | `draft` |
| `--scheduled-publication`, `--timezone` | `scheduledPublication` (`{datetime, timezone}`) |
| `--workflow-init-state` | `workflowInitStateId` |
| `--client-uid` | `clientUid` (per ritrovare il post con `posts get-by-client-uid`) |
| `--attach PATH` (ripetibile) | `attachments` (file caricato, dopo quelli di `--json`) |
| `--json FILE\|-` | qualunque campo di `CreateCustomPostRequest` (le chiavi sconosciute vengono rifiutate) |

La tabella mostra `id`, `community_id`, `title`, `visibility`, `current_state`, `next_occ_token`.
Un valore personalizzato che il server rifiuta termina con codice **6** e stampa il dettaglio
dato dal server.

#### `posts edit POST_ID` { #posts-edit-post_id }

Stesse opzioni di `posts create` tranne `--announcement` e `--client-uid`, più
`--remove-watcher-user` (`--watcher-user` aggiunge osservatori) e `--occ-token`. Il comando è una
**patch**: legge il post (`post-data-for-edit`) e rimanda titolo, descrizione formattata, dati
personalizzati e visibilità, sostituiti prima da `--json` e poi dalle opzioni. `--description`
sostituisce la descrizione con testo semplice. Una bozza resta una bozza: quando il post letto è
una bozza il comando invia `draft: true` (altrimenti Interacta la pubblicherebbe), e una bozza
programmata conserva la sua pubblicazione programmata; per pubblicarla passa `--json` con
`{"draft": false}`. `--attach PATH` carica un file e lo aggiunge (`addAttachments`).
`--occ-token N` invia `N` al posto del token appena letto (la lettura avviene comunque, per
conservare gli altri campi).

I campi personalizzati che la community dichiara di sola lettura non vengono rimandati, perché
Interacta rifiuterebbe l'intera modifica. Per trovarli il comando legge anche la definizione dei
post, e se quella lettura fallisce si ferma senza scrivere. Un campo di sola lettura che passi con
`--custom-data` o `--json` viene inviato così com'è, e decide Interacta.

```bash
pynteracta posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
pynteracta posts edit 21269 --custom-data 1411=300 --remove-watcher-user 1042
pynteracta posts edit 21269 --occ-token 5 --visibility 2
```

#### `posts edit-custom-data POST_ID` { #posts-edit-custom-data-post_id }

Cambia solo i campi personalizzati: i dati personalizzati letti vengono rimandati con i campi dati
da `--custom-data` o da `--json` sostituiti (serve uno dei due).

I campi personalizzati di sola lettura restano fuori come in `posts edit`.

```bash
pynteracta posts edit-custom-data 21269 --custom-data 1411=300
```

#### `posts copy POST_ID` { #posts-copy-post_id }

Copia un post in uno nuovo: stesse opzioni di `posts create` tranne `--client-uid`, più
`--occ-token`. Il post viene letto (`post-data-for-copy`) e titolo, descrizione, dati
personalizzati, visibilità e flag announcement vengono copiati, salvo che tu li sostituisca;
`--attach PATH` aggiunge alla copia un file caricato (`addAttachments`). La tabella mostra il post
**nuovo**.

I campi personalizzati di sola lettura restano fuori come in `posts edit`. Quando uno di loro aveva
un valore la copia riesce comunque, e un avviso sullo standard error nomina i campi senza il loro
valore: `Read-only fields not copied: 1412 (Ticket).` Con `--quiet` l'avviso non c'è.

```bash
pynteracta posts copy 21269 --title "Safety procedures Q1"
```

#### `posts edit-watchers POST_ID` { #posts-edit-watchers-post_id }

```bash
pynteracta posts edit-watchers 21269 --add 1099 --remove 1042
pynteracta posts edit-watchers 21269 --add 1099 --output json   # {"post_id", "added_user_ids", "removed_user_ids"}
```

Serve almeno una tra `--add` e `--remove`.

#### `posts edit-attachments POST_ID` { #posts-edit-attachments-post_id }

Aggiunge, sostituisce o rimuove gli allegati di un post in una sola richiesta (non serve
`occToken`). `--add PATH` carica un file e lo allega; `--update ID=PATH` carica `PATH` come
**nuova versione** dell'allegato `ID` (il server conserva l'id, incrementa la versione e prende il
nome del nuovo file); `--remove ID` rimuove un allegato. Tutte e tre sono ripetibili e ne serve
almeno una (altrimenti codice di uscita 2). I file vengono caricati per primi, in ordine: se uno
viene rifiutato il comando termina con codice **11** e il post non cambia.

```bash
pynteracta posts edit-attachments 21269 --add minutes.pdf
pynteracta posts edit-attachments 21269 --update 9466=report-v2.pdf --remove 9470
```

La tabella mostra `post_id`, `added` e `updated` (come `id nome`) e `removed_ids`;
`--output json --full` restituisce la risposta completa.

#### `posts delete POST_ID` e `posts mark-erasable POST_ID` { #posts-delete-post_id-and-posts-mark-erasable-post_id }

`delete` rimuove il post; `mark-erasable` lo rimuove e lo marca per la futura cancellazione
fisica. Dopo l'uno o l'altro comando il post non è più leggibile (`404`). Entrambi stampano l'id
del post che hai chiesto (a `mark-erasable` il server risponde `postId: 0`).
Entrambi leggono prima il post e chiedono conferma con il suo id e il suo titolo
(`Delete post 21269 "Safety procedures Q4"? [y/N]`). `--yes` (`-y`) salta la conferma; senza un
terminale interattivo `--yes` è **obbligatorio** (codice di uscita 2, non viene eliminato niente).

```bash
pynteracta posts delete 21269
pynteracta posts mark-erasable 21269 --yes --output json   # {"post_id": 21269}
```

#### `posts comment POST_ID` { #posts-comment-post_id }

```bash
pynteracta posts comment 21269 --text "Read and approved"
pynteracta posts comment 21269 --text "Agreed" --parent 5501 --client-uid reply-1
```

Serve `--text` o `--json`. `--attach PATH` (ripetibile) carica dei file e li allega al commento.
La tabella mostra `id`, `creator`, `text`, `creation_ts`.

```bash
pynteracta posts comment 21269 --text "Signed copy attached" --attach signed.pdf
```

#### `posts get-for-create`, `posts get-for-edit`, `posts get-for-copy` { #posts-get-for-create-posts-get-for-edit-posts-get-for-copy }

Mostrano i dati che il server prepara per un form di creazione (`posts get-for-create
COMMUNITY_ID`), per una modifica (`posts get-for-edit POST_ID`) o per una copia
(`posts get-for-copy POST_ID`). Le tabelle di modifica e copia cominciano con `occ_token`, il
concurrency token che serve alla scrittura. `--no-attachments` tralascia gli allegati;
`--output json --full` restituisce la risposta completa.

```bash
pynteracta posts get-for-edit 21269
pynteracta posts get-for-copy 21269 --no-attachments --output json --full
```

#### Workflow: `posts workflow-screen`, `posts workflow-execute`, `posts workflow-edit-screen` { #workflow-posts-workflow-screen-posts-workflow-execute-posts-workflow-edit-screen }

`posts capabilities POST_ID` elenca le transizioni consentite (`workflow_operations`, come
`ID nome`). `posts workflow-screen POST_ID [--operation ID]` mostra la schermata dello stato
corrente, o di una transizione, con il suo `screen_occ_token` e una riga per campo
(`screen_data.<id>`).

```bash
pynteracta posts workflow-screen 21269 --operation 12
pynteracta posts workflow-execute 21269 12                         # transizione senza schermata
pynteracta posts workflow-execute 21269 12 --screen-data 5=approved
pynteracta posts workflow-edit-screen 21269 --screen-data 5=reviewed
```

`workflow-execute` senza dati di schermata invia un body vuoto e non legge niente. Con
`--screen-data` o `--json` legge prima la schermata della transizione e rimanda i suoi dati, con i
tuoi campi sostituiti, insieme al `screen_occ_token` appena letto; `--screen-occ-token N` invia
invece `N`. `workflow-edit-screen` fa lo stesso sulla schermata dello stato corrente.

---

### Scrivere i post evento { #writing-event-posts }

I post evento (tipo 2) hanno comandi propri. Seguono le regole dei comandi dei post personalizzati
qui sopra: una richiesta per scrittura, mai ripetuta, codice di uscita **9** su un `409`, le
opzioni che prevalgono su `--json` e questo sul post letto, `--attach` che carica prima della
scrittura e codice di uscita **11** se un caricamento fallisce. Dentro il blocco `event` l'unione
avviene chiave per chiave; `--invite-user` e `--invite-group` sostituiscono per intero gli utenti
o i gruppi invitati. `--description` invia testo semplice.

**Date.** `--start` ed `--end` accettano una data e ora ISO 8601 (`2026-11-05T10:00`) o una data
(`2026-11-05`, letta come mezzanotte locale), interpretate nel fuso di `--timezone` (nome IANA).
Con uno scostamento esplicito (`2026-11-05T10:00+02:00`) il fuso viene ignorato e la data viene
inviata in UTC. `--all-day` invia `allDay: true` e le date come sole date (`2026-11-05`), senza
fuso orario: il server rifiuta un orario o un fuso sugli eventi di tutto il giorno. Lo stesso
accade ogni volta che il blocco evento risultante dall'unione è di tutto il giorno, anche quando
`allDay` viene da `--json` o dal post letto.

**Invitati.** Il server vuole gli invitati in creazione, modifica e copia, con almeno un ospite:
nessun invitato, o solo collaboratori (`--invite-type 2`), fallisce con codice di uscita **6**
(`REQUIRED_FIELD event.inivations`). Senza `--invite-type` gli invitati sono ospiti.

#### `posts create-event COMMUNITY_ID` { #posts-create-event-community_id }

```bash
pynteracta posts create-event 79 --start 2026-11-05T10:00 --end 2026-11-05T12:00 \
    --location "Room A" --invite-user 1042 --invite-group 3 \
    --title "Quarterly review" --description "Agenda attached." --attach agenda.pdf
pynteracta posts create-event 79 --start 2026-11-05 --end 2026-11-06 --all-day \
    --location "Everywhere" --invite-group 3 --title "Company days"
pynteracta posts create-event 79 --json event.json   # event.startAt nel file
```

| Opzione | Campo della richiesta |
|---|---|
| `--start`, `--end`, `--timezone` (predefinito `Europe/Rome`) | `event.startAt`, `event.endAt` (`{localDatetime}`), `event.timezone` |
| `--all-day` | `event.allDay` |
| `--location` | `event.location` |
| `--invite-user`, `--invite-group` (ripetibili) | `event.invitations.users`, `.groups` (elementi `{id}`) |
| `--invite-type` | `typeId` di ogni invitato (`0` ospite, `2` collaboratore); senza, gli invitati sono ospiti |
| `--notify-on-edit` | `event.invitations.sendEditPostNotifications` |
| `--title`, `--description` | `title`, `description` + `descriptionFormat: 2` |
| `--cover PATH` | `coverImageContentRef` (file caricato, prima di `--attach`) |
| `--attach PATH` (ripetibile) | `attachments` |
| `--watcher-user`, `--watcher-group` (ripetibili) | `watcherUserIds`, `watcherGroupIds` |
| `--visibility` | `visibility` (`1` privato, `2` pubblico) |
| `--announcement`, `--pinned`, `--draft` | `announcement`, `pinned`, `draft` (inviati solo se indicati) |
| `--scheduled-publication` | `scheduledPublication` |
| `--client-uid` | `clientUid` |
| `--json FILE\|-` | qualunque campo di `CreateEventPostRequestDTO` (per esempio `linkPreview`, invitati di tipi diversi) |

`--start` è obbligatoria a meno che `--json` non contenga `event.startAt` (altrimenti codice di
uscita 2, nessuna richiesta); il server vuole anche `--end`, `--location` e gli invitati. La
tabella mostra `id`, `community_id`, `title`, `visibility`, `next_occ_token`: le risposte delle
scritture non contengono il blocco evento, quindi leggilo con `posts get-event-for-edit`.

#### `posts edit-event POST_ID` { #posts-edit-event-post_id }

Stesse opzioni di `posts create-event` tranne `--announcement` e `--client-uid`, più
`--remove-watcher-user`, `--remove-watcher-group` (`--watcher-user` e `--watcher-group` aggiungono
osservatori) e `--occ-token`. Il comando è una **patch**: legge il post
(`event-post-data-for-edit`) e rimanda titolo, descrizione formattata, visibilità, copertina e
blocco evento (date, fuso orario, indicatore di tutto il giorno, luogo, invitati come
`{id, typeId}`, senza le chiavi di sola lettura), sostituiti prima da `--json` e poi dalle opzioni.
Senza `--timezone`, `--start` ed `--end` sono letti nel fuso dell'evento; con `--timezone` il fuso
dell'evento cambia. `--cover PATH` sostituisce la copertina. Il server sostituisce l'intero post,
ed è per questo che il comando rimanda ciò che ha letto; gli invitati sono l'eccezione, perché il
form li restituisce vuoti: passali di nuovo con `--invite-user`/`--invite-group` (o con
`invitations` in `--json`) a ogni modifica, altrimenti il server rifiuta la modifica.

```bash
pynteracta posts edit-event 21269 --location "Room B" --invite-user 1042
pynteracta posts edit-event 21269 --start 2026-11-06T09:00 --end 2026-11-06T11:00 --invite-user 1042
pynteracta posts edit-event 21269 --invite-user 1042 --invite-user 1099 --notify-on-edit
```

#### `posts copy-event POST_ID` { #posts-copy-event-post_id }

Copia un post evento in uno nuovo: stesse opzioni di `posts create-event` più `--occ-token`. Il
post viene letto (`event-post-data-for-copy`) e titolo, descrizione, visibilità, indicatore di
annuncio, copertina e blocco evento vengono copiati, salvo che tu li sostituisca. `--timezone` è
`Europe/Rome` se non indicata. La tabella mostra il post **nuovo**. Come per `edit-event`, passa
di nuovo gli invitati.

```bash
pynteracta posts copy-event 21269 --title "Quarterly review (Q1)" \
    --start 2027-02-04T10:00 --end 2027-02-04T12:00 --invite-user 1042
```

#### `posts participate POST_ID yes|maybe|no` { #posts-participate-post_id-yesmaybeno }

Risponde all'invito con l'identità autenticata (l'identità tecnica con un service account,
accettata anche quando non è invitata). `--notes TEXT` aggiunge una nota in testo semplice,
inviata come delta formattato di una riga (l'unico formato che il server accetta). Stampa
`Participation to post 21269 recorded: yes`; `--output json` stampa
`{"post_id", "answer", "type_id"}`. Qualunque altra risposta è un errore d'uso (codice di uscita
2, nessuna richiesta); un post che non esiste o che non è un evento termina con codice **5**.

```bash
pynteracta posts participate 21269 yes --notes "Arriving late"
pynteracta posts participate 21269 no --output json
```

#### `posts get-event-for-create`, `posts get-event-for-edit`, `posts get-event-for-copy` { #posts-get-event-for-create-posts-get-event-for-edit-posts-get-event-for-copy }

Mostrano i dati che il server prepara per un nuovo post evento (`posts get-event-for-create
COMMUNITY_ID`), per una modifica o per una copia (`POST_ID`). Le tabelle di modifica e copia
cominciano con `occ_token`, poi `title`, `start_at`, `end_at`, `timezone`, `all_day`, `location`
(e `community_id`, `participants_count` per la modifica), `visibility`. `--no-attachments`
tralascia gli allegati; `--output json --full` restituisce la risposta completa.

```bash
pynteracta posts get-event-for-edit 21269
pynteracta posts get-event-for-copy 21269 --no-attachments --output json --full
```

## Comandi `communities` { #communities-commands }

Leggono le impostazioni di configurazione delle community.

### `communities list` { #communities-list }

Elenca tutte le community in cui il principal può pubblicare.

```bash
pynteracta communities list
pynteracta communities list --output json
```

### `communities list-by-view-post` { #communities-list-by-view-post }

Elenca le community in cui il principal può **vedere** i post a un dato livello di
capacità (`GET communication/settings/communities/view-post`). `--level` accetta `private`,
`public` o `all` (senza distinzione tra maiuscole e minuscole); senza, il parametro non viene
inviato e decide il server. Stesse colonne (`id`, `name`) e stesse opzioni di output di
`communities list`.

```bash
pynteracta communities list-by-view-post
pynteracta communities list-by-view-post --level public --output json
```

Sul tenant di prova, con un service account, ogni livello e l'assenza di livello hanno restituito
le stesse 15 community, mentre `communities list` (dove il soggetto può pubblicare) ne ha
restituite 9.

### `communities details COMMUNITY_ID` { #communities-details-community_id }

Mostra i dettagli di una singola community.

```bash
pynteracta communities details 10
pynteracta communities details 10 --web-url --output json
```

### `communities details-bulk` { #communities-details-bulk }

Legge i dettagli di più community in una sola chiamata.

```bash
pynteracta communities details-bulk --id 10 --id 20
```

### `communities post-definition COMMUNITY_ID` { #communities-post-definition-community_id }

Mostra la struttura dei post (definizioni dei campi personalizzati) di una community. Comprende i nomi dei tipi di campo dell'enum `FieldType`.

```bash
pynteracta communities post-definition 10
pynteracta communities post-definition 10 --output json
```

### `communities post-definitions` { #communities-post-definitions }

Mostra le definizioni dei post di più community.

```bash
pynteracta communities post-definitions --id 10 --id 20
```

### `communities workflow COMMUNITY_ID` { #communities-workflow-community_id }

Mostra il workflow della definizione dei post di una community. `--show` sceglie che cosa
elencare:

| `--show` | Colonne |
|---|---|
| `fields` (predefinito) | `id`, `label`, `type` (il nome del `FieldType`, o il numero di un tipo non noto) |
| `states` | `id`, `name`, `initial`, `terminal` |
| `transitions` | `id`, `name`, `from_state`, `to_state` (nomi degli stati), `has_screen` |

Gli id dei campi delle schermate sono gli id di colonna di `posts list --screen-field-filter`;
gli id degli stati sono i valori di `--workflow-status`. Una community senza workflow non elenca
nulla e termina con 0. `--output`, `--full`, `--fields` ed `--export` funzionano come negli
altri comandi; con `--full` ogni riga è l'elemento come lo restituisce Interacta.

```bash
pynteracta communities workflow 79
pynteracta communities workflow 79 --show states
pynteracta communities workflow 79 --show transitions --output json
```

---

## Comandi `catalogs` { #catalogs-commands }

Leggono i cataloghi della definizione dei post e le loro voci.

### `catalogs list` { #catalogs-list }

Elenca i cataloghi della definizione dei post dati i loro id.

```bash
pynteracta catalogs list --id 5 --id 8
pynteracta catalogs list --id 5 --load-entries
```

Passa gli id che ti servono: senza `--id` il server risponde con un elenco vuoto, sia che tu
acceda con un service account sia con OAuth2 di Google (verificato sul tenant di prova). Gli id
dei cataloghi usati dai campi di una community stanno nella chiave `catalog_id` dei metadati del
campo in `communities post-definition ID --full --output json`.

### `catalogs entries CATALOG_ID` { #catalogs-entries-catalog_id }

Elenca le voci di un catalogo. Usa `--all` per scorrere tutte le pagine.

```bash
pynteracta catalogs entries 5
pynteracta catalogs entries 5 --all --page-size 50
pynteracta catalogs entries 5 --label "Eng" --order-by label --order-asc
pynteracta catalogs entries 5 --output json
```

### Scrivere cataloghi e voci { #writing-catalogs-and-entries }

I comandi di scrittura richiedono i permessi di amministratore. Nomi ed etichette sono mappe per
lingua: passale come coppie ripetibili `LANG=TEXT` (`--name it=Sedi --name en=Sites` →
`{"it": "Sedi", "en": "Sites"}`); un valore senza `=` o con la lingua vuota termina con codice
**2** e non invia niente. `--json FILE|-` dà il body completo della richiesta; le opzioni
prevalgono sulle sue chiavi, e le mappe per lingua vengono unite una lingua alla volta. Ogni
comando invia **una** scrittura e non riprova mai: un `409` termina con codice **9**
(`Catalog 5 changed since it was read: fetch it again and retry`).

Cataloghi e voci non vengono mai rimossi: `delete` imposta l'indicatore logico `deleted` e
`restore` lo toglie. Un catalogo disattivato sparisce da `catalogs list`: se lo chiedi per id, il
server risponde `400` (`NOT_EXISTS`).

#### `catalogs create` { #catalogs-create }

```bash
pynteracta catalogs create --name it=Sedi --name en=Sites
pynteracta catalogs create --name it=Province --parent 3
```

Tabella: `catalog_id`, `name`, `parent_catalog_id`, `next_occ_token`.

#### `catalogs edit CATALOG_ID` { #catalogs-edit-catalog_id }

Una **patch**: Interacta sostituisce l'intera mappa dei nomi a ogni modifica (le lingue che ometti
perdono il loro testo), quindi il comando legge prima il form di modifica e rimanda la mappa dei
nomi, aggiornata una lingua alla volta da `--name`, e il catalogo padre, sostituito da `--parent`.
L'indicatore `deleted` non viene mai inviato: usa `delete` e `restore`. Il concurrency token è
quello appena letto, oppure `--occ-token` (il form viene letto comunque, per la patch).

```bash
pynteracta catalogs edit 5 --name en=Sites          # conserva le altre lingue
pynteracta catalogs edit 5 --parent 4 --occ-token 8
```

#### `catalogs delete CATALOG_ID` e `catalogs restore CATALOG_ID` { #catalogs-delete-catalog_id-and-catalogs-restore-catalog_id }

`delete` legge il catalogo e chiede `Delete catalog 5 "Sedi"? [y/N]` (il nome `it`, o la prima
lingua); `--yes` salta la conferma ed è obbligatorio senza un terminale interattivo (altrimenti
codice di uscita **2**). `restore` non chiede niente.

```bash
pynteracta catalogs delete 5            # → Catalog 5 deleted
pynteracta catalogs restore 5           # → Catalog 5 restored
pynteracta --output json catalogs delete 5 --yes   # {"catalog_id": 5, "deleted": true}
```

#### `catalogs create-entry CATALOG_ID` { #catalogs-create-entry-catalog_id }

```bash
pynteracta catalogs create-entry 5 --label it=Bologna --external-id BO
pynteracta catalogs create-entry 5 --label it=Imola --parent-entry 10 --parent-entry 11
```

Tabella: `entry_id`, `catalog_id`, `label`, `external_id`, `next_occ_token`.

#### `catalogs edit-entry CATALOG_ID ENTRY_ID` { #catalogs-edit-entry-catalog_id-entry_id }

Una **patch** come `catalogs edit`: Interacta sostituisce la mappa delle etichette e svuota l'id
esterno e le voci padre che mancano nella richiesta, quindi il comando rimanda la mappa delle
etichette (aggiornata da `--label`), le voci padre (sostituite per intero da `--parent-entry`) e
l'id esterno (sostituito da `--external-id`).

```bash
pynteracta catalogs edit-entry 5 100 --label en=Bologna
pynteracta catalogs edit-entry 5 100 --external-id BO2
```

#### `catalogs delete-entry CATALOG_ID ENTRY_ID` e `catalogs restore-entry CATALOG_ID ENTRY_ID` { #catalogs-delete-entry-catalog_id-entry_id-and-catalogs-restore-entry-catalog_id-entry_id }

Come `delete` e `restore`, con la conferma `Delete entry 100 "Bologna" of catalog 5? [y/N]` e i
messaggi `Entry 100 of catalog 5 deleted|restored` (`--output json`: `{"catalog_id": 5,
"entry_id": 100, "deleted": …}`).

---

## Comandi `attachments` { #attachments-commands }

Leggono i metadati degli allegati, il dettaglio di un singolo allegato e la loro visibilità.

> **Nota sul raggruppamento delle risorse (D-v0.3-1):** tutti e tre gli endpoint degli allegati
> stanno nel gruppo `attachments` della CLI, anche se `attachments get` chiama un percorso
> dell'API sotto `communication/posts/data/attachment-detail-by-id/{id}`. Il prefisso dell'URL è
> un dettaglio di implementazione del server; il gruppo di risorse è `attachments`.

> **`--web-url` manca di proposito (D-v0.3-3b):** gli allegati da soli non hanno un URL di
> collegamento diretto canonico nell'applicazione web di Interacta. `--output`, `--full`,
> `--fields` ed `--export` si combinano come al solito.

> **Tabella predefinita = solo metadati (D-v0.3-3a):** la tabella predefinita mostra `id`,
> `name`, `content_mime_type`, `size` e `type` (con `--fields` usa il camelCase `contentMimeType`).
> Gli URL di scaricamento e di anteprima `temporaryContent*Link`, di breve durata, si vedono solo
> con `--full`, `--fields`, `--export` o `--output json`.

### `attachments list` { #attachments-list }

Elenca tutti gli allegati di un post.

```bash
pynteracta attachments list --post 21269
pynteracta attachments list --post 21269 --all --page-size 50
pynteracta attachments list --post 21269 --output json --full
pynteracta attachments list --post 21269 --type 1 --mime-category multimedia
pynteracta attachments list --post 21269 --order-by name --order-asc
```

Opzioni di filtro:

| Opzione | Descrizione |
|---|---|
| `--type INT` | Filtra per tipo di allegato (1=STORAGE, 2=DRIVE). Ripetibile. |
| `--entity-type INT` | Filtra per tipo di entità (1=POST, 2=TASK, 3=COMMENT, 4=POST_FILE_PICKER, 5=SCREEN_FILE_PICKER). Ripetibile. |
| `--mime-type TEXT` | Filtra per tipo MIME. Ripetibile. |
| `--mime-category TEXT` | Filtra per categoria MIME: `multimedia` o `other`. |
| `--order-by TEXT` | Campo di ordinamento: `name`, `mimeType`, `size`, `creatorUserId`, `creationTimestamp`, `entityType`. |
| `--order-desc / --order-asc` | Direzione dell'ordinamento (predefinita: decrescente). |

I filtri più di nicchia (`aiSupportedFilter`, `postFilePickerFieldId`,
`wfScreenFilePickerFieldId`, `language`) non hanno un'opzione nella CLI; per quelli usa l'API
Python `list_for_post_raw(req)`.

### `attachments get ATTACHMENT_ID` { #attachments-get-attachment_id }

Legge un singolo allegato dato il suo id.

```bash
pynteracta attachments get 3001
pynteracta attachments get 3001 --output json --full
```

La risposta comprende le informazioni di base del post a cui appartiene (`post_id` nella tabella
selezionata). I link temporanei al contenuto si vedono con `--full` o `--output json`.

### `attachments check-visibility ATTACHMENT_ID...` { #attachments-check-visibility-attachment_id }

Controlla quali degli id di allegato indicati sono visibili al soggetto corrente.

```bash
pynteracta attachments check-visibility 3001 3002
pynteracta attachments check-visibility 3001 --output json
```

### `attachments upload PATH` { #attachments-upload-path }

Carica un file nello storage temporaneo del tenant e stampa il suo riferimento: `name`,
`content_ref` e `temporary_download_url` (un link firmato che scade). Il riferimento si può
allegare con `--json` (`{"attachments": [{"name": …, "contentRef": …}]}`); `--attach` sui comandi
di scrittura fa il caricamento al posto tuo. `--name` carica il file con un altro nome. Un file
rifiutato dallo storage termina con codice **11**; non si riprova niente.

```bash
pynteracta attachments upload report.pdf
pynteracta attachments upload report.pdf --name "Q4 report.pdf" --output json
```

`--output json --full` stampa la risposta completa del server, compresi i campi della policy di
caricamento firmata: sono credenziali temporanee, tieni riservato quell'output.

---

## Comandi `groups` { #groups-commands }

Elencano i gruppi e i loro membri, e leggono il dettaglio di un gruppo. `groups get` usa
l'endpoint `admin/manage/groups/{groupId}/edit` (restituisce i membri e l'`occToken`).
`--web-url` su `groups get` porta direttamente alla pagina del gruppo nell'area admin.

### `groups list` { #groups-list }

```bash
pynteracta groups list
pynteracta groups list --filter engineering
pynteracta groups list --order-by name --order-asc --all
pynteracta groups list --status 1 --status 2 --workspace 10   # filtri ripetibili
pynteracta groups list --web-url                              # aggiunge l'URL del gruppo nell'area admin
pynteracta groups list --output json
```

L'ordinamento passa internamente da `order_type_id`; valori validi di `--order-by`: `name`,
`email`. `--status INT` (→ `statusFilter`) e `--workspace INT` (→ `workspaceIds`) sono
ripetibili. Qui `--filter TEXT` è il filtro **full-text** su nome ed email, non il passaggio
generico `KEY=VALUE` disponibile in `posts list` / `users list`.

### `groups members GROUP_ID` { #groups-members-group_id }

```bash
pynteracta groups members 201
pynteracta groups members 201 --all --page-size 50
pynteracta groups members 201 --output json
```

### `groups get GROUP_ID` { #groups-get-group_id }

```bash
pynteracta groups get 201
pynteracta groups get 201 --web-url     # comprende l'URL del gruppo nell'area admin
pynteracta groups get 201 --output json --full
```

`occ_token` è il concurrency token per `groups edit` e `groups edit-members` (si vede con
`--full` o `--output json`). `creation_timestamp` compare come data e ora UTC in tabella e come
epoch-ms in JSON/YAML, come in `posts get`.

### `groups create` { #groups-create }

Crea un gruppo. **Vengono inviati solo i campi che indichi.**

```bash
pynteracta groups create --name QA --email qa@tenant.example.com --member 1042 --member 1099
pynteracta groups create --name "Service accounts" --system      # visible: false
pynteracta groups create --json body.json --output json --full
```

| Opzione | Campo della richiesta |
|---|---|
| `--name`, `--email`, `--external-id` | `name`, `email`, `externalId` |
| `--visible` / `--system` | `visible` (`true` = utilizzabile nelle menzioni, `false` = gruppo di sistema) |
| `--member ID` (ripetibile) | `memberIds` |
| `--json FILE\|-` | qualunque campo di `CreateGroupRequestDTO` (le chiavi sconosciute vengono rifiutate) |

La tabella predefinita mostra `group_id`, `name`, `email`, `visible`, `members_count`,
`next_occ_token`.

### `groups edit GROUP_ID` { #groups-edit-group_id }

Modifica un gruppo. Stesse opzioni di `groups create` tranne `--member`: i membri si cambiano con
`groups edit-members`, mai qui.

Il comando si comporta come una **patch**: i campi che non indichi mantengono il loro valore.
L'endpoint di modifica di Interacta vuole `name` e svuota l'email, l'id esterno e la visibilità
che mancano nella richiesta, quindi il comando legge prima il form di modifica e rimanda nome,
email, id esterno, visibilità **e l'elenco dei membri così come è stato letto**, sostituiti prima
da `--json` e poi dalle opzioni. `--json` con `memberIds` sostituisce l'intero elenco.

```bash
pynteracta groups edit 201 --name "QA team"
pynteracta groups edit 201 --system --occ-token 6     # invia il token 6 invece di quello letto
```

`409` → codice di uscita **9** con `Group 201 changed since it was read: fetch it again and
retry`; il comando non riprova mai da solo.

### `groups edit-members [GROUP_ID]` { #groups-edit-members-group_id }

Aggiunge e rimuove membri. Con un `GROUP_ID`, `--add ID` e `--remove ID` (ripetibili, almeno uno)
cambiano quel gruppo, con il token letto dal suo form di modifica o con quello di `--occ-token`
(e allora non si legge niente):

```bash
pynteracta groups edit-members 201 --add 1042 --add 1099 --remove 1007
pynteracta groups edit-members 201 --add 1042 --occ-token 6
```

Senza un `GROUP_ID`, `--json FILE|-` modifica più gruppi in una sola richiesta
(`EditMultipleGroupsMembersRequestDTO`: `groupMembers`, un `{id, occToken, addUserIds,
deleteUserIds}` per gruppo). Il server risponde `200` con i gruppi riusciti e quelli cambiati nel
frattempo; l'output ha una riga per gruppo con `result` = `success` o `concurrency_error`, e il
comando termina con codice **9** se almeno un gruppo è in conflitto. Non si riprova niente.

```bash
pynteracta groups edit-members --json members.json
pynteracta groups edit-members --json members.json --output json
```

La tabella predefinita mostra `group_id`, `name`, `members_count`, `next_occ_token` (il token
restituito dal server, valido per la modifica successiva dei membri) e, nella modifica multipla,
`result`.

### `groups delete GROUP_ID` { #groups-delete-group_id }

Elimina un gruppo. Il gruppo viene prima letto, e il suo id e il suo nome compaiono in una
richiesta di conferma (`Delete group 201 "QA"? [y/N]`). `--yes` (`-y`) salta la conferma; senza
un terminale interattivo è **obbligatorio** (codice di uscita 2, non viene eliminato niente).

```bash
pynteracta groups delete 201
pynteracta groups delete 201 --yes --output json   # {"group_id": 201}
```

---

## Comandi `hashtags` { #hashtags-commands }

Elencano gli hashtag di una community. Usano l'endpoint dell'area admin.

### `hashtags list COMMUNITY_ID` { #hashtags-list-community_id }

```bash
pynteracta hashtags list 79
pynteracta hashtags list 79 --name engineering
pynteracta hashtags list 79 --include-deleted --all
pynteracta hashtags list 79 --output json
pynteracta hashtags list 79 --export hashtags.csv
```

---

## Comandi `admin-manage` { #admin-manage-commands }

Comandi di **lettura dei form**, solo per amministratori: ognuno legge lo stato modificabile di
un'entità (gli endpoint `GET admin/manage/.../edit`) insieme a un `occToken` per le operazioni di
scrittura. Le credenziali degli utenti si scrivono con `users edit-credentials`, cataloghi e voci
con i comandi di scrittura di `catalogs`, il workspace con `admin-manage edit-workspace`.

L'`occToken` **non** compare nella tabella predefinita dei comandi di lettura; si raggiunge con
`--full`, `--output json` o `--export` (insieme a `--full`). Questi comandi non hanno l'opzione
`--web-url` (sono form dell'area admin, non pagine per gli utenti).

### `admin-manage workspace WORKSPACE_ID` { #admin-manage-workspace-workspace_id }

```bash
pynteracta admin-manage workspace 88
pynteracta admin-manage workspace 88 --output json --full
pynteracta admin-manage workspace 88 --fields id,name
```

Tabella predefinita: `id`, `name`, `admin_users_count`, `member_users_count`,
`admin_groups_count`, `member_groups_count`. Il blocco modificabile `contentData` (nome,
descrizione, membri) sta in `.raw`.

### `admin-manage catalog CATALOG_ID` { #admin-manage-catalog-catalog_id }

```bash
pynteracta admin-manage catalog 5
pynteracta admin-manage catalog 5 --output json
```

Tabella predefinita: `id`, `name` (mappa per lingua), `deleted`, `community_associations_count`.

### `admin-manage catalog-entry CATALOG_ID ENTRY_ID` { #admin-manage-catalog-entry-catalog_id-entry_id }

```bash
pynteracta admin-manage catalog-entry 5 100
pynteracta admin-manage catalog-entry 5 100 --output json --full
```

Tabella predefinita: `id`, `label` (mappa per lingua), `external_id`, `deleted`, `parents_count`.

### `admin-manage user-credentials USER_ID` { #admin-manage-user-credentials-user_id }

```bash
pynteracta admin-manage user-credentials 1042
pynteracta admin-manage user-credentials 1042 --output json
```

Tabella predefinita: `has_google_credentials`, `has_microsoft_credentials`,
`has_custom_credentials`, `custom_username`, `custom_active`. La configurazione completa per
provider sta in `.raw`; `occ_token` è il token per `users edit-credentials --occ-token`.

### `admin-manage edit-workspace WORKSPACE_ID` { #admin-manage-edit-workspace-workspace_id }

Modifica un workspace: nome, descrizione, membri, ruoli, immagine di copertina e logo.

```bash
pynteracta admin-manage edit-workspace 88 --add-user 1042 --remove-group 7
pynteracta admin-manage edit-workspace 88 --name "Operations" --description it="Spazio operazioni"
pynteracta admin-manage edit-workspace 88 --add-user-role 1042=4 --remove-role-association 9
pynteracta admin-manage edit-workspace 88 --cover cover.png --logo logo.png
```

Il comando è una **patch**: Interacta vuole il nome a ogni modifica (altrimenti
`400 REQUIRED_FIELD`), quindi il comando legge prima il form di modifica e rimanda nome,
traduzioni e descrizione così come sono stati letti, aggiornati da `--name`,
`--description LANG=TEXT` (ripetibile) e `--json` (mappe unite una lingua alla volta), insieme ai
membri e ai ruoli che aggiungi o rimuovi. `--add-user-role USER_ID=ROLE_ID` e
`--add-group-role GROUP_ID=ROLE_ID` sono ripetibili; una coppia malformata termina con codice
**2**. Le traduzioni del nome passano da `--json`. Senza alcuna opzione e senza `--json` il
comando termina con codice **2** e non invia niente.

`--cover PATH` e `--logo PATH` caricano prima i file (in quest'ordine, con il meccanismo di
`attachments upload`) e si fermano al primo caricamento fallito con codice di uscita **11**,
prima dell'invio della modifica. Il concurrency token è quello appena letto, oppure
`--occ-token`. Dopo la modifica il form viene letto di nuovo e mostrato, perché la risposta della
modifica non ha i conteggi dei membri (se quella lettura fallisce, la modifica resta fatta: un
avviso, la risposta della modifica e codice di uscita 0).

Tabella: `id`, `name`, `admin_users_count`, `member_users_count`, `admin_groups_count`,
`member_groups_count`, `occ_token`. `409` → codice di uscita **9** con `Workspace 88 changed
since it was read: fetch it again and retry`; non si riprova niente.

---

## Comandi `tasks` { #tasks-commands }

Leggono il dettaglio dei task e, dalla 0.10.0, creano, modificano ed eliminano task. Un task appartiene a un post (`post_id`); `--web-url` porta direttamente al **post a cui appartiene**, perché i task non hanno una vista web propria (D-v0.4-3).

La tabella predefinita mostra i campi selezionati: `id`, `post_id`, `title`, `state`, `priority`,
`description` (`descriptionPlainText` troncato), `attachments_count`, `creation_timestamp`.
`descriptionDelta` (JSON rich text di Quill) e i dati dei sondaggi (`surveyData`,
`surveyDataCommentsInfo`) si raggiungono solo con `--full` o `--output json` attraverso `.raw`
(D-v0.4-4).

### `tasks get TASK_ID` { #tasks-get-task_id }

Legge un singolo task dato il suo id.

```bash
pynteracta tasks get 7001
pynteracta tasks get 7001 --output json
pynteracta tasks get 7001 --output json --full
pynteracta tasks get 7001 --web-url        # comprende l'URL del post a cui appartiene
pynteracta tasks get 7001 --fields id,title,state
pynteracta tasks get 7001 --export tasks.csv
```

`creation_timestamp` compare come data e ora UTC in tabella e come epoch-ms in JSON/YAML, come in
`posts get`.

**`state` o `currentWorkflowState`:** `state` è un codice intero che rappresenta il ciclo di vita
del task (aperto, chiuso e così via). `currentWorkflowState` è il DTO dello stato del workflow del
post e si raggiunge solo con `.raw.currentWorkflowState` (D-v0.4-3, Q-v0.4-3).

### `tasks create POST_ID` { #tasks-create-post_id }

Crea un task su un post. I campi semplici vengono dalle opzioni; sotto-task e allegati
(riferimenti a file che il server conosce già) vengono da `--json FILE`, oppure da `--json -` per
leggere il body da stdin. Le opzioni prevalgono sulle chiavi del body JSON. **Vengono inviati solo
i campi che indichi.**

```bash
pynteracta tasks create 21269 --title "Prepare the quarterly report" --priority 2 \
    --assignee-user 1042 --watcher-user 1042 --watcher-user 1099 \
    --expiration 2026-12-31T18:00 --timezone Europe/Rome
pynteracta tasks create 21269 --json body.json            # body completo della richiesta da un file
echo '{"title": "From stdin", "subTasks": [{"description": "Step 1"}]}' \
    | pynteracta tasks create 21269 --json -
pynteracta tasks create 21269 --title T --output json --full   # risposta completa, nextOccToken compreso
```

| Opzione | Campo della richiesta |
|---|---|
| `--title` | `title` |
| `--description` | `descriptionPlainText` |
| `--expiration`, `--timezone` | `expiration` (`{datetime, timezone}`) |
| `--priority` | `priority` |
| `--assignee-user`, `--assignee-group` | `assigneeUserId`, `assigneeGroupId` |
| `--watcher-user`, `--watcher-group` (ripetibili) | `watcherUserIds`, `watcherGroupIds` |
| `--client-uid` | `clientUid` |
| `--attach PATH` (ripetibile) | `attachments` (file caricato, dopo quelli di `--json`) |
| `--json FILE\|-` | qualunque campo di `CreateTaskRequestDTO` (le chiavi sconosciute vengono rifiutate) |

`--expiration` è una data e ora ISO 8601. Senza scostamento viene letta nel fuso di `--timezone`
(nome IANA, predefinito `Europe/Rome`); con uno scostamento esplicito (`2026-12-31T18:00+01:00`)
il valore viene inviato in UTC. La tabella predefinita mostra `id`, `post_id`, `title`, `state`,
`priority`, `expiration`, `assignee`; `--output json --full` restituisce la risposta completa del
server.

### `tasks edit TASK_ID` { #tasks-edit-task_id }

Modifica un task. Stesse opzioni di `tasks create`, più `--remove-watcher-user` e
`--remove-watcher-group` (`--watcher-*` aggiungono osservatori, `--remove-watcher-*` li tolgono).
`--attach PATH` carica un file e lo aggiunge (`addAttachments`); un caricamento fallito termina
con codice **11** e il task non cambia.

Il comando si comporta come una **patch**: i campi che non indichi mantengono il loro valore.
L'endpoint di modifica di Interacta sostituisce l'intero task e svuota tutto ciò che manca nella
richiesta (e rifiuta un task senza assegnatario o senza scadenza), quindi il comando legge prima
il task e rimanda titolo, descrizione formattata, scadenza, priorità, assegnatario e sotto-task,
sostituiti prima da `--json` e poi dalle opzioni. `--description` sostituisce la descrizione
formattata con testo semplice. I sotto-task rimandati in questo modo vengono ricreati dal server
con id nuovi. Osservatori e allegati non vengono rimandati: hanno una propria logica di aggiunta e
rimozione.

```bash
pynteracta tasks edit 7001 --title "Review quarterly report (updated)"
pynteracta tasks edit 7001 --occ-token 3 --priority 1          # invia il token 3 invece di quello letto
pynteracta tasks edit 7001 --watcher-user 1099 --remove-watcher-user 1042
```

Interacta protegge le modifiche con un optimistic concurrency token (`occToken`). Il comando
usa il token che legge; `--occ-token N` invia invece `N` (la lettura avviene comunque, per
conservare gli altri campi). Se il task è cambiato dopo la lettura, il server risponde `409` e il
comando termina con codice **9** e il messaggio `The resource changed since it was read (occToken
mismatch): fetch it again and retry.` Il comando non riprova mai da solo.

### `tasks delete TASK_ID` { #tasks-delete-task_id }

Elimina un task. Il task viene prima letto, e il suo id e il suo titolo compaiono in una richiesta
di conferma (`Delete task 7001 "Review quarterly report"? [y/N]`). `--yes` (`-y`) salta la
conferma. Senza un terminale interattivo `--yes` è **obbligatorio**: il comando si rifiuta (codice
di uscita 2) e non viene eliminato niente.

```bash
pynteracta tasks delete 7001                 # conferma interattiva
pynteracta tasks delete 7001 --yes           # per gli script
pynteracta tasks delete 7001 -y --output json   # {"task_id": 7001, "post_id": 21269}
```

---

## Comandi `mcp` { #mcp-commands }

Il server MCP, in locale su stdio o come server di rete, e il ponte verso il server di rete. Vedi
le guide: [Server MCP locale](../guides/mcp-server.md) (strumenti, configurazione del client,
scritture dei task), [Server MCP di rete](../guides/mcp-network-server.md) (gestione del servizio) e
[Collegarsi al server MCP di rete](../guides/mcp-bridge.md) (Claude Code e Claude Desktop).

### `mcp serve` { #mcp-serve }

```bash
pynteracta mcp serve
pynteracta mcp serve --profile work
pynteracta mcp serve --profile work --enable-task-writes
pynteracta mcp serve --profile work --enable-writes comments,posts --write-communities 12 --dry-run-writes
pynteracta --log-level DEBUG --audit-log-file ~/pynteracta-mcp-audit.log mcp serve
```

Avvia un server MCP su stdio, che agisce con l'identità del profilo. È fatto per essere avviato da
un client MCP (Claude Desktop, Claude Code), non per l'uso interattivo: legge il protocollo dallo
standard input e resta attivo finché il client non lo chiude.

| Opzione | Descrizione |
|---|---|
| `--profile TEXT` | Profilo da usare (predefinito: il profilo corrente; funziona anche il `--profile` globale). |
| `--enable-task-writes` | Espone anche `create_task`, `edit_task` e `delete_task`: equivale a `--enable-writes tasks`. |
| `--enable-writes TEXT` | Gruppi di scrittura da esporre: `tasks`, `comments`, `posts`, `workflow`; separati da virgola o ripetuti. Senza questa opzione (e senza `--enable-task-writes`) il server è di sola lettura. |
| `--write-communities TEXT` | Id delle community in cui le scritture sono consentite; separati da virgola o ripetuti. Obbligatoria con `comments`, `posts` e `workflow`; quando c'è vale anche per i task. |
| `--max-writes TEXT` | Tetto alle scritture di tutti i gruppi accesi, task compresi (predefinito `20`): per processo su stdio, per persona in rete. |
| `--dry-run-writes` | Ogni strumento di scrittura restituisce metodo, percorso e body che invierebbe, e non invia niente. |

Su stdio le opzioni di scrittura sono l'unico modo per accendere le scritture: non c'è una
variabile d'ambiente né un'impostazione del profilo per farlo. Un gruppo sconosciuto, un id di
community o un tetto che non sia un numero intero di almeno 1, oppure `comments`, `posts` o
`workflow` senza `--write-communities`, terminano con codice `2` e indicano l'opzione. Vedi
[Scritture](../guides/mcp-server.md#writes) nella guida.

- Serve l'extra `mcp`: senza, il comando termina con codice `2` e indica `pynteracta[mcp]`.
- Un profilo sconosciuto o una configurazione non valida terminano con codice `2` prima che parta
  il protocollo.
- L'avvio del server non fa richieste di rete e non apre mai il browser: accedi prima con
  `auth login --google`.
- Lo standard output porta solo il protocollo; i log vanno sullo standard error, a ogni
  `--log-level`.
- Con un profilo con service account il server parte e avvisa sullo standard error che agisce con
  un'identità tecnica.

#### Server di rete: `--transport http` { #network-server-transport-http }

```bash
pynteracta mcp serve --transport http \
  --public-url https://mcp.example.org \
  --web-client-id 000000000000-example.apps.googleusercontent.com \
  --client-secret-file /etc/pynteracta/client_secret \
  --server-key-file /etc/pynteracta/server.key
```

Avvia lo stesso server via HTTP, che agisce con l'identità personale di chi accede attraverso di
esso con il proprio account Google. Le opzioni di scrittura qui sopra funzionano anche qui, anche
come `PYNTERACTA_MCP_ENABLE_WRITES`, `PYNTERACTA_MCP_WRITE_COMMUNITIES`,
`PYNTERACTA_MCP_MAX_WRITES`, `PYNTERACTA_MCP_DRY_RUN_WRITES` o come chiavi di `[mcp_server]`, e il
tetto alle scritture vale per persona. Ogni impostazione può venire anche da una variabile
`PYNTERACTA_MCP_<NAME>` o dalla tabella `[mcp_server]` di `config.toml` (precedenza: opzione >
variabile > file > predefinito); i segreti si danno solo come file.

| Opzione | Descrizione |
|---|---|
| `--transport [stdio\|http]` | `stdio` (predefinito) o `http`. Le opzioni qui sotto richiedono `http`: con `stdio` terminano con codice `2`. |
| `--host TEXT` | Indirizzo su cui restare in ascolto (predefinito `127.0.0.1`). |
| `--port INTEGER` | Porta su cui restare in ascolto (predefinita `8765`). |
| `--public-url TEXT` | URL pubblico `https` del server, come lo raggiungono i client e Google (obbligatorio). |
| `--web-client-id TEXT` | Id del client OAuth "Web" di Google dell'organizzazione (obbligatorio). |
| `--client-secret-file PATH` | File con il client secret del client "Web", permessi `600` (obbligatorio). |
| `--server-key-file PATH` | File con la chiave del server, almeno 32 byte, permessi `600` (obbligatorio). |
| `--state-dir PATH` | Cartella dello stato cifrato del server, permessi `700` (predefinita `mcp-server` nella cartella dei dati dell'utente). |
| `--tls-cert-file PATH`, `--tls-key-file PATH` | Certificato e chiave TLS; senza, il server parla HTTP in chiaro dietro un reverse proxy. |
| `--session-idle-timeout FLOAT` | Secondi senza chiamate dopo i quali la sessione di una persona viene chiusa (predefinito `3600`). |
| `--max-sessions INTEGER` | Sessioni tenute in memoria (predefinito `200`). |
| `--rate-limit INTEGER` | Chiamate agli strumenti per persona al minuto (predefinito `60`). |
| `--client-registration-ttl INTEGER` | Secondi di durata della registrazione di un client MCP dopo il suo ultimo token (predefinito `2592000`, 30 giorni; al massimo `315360000`, 10 anni). |

- Rifiutati all'avvio con codice `2`, prima di aprire la porta: un profilo con service account,
  impostazioni di scrittura non valide, `audit_log_bodies` o `audit_log_raw` nel profilo, un URL
  pubblico non `https` fuori da `localhost`/`127.0.0.1`, impostazioni mancanti, file dei segreti
  mancanti, vuoti o leggibili da altri, una chiave del server più corta di 32 byte, una cartella
  dello stato leggibile da altri, una coppia TLS incompleta, una chiave sconosciuta in
  `[mcp_server]`.
- Vedi la guida [Server MCP di rete](../guides/mcp-network-server.md).

### `mcp bridge` { #mcp-bridge }

```bash
pynteracta mcp bridge --url https://mcp.example.org/mcp
pynteracta mcp bridge --url https://mcp.example.org/mcp --login-timeout 120
pynteracta mcp bridge --logout --url https://mcp.example.org/mcp
```

Un processo locale su stdio che inoltra tutto a un server MCP di rete, per i client che avviano
solo processi locali (Claude Desktop). Lo avvia il client MCP.

| Opzione | Descrizione |
|---|---|
| `--url TEXT` | URL del server MCP di rete (obbligatorio). |
| `--login-timeout FLOAT` | Secondi di attesa per l'accesso nel browser (predefinito `300`). |
| `--logout` | Toglie dal portachiavi di sistema i token del ponte per quel server, senza rete, e termina con `0` (una nota dice quando non c'era niente da togliere). |

- Al primo collegamento apre il browser per l'accesso; i suoi token restano nel portachiavi di
  sistema, in voci legate all'URL. Due ponti avviati insieme accedono una sola volta.
- Senza un portachiavi di sistema (o con un backend su file in chiaro) termina con codice `2`
  prima di parlare il protocollo; non scrive mai token su un file.
- Lo standard output porta solo il protocollo; i log vanno sullo standard error.
- Serve l'extra `mcp`: senza, il comando termina con codice `2` e indica `pynteracta[mcp]`.
- Vedi [Collegarsi al server MCP di rete](../guides/mcp-bridge.md).

---

## Codici di uscita { #exit-codes }

| Codice | Significato |
|---|---|
| 0 | Successo |
| 1 | Errore generico della CLI (argomenti sbagliati, I/O) |
| 2 | Errore di configurazione |
| 3 | Errore di autenticazione |
| 4 | Permesso negato |
| 5 | Non trovato |
| 6 | Errore di convalida |
| 7 | Errore di trasporto |
| 8 | Errore del server |
| 9 | Conflitto: la risorsa è cambiata dopo la lettura (`409`, `occToken` non corrispondente); leggila di nuovo e riprova |
| 10 | Errore interno inatteso |
| 11 | Caricamento rifiutato dallo storage (`--attach`, `attachments upload`, `posts edit-attachments`, `posts create-event/edit-event/copy-event --cover`, `admin-manage edit-workspace --cover/--logo`): non è stato scritto niente |
