# Utenti e credenziali { #users-and-credentials }

`users` cerca gli utenti del tenant, mostra il proprio account e, con i permessi di
amministrazione, crea, modifica ed elimina gli utenti.

## Esempi { #examples }

### Trovare l'id di un utente { #find-the-id-of-a-user }

Quasi tutti i comandi vogliono un id, non un nome. `--full-text` cerca in nome, cognome ed email.

```bash
pynteracta users list --full-text rossi
```

```text
                        Users
┏━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ id   ┃ first_name ┃ last_name ┃ email              ┃
┡━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ 1042 │ Maria      │ Rossi     │ m.rossi@example.it │
└──────┴────────────┴───────────┴────────────────────┘
```

### Trovare chi non accede più { #find-who-no-longer-signs-in }

Prima conta gli utenti, poi guarda l'elenco:

```bash
pynteracta users list --last-access-to 2026-01-01 --count
```

```text
1
```

```bash
pynteracta users list --last-access-to 2026-01-01 --all --fields id,firstName,lastName,contactEmail
```

```text
                       Users
┏━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃ id   ┃ firstName ┃ lastName ┃ contactEmail       ┃
┡━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ 1107 │ Anna      │ Verdi    │ a.verdi@example.it │
└──────┴───────────┴──────────┴────────────────────┘
```

### Creare un utente con una password generata { #create-a-user-with-a-generated-password }

La password compare nell'output: consegnala in modo sicuro.

```bash
pynteracta users create --first-name Paolo --last-name Neri \
    --contact-email p.neri@example.it --username p.neri@example.it --generate-password
```

```text
          User 1120 created
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┓
┃ Key                 ┃ Value       ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━┩
│ user_id             │ 1120        │
│ next_occ_token      │ 1           │
│ generated_password  │ Xk7-fake-pw │
│ expired_credentials │ True        │
│ sent_email_notify   │ False       │
└─────────────────────┴─────────────┘
```

### Cambiare un solo campo di un utente { #change-one-field-of-a-user }

I campi che non indichi mantengono il loro valore.

```bash
pynteracta users edit 1107 --external-id HR-1107
```

```text
      User 1107 updated
┏━━━━━━━━━━━━━━━━━━━┳━━━━━━━┓
┃ Key               ┃ Value ┃
┡━━━━━━━━━━━━━━━━━━━╇━━━━━━━┩
│ user_id           │ 1107  │
│ next_occ_token    │ 43    │
│ account_photo_url │       │
└───────────────────┴───────┘
```

## `users list` { #users-list }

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

`--page-token` e `--count` si comportano esattamente come in
[`posts list`](posts.md#posts-list): il token della pagina successiva va su stderr, `--count` stampa
solo il totale, e nessuno dei due si combina con `--all`.

Vedi [Filtrare e ordinare gli utenti](../../guides/filtering-users.md) per la controparte nell'API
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

## `users me` { #users-me }

Restituisce il **record di account e identità** del principal.
Chiama `GET /core/auth/current-user-data` (`CurrentUserDataResponseDTO`).

*Usalo quando* ti servono i dati dell'account: chi ha fatto l'accesso, stato dell'account, id
dell'account.

```bash
pynteracta users me
pynteracta users me --output json
```

## `users profile` { #users-profile }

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

## `users get-for-edit` { #users-get-for-edit }

Legge il record modificabile di un utente dato il suo id. **Servono i permessi di amministratore
sull'utente.**

```bash
pynteracta users get-for-edit 5225
pynteracta users get-for-edit 5225 --web-url
```

## `users create` { #users-create }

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

## `users edit USER_ID` { #users-edit-user_id }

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

## `users edit-credentials USER_ID` { #users-edit-credentials-user_id }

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

## `users delete USER_ID` { #users-delete-user_id }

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
