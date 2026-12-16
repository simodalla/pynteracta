# Users and credentials

`users` searches the users of the tenant, shows your own account and, with admin permissions,
creates, edits and deletes users.

## Examples

### Find the id of a user

Most commands want an id, not a name. `--full-text` searches name, surname and email.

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

### Find who no longer signs in

First count them, then look at the list:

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

### Create a user with a generated password

The password is in the output: hand it over safely.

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

### Change one field of a user

The fields you do not mention keep their value.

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

## `users list`

Lists system users. Requires admin permissions.

```bash
pynteracta users list
pynteracta users list --all                  # paginate automatically
pynteracta users list --full-text rossi --page-size 20
pynteracta users list --all --web-url        # include web URL column
pynteracta users list --output json

# Filter by status, workspace, community (all repeatable)
pynteracta users list --status 1 --status 2
pynteracta users list --workspace 10 --community 20 --community 21
pynteracta users list --role ADMIN

# Date range (ISO-8601, epoch-ms, or datetime all accepted by the Python API)
pynteracta users list --created-from 2025-01-01 --created-to 2025-06-30

# Users who have not logged in since 2026-01-01
pynteracta users list --last-access-to 2026-01-01

# Ordering
pynteracta users list --order-by lastName --desc
pynteracta users list --order-by lastName --asc

# Generic passthrough for long-tail filters (true/false and integers are typed)
pynteracta users list --filter external_id_full_text_filter=EXT-1 --filter reduced_profile=false

# Count matching users (prints just the number), resume from a page token
pynteracta users list --status 2 --count
pynteracta users list --page-size 50 --page-token eyJwYWdlIjoyfQ
```

`--page-token` and `--count` behave exactly as on [`posts list`](posts.md#posts-list): the follow-up token goes to stderr, `--count` prints only the total, and neither can be
combined with `--all`.

See [Filtering and sorting users](../../guides/filtering-users.md) for the Python API counterpart of
every flag, the passthrough fields, and pagination patterns.

**Filter and ordering flags:**

| Flag | Description |
|---|---|
| `--full-text TEXT` | Full-text filter on name, surname, and email (`fullTextFilter`). |
| `--status INT` | Filter by user status id (`statusFilter`). Repeatable. |
| `--workspace INT` | Filter by workspace id (`workspaceIds`). Repeatable. |
| `--community INT` | Filter by community id (`communityIds`). Repeatable. |
| `--role TEXT` | Filter by role (`role`). |
| `--created-from TEXT` | Creation date lower bound (ISO-8601 string or epoch-ms integer). |
| `--created-to TEXT` | Creation date upper bound. |
| `--last-access-from TEXT` | Last-access date lower bound (ISO-8601 string or epoch-ms integer). |
| `--last-access-to TEXT` | Last-access date upper bound. |
| `--order-by TEXT` | Sort field id (mapped to `orderTypeId`, passthrough — no client-side validation). |
| `--desc / --asc` | Sort direction (`orderDesc`). Only sent when specified. |

**Generic passthrough (`--filter KEY=VALUE`):**

For `ListSystemUsersRequestDTO` fields not exposed as explicit flags (e.g.
`business_unit_ids`, `area_ids`, `manager_ids`, `lang`, `login_provider_filter`, name/email
prefixes), pass `KEY=VALUE`. The key is converted from `snake_case` to `camelCase`. Values are
typed: `true`/`false` become booleans, integer literals become integers, everything else stays a
string. List fields are still only reachable via the dedicated repeatable flags above. Repeatable.

## `users me`

Returns the **account/identity record** of the authenticated principal.
Calls `GET /core/auth/current-user-data` (`CurrentUserDataResponseDTO`).

*Use this when* you want account-level data — who is logged in, account status, account ID.

```bash
pynteracta users me
pynteracta users me --output json
```

## `users profile`

Returns the **people-directory profile** of the authenticated principal.
Calls `GET /core/user-profile/info` (`UserProfileInfoDTO`).

*Use this when* you want the richer profile fields shown in the Interacta People section —
avatar, job title, contact details, profile visibility.

```bash
pynteracta users profile
pynteracta users profile --output json
```

!!! note "me vs profile"
    `users me` and `users profile` call two different endpoints and return different data shapes.
    `me` is the identity/authentication record; `profile` is the people-directory record.

## `users get-for-edit`

Fetches a user's editable record by user ID. **Requires admin permissions on the target user.**

```bash
pynteracta users get-for-edit 5225
pynteracta users get-for-edit 5225 --web-url
```

## `users create`

Create a user (admin). Simple fields come from flags; preferences, info, settings and the profile
photo come from `--json FILE`, or `--json -` to read the body from stdin. Flags override the keys
of the JSON body. **Only the fields you give are sent.**

```bash
pynteracta users create --first-name Maria --last-name Rossi \
    --contact-email m.rossi@tenant.example.com \
    --username m.rossi@tenant.example.com --generate-password
pynteracta users create --first-name Maria --last-name Rossi --username m.rossi@tenant.example.com \
    --password-stdin < password.txt            # the first line of stdin is the password
pynteracta users create --first-name Maria --last-name Rossi --username m.rossi@tenant.example.com \
    --password-stdin                           # in a terminal: hidden prompt, asked twice
pynteracta users create --json body.json --google-account m.rossi@tenant.example.com
pynteracta users create --first-name M --last-name R --output json --full   # whole response
```

| Option | Request field |
|---|---|
| `--first-name`, `--last-name` | `firstname`, `lastname` |
| `--contact-email`, `--private-email`, `--external-id` | `contactEmail`, `privateEmail`, `externalId` |
| `--google-account EMAIL`, `--microsoft-account EMAIL` | `userCredentialsConfiguration.google` / `.microsoft` (`enabled: true`) |
| `--username U` | `userCredentialsConfiguration.custom` (`active: true`) |
| `--generate-password`, `--password-stdin` | `resetUserCustomCredentialsCommand.generatePassword` / `.password` |
| `--force-password-change` | `resetUserCustomCredentialsCommand.forceCredentialsExpiration` |
| `--notify-email ADDR` (repeatable) | `resetUserCustomCredentialsCommand.emailNotifyRecipients` |
| `--json FILE\|-` | any field of `CreateUserRequestDTO` (unknown keys are rejected) |

**Password.** There is no `--password VALUE`: an argument ends up in the shell history and in
`ps`. `--password-stdin` reads the first line of standard input when it is not a terminal, and
asks with a hidden prompt (repeated for confirmation) when it is; `--generate-password` lets the
server generate it. The two flags together, or `--password-stdin` with `--json -`, are usage
errors (exit code 2) and nothing is sent. The password can only be set at creation.

The default table shows `user_id`, `next_occ_token`, `generated_password`, `expired_credentials`,
`sent_email_notify`. The generated password is shown **in the output** (table and `json`) because
you have to hand it over; logs, audit log and hooks redact it.

!!! warning "`--export` writes the generated password to the file"
    `users create --generate-password --export users.csv` stores the password in clear text in
    that file. Handle it as a secret or export without `--generate-password`.

Usernames and Google/Microsoft account ids must belong to the tenant's domain, otherwise the
server answers `400` (`INVALID_DOMAIN`, exit code 6).

## `users edit USER_ID`

Edit a user. Same anagraphic flags as `users create` (no credentials: see `users
edit-credentials`), plus `--json` and `--occ-token`.

The command behaves like a **patch**: the fields you do not mention keep their value. Interacta's
edit endpoint requires `firstname` and `lastname` and clears the contact email, private email
and external id that are missing from the request (preferences, info and settings are kept), so
the command reads the edit form first and sends back its first name, last name, contact email,
private email, external id, preferences, info and settings (reduced to the keys the edit DTO
accepts), overridden by `--json` and then by the flags. A field absent from the form is not
invented.

```bash
pynteracta users edit 5225 --last-name Rossi-Bianchi
pynteracta users edit 5225 --json preferences.json          # userPreferences, userInfo, userSettings
pynteracta users edit 5225 --occ-token 43 --external-id HR-77   # send token 43 instead of the one read
```

Interacta protects edits with an optimistic concurrency token (`occToken`). The command uses the
token it reads; `--occ-token N` sends `N` instead (the read still happens, to keep the other
fields). If the user changed since it was read, the server answers `409` and the command exits
with code **9** and the message `User 5225 changed since it was read: fetch it again and retry`.
The command never retries on its own. The default table shows `user_id`, `next_occ_token`,
`account_photo_url`.

## `users edit-credentials USER_ID`

Edit a user's credentials: **only the blocks you mention are sent**, the server keeps the others.

```bash
pynteracta users edit-credentials 5225 --google-account m.rossi@tenant.example.com
pynteracta users edit-credentials 5225 --username m.rossi@tenant.example.com   # custom, active
pynteracta users edit-credentials 5225 --no-custom          # asks for confirmation, then removes
pynteracta users edit-credentials 5225 --no-google --yes    # scripts
pynteracta users edit-credentials 5225 --json creds.json --occ-token 13   # no read at all
```

| Option | Request block |
|---|---|
| `--google-account EMAIL` | `google: {googleAccountId, enabled: true}` |
| `--microsoft-account EMAIL` | `microsoft: {microsoftAccountId, enabled: true}` |
| `--username U` | `custom: {username, active: true}` |
| `--no-google`, `--no-microsoft` | `google` / `microsoft: {enabled: false}` — **removes** the credentials |
| `--no-custom` (or `--custom-inactive`) | `custom: {active: false}` — **removes** the custom credentials |
| `--json FILE\|-` | `userCredentialsConfiguration` of `EditUserCredentialsRequestDTO`; flags override it block by block |
| `--yes`, `-y` | skip the confirmation asked for each removed block |
| `--occ-token N` | send `N` and skip reading the credentials form |

The server has no "disabled" credentials, only removed ones: a username or account id together
with `active`/`enabled` false is rejected (`400` `INVALID_VALUE`). Each `--no-*` asks
`Remove the custom credentials of user 5225? [y/N]`; without an interactive terminal `--yes` is
required (exit code 2, nothing sent). A setting flag and a removing flag on the same block, or no
block at all, are usage errors (exit code 2). The password cannot be changed here. `409` → exit
code **9**, as for `users edit`.

## `users delete USER_ID`

Delete a user. The user is read first and its id and name shown in a confirmation prompt
(`Delete user 5225 "Maria Rossi"? [y/N]`). `--yes` (`-y`) skips the prompt. Without an
interactive terminal `--yes` is **required**: the command refuses (exit code 2) and nothing is
deleted. An unknown user exits with code 5: the tenant answers the edit form with `204` and an
empty body, which the CLI treats as "not found".

```bash
pynteracta users delete 5225                 # interactive confirmation
pynteracta users delete 5225 --yes           # scripts
pynteracta users delete 5225 -y --output json   # {"user_id": 5225}
```
