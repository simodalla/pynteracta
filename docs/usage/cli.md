# CLI Reference

## Global options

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

See [Audit Logging](logging.md) for full details on redaction guarantees, file format, and security considerations.

### Output format

`--output` controls the rendering format. It can be placed either **before** the command path
(global position) or **after** a data-emitting command (per-command position). The short form
`-o` exists **only** in the per-command position. When both are supplied the command-level value
wins.

```bash
# Global position (before the command path)
pynteracta --output json communities list

# Per-command position (after the command name)
pynteracta communities details 79 --output json

# Short flag works too
pynteracta communities details 79 -o yaml
```

Every data-emitting command (`auth whoami`, `auth status` and all sub-commands of `users`, `posts`,
`communities`, `catalogs`, `attachments`, `tasks`, `groups`, `hashtags`, `admin-manage`) accepts
`--output` / `-o` directly, together with `--full`, `--fields`, `--export` and `--export-format`.
Configuration meta-commands (`config set`, `config get`, etc.) do not; use the global form if you
need to control their output format.

### `--full` — emit all DTO fields

`--full` is a **per-command** flag available on all data-emitting commands (written after the
command, like `--web-url`). It dumps the complete field set of the underlying API DTO using
`model_dump(by_alias=True, mode="json", exclude_none=True)` — API-native camelCase keys, nested
structure preserved, null/absent fields omitted.

```bash
pynteracta users list --full --output json
pynteracta posts get 21269 --full
pynteracta communities list --full --output yaml
```

With `--output table`, `--full` switches to a **vertical per-record layout**: each record is
printed as its own key/value table (Field | Value), records visually separated. Nested values
are rendered as compact JSON inside the cell.

### `--fields <csv>` — emit selected fields

`--fields` is a **per-command** flag accepting a comma-separated list of field names in
camelCase (the keys of the full dump). Dotted paths are supported for nested values
(e.g. `attachments.0.name`, `customData.123`).

```bash
pynteracta users list --fields id,firstName,contactEmail
pynteracta posts get 21269 --output json --fields id,title,communityId
```

- **Null handling**: fields requested via `--fields` are always present in the output, even if
  their value is null (rendered as empty string in table, `null` in JSON/YAML).
- **Unknown field**: if a requested top-level field does not exist in the full dump, the command
  exits with code 2 (`EXIT_CONFIG`) and prints a message listing valid top-level keys.

### Mutual exclusion

`--full` and `--fields` cannot be used together. Providing both exits with code 2 (`EXIT_CONFIG`)
and an explanatory message.

### Interaction with `--output` and `--web-url`

`--full` / `--fields` compose with `--output` and `--web-url`:

| flags | `--output table` | `--output json/yaml` |
|-------|------------------|----------------------|
| neither | curated columns (default) | curated dict/list |
| `--full` | vertical per-record layout | complete nested dump |
| `--fields a,b` | narrow table (selected columns) | object(s) with selected keys |

When `--web-url` is set the computed URL is appended as an extra field in the output regardless
of which mode is active.

### `--export PATH` — write output to a file

`--export` is a **per-command** flag available on all data-emitting commands. It writes the
resolved data to an external file instead of printing it to the console. A one-line summary is
printed to stdout (`Wrote N records to <path> (<format>)`), suppressed by `--quiet`.

```bash
pynteracta posts list --community 79 --export posts.json
pynteracta users list --full --export users.csv
pynteracta posts get 21269 --export post.yaml
```

**Format inference** — the format is inferred from the file extension:

| Extension | Format |
|-----------|--------|
| `.csv` | CSV |
| `.json` | JSON |
| `.yaml`, `.yml` | YAML |
| `.parquet` | Parquet |

If the extension is unknown or absent use `--export-format` to specify the format explicitly:

```bash
pynteracta posts list --community 79 --export data.out --export-format csv
```

Providing an unknown extension without `--export-format` exits with code 2 (`EXIT_CONFIG`).
Providing an unknown `--export-format` value also exits with code 2. `--export-format` without
`--export` is silently ignored.

**Composition with `--full` / `--fields` / `--web-url`** — export honours all three flags with
the same semantics as console output. The file content is always driven by the export format;
`--output` does not affect the file (it controls console rendering only, and when `--export` is
set the data is not rendered to the console at all).

**Single vs list shape** — single-object commands (e.g. `posts get`, `users me`) export exactly
one record. For JSON and YAML the file contains a single object (not wrapped in an array). List
commands (e.g. `posts list`, `users list`) always export an array.

**CSV / Parquet specifics** — both formats are always row-oriented (single-object → header + 1
row). Column set = ordered union of all record keys (first-seen order). Nested values (dicts /
lists) are serialised as compact JSON strings in the cell. Missing keys in a given row → empty
cell. `None` → empty string (CSV) or `null` (Parquet).

**File creation** — existing files are overwritten (shell-redirect semantics). Missing parent
directories are created automatically.

### `--export-format {csv,json,yaml,parquet}` — explicit format override

Optional per-command flag to override the format inferred from the file extension. See
`--export` above for the full rules.

## auth

### `auth login`

Configures an authentication method for a profile and validates it by fetching a token.
Without `--profile` it updates the **current profile** of `config.toml` (`current_profile`),
the same one the other commands use; the result message names the profile written. Choose
**one** of the two methods (they are mutually exclusive):

**Service account** — stores the key path in the profile:

```bash
pynteracta --base-url https://interacta.example.it auth login --service-account-key sa.json
```

**Google OAuth2, from the browser** — without a static token, `--google` runs the Google
sign-in and saves the session in the system keychain (needs `pip install "pynteracta[google]"`
and the organization's OAuth client id):

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-id 000000000000-example.apps.googleusercontent.com
```

The client secret is asked once with a hidden prompt (or read from stdin with
`--client-secret-stdin`) and kept in the keychain; the profile and the keychain are written
only after Interacta accepted the sign-in. Later commands renew the token on their own.

Instead of the id and the prompt you can pass the JSON file that the Google Cloud console lets
you download for a "Desktop app" client; id and secret are read from it once, and the file can
be deleted after the sign-in:

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-file ~/Downloads/client_secret_000000000000-example.apps.googleusercontent.com.json
```

**Google OAuth2, static token** — with `--google-token` or `$PYNTERACTA_GOOGLE_OAUTH2_TOKEN`
the command persists only `auth_method = "google_oauth2"`; the token is **never written to
disk** and the keychain is not used:

```bash
export PYNTERACTA_GOOGLE_OAUTH2_TOKEN="ya29.<google-access-token>"
pynteracta --base-url https://interacta.example.it auth login --google

# or pass it inline:
pynteracta --base-url https://interacta.example.it auth login --google-token "ya29.<...>"
```

| Option | Description |
|---|---|
| `--service-account-key PATH` | Use service-account auth; persists the key path. |
| `--google` | Use Google OAuth2: browser sign-in, or the static token if one is set. |
| `--google-token TOKEN` | Static Google access token (implies `--google`). |
| `--profile NAME` | Profile to update (default: current profile). |
| `--google-client-id ID` | OAuth client id for the browser sign-in; saved in the profile as `google_client_id`. |
| `--google-client-file PATH` | Read the client id and secret from the JSON downloaded from the Google Cloud console ("Desktop app" clients only). The path is not saved and the file is left as it is. Not combinable with `--client-secret-stdin` or with a different `--google-client-id`. |
| `--client-secret-stdin` | Read the OAuth client secret from the first line of stdin (scripts). There is no option taking the secret as a value. |
| `--replace-client-secret` | Ask for the client secret again even if one is saved; it replaces the old one only if the sign-in succeeds. |
| `--no-browser` | Print the sign-in URL instead of opening the browser. |
| `--login-timeout SECONDS` | How long to wait for the browser sign-in (default 300). |

The last six options belong to the browser sign-in: combined with a static token (flag or
environment variable) they are a usage error (exit code `2`). Exit codes: `2` for missing
configuration (no `google_client_id`, no `pynteracta[google]`, no system keychain, no client
secret in a non-interactive run, an unreadable or invalid client file), `3` when the sign-in fails (consent denied, timeout, Google
account not linked to an Interacta user), `7` for network errors.

See [Authentication → Google OAuth2](../getting-started/authentication.md#google-oauth2) for the requirements,
how to create the OAuth client and how the session is renewed.

### `auth whoami`

Prints the authenticated user's account data (calls `GET /core/auth/current-user-data`).

```bash
pynteracta auth whoami
pynteracta auth whoami --output json
```

### `auth status`

Describes the active profile without network calls and without showing secrets: profile,
tenant, authentication method, OAuth client id, whether the system keychain is readable,
whether a Google session is saved, for which account and since when, and whether the client
secret is saved. It always exits `0`; when the extra or the keychain is missing it says why.
Output goes through the common formats (`--output`, `--full`, `--fields`, `--export`).

```bash
pynteracta auth status
pynteracta auth status --output json
pynteracta auth status --check
```

`auth status --check` also authenticates (for a Google session: renewal and exchange), adds
the `check` and `authenticated_as` rows, and exits `3` if authentication fails.

### `auth logout`

Purges the token cache for the current profile and, for a `google_oauth2` profile, removes the
saved Google session from the system keychain. No network calls; the client secret is kept.
The cache entry removed is the one the client uses for the profile's `auth_method`, even if the
profile still carries a `service_account_key` from an earlier setup. "Token cache cleared" is
printed only when a cached token was actually removed; otherwise a note says there was nothing
to clear.

```bash
pynteracta auth logout
pynteracta auth logout --forget-client-secret
pynteracta auth logout --revoke
```

| Option | Description |
|---|---|
| `--forget-client-secret` | Also remove the client secret of the profile's OAuth client. |
| `--revoke` | Revoke the session at Google first. The revocation ends the consent to the OAuth client, so it also ends the sessions of the same account on other profiles and machines. If it fails, the local session is removed anyway and the command exits with the error's code. |

When `--revoke` or `--forget-client-secret` find nothing to act on (no Google session, no saved
client secret, or a service-account profile) the command says so in a note and still exits
`0`: check `--profile` if you expected a session.

## config

### `config set`

```bash
pynteracta config set base_url https://interacta.example.it
pynteracta config set service_account_key ~/keys/sa.json --profile staging
```

### `config get`

```bash
pynteracta config get base_url
```

### `config list`

```bash
pynteracta config list              # all profiles
pynteracta config list --profile staging
```

### `config use-profile`

```bash
pynteracta config use-profile staging
```

### `config add-profile`

```bash
pynteracta config add-profile staging --base-url https://staging.interacta.example.it
```

### `config remove-profile`

```bash
pynteracta config remove-profile staging
```

## users

### `users list`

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

`--page-token` and `--count` behave exactly as on `posts list` (see the paging flags table
there): the follow-up token goes to stderr, `--count` prints only the total, and neither can be
combined with `--all`.

See [Filtering and sorting users](../guides/filtering-users.md) for the Python API counterpart of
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

### `users me`

Returns the **account/identity record** of the authenticated principal.
Calls `GET /core/auth/current-user-data` (`CurrentUserDataResponseDTO`).

*Use this when* you want account-level data — who is logged in, account status, account ID.

```bash
pynteracta users me
pynteracta users me --output json
```

### `users profile`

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

### `users get-for-edit`

Fetches a user's editable record by user ID. **Requires admin permissions on the target user.**

```bash
pynteracta users get-for-edit 5225
pynteracta users get-for-edit 5225 --web-url
```

### `users create`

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

### `users edit USER_ID`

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

### `users edit-credentials USER_ID`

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

### `users delete USER_ID`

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

## posts

### `posts get`

Fetches a post by ID.

```bash
pynteracta posts get 21269
pynteracta posts get 21269 --web-url --output json
```

The table also shows `draft` (draft or published) and `publication_ts` (publication time, shown
like `creation_ts`). With `--fields` use the raw names: `--fields draft,publicationTimestamp`.

### `posts list`

Lists posts in a community. `--community` is required.

```bash
pynteracta posts list --community 79
pynteracta posts list --community 79 --all --web-url
pynteracta posts list --community 79 --page-size 20 --output json

# Ordering
pynteracta posts list --community 79 --order-by postLastModifyAndCommentTimestamp --desc
pynteracta posts list --community 79 --order-by postTitle --asc
pynteracta posts list --community 79 --order-by postCustomField-1954 --desc --pinned-first

# Text and creator filters
pynteracta posts list --community 79 --title "Incident" --contains-text "CVE-2025"
pynteracta posts list --community 79 --created-by 101 --created-by 102

# Date range (ISO-8601, epoch-ms, or datetime all accepted by the Python API)
pynteracta posts list --community 79 --created-from 2025-01-01T00:00:00+00:00
pynteracta posts list --community 79 --created-from 2025-01-01 --created-to 2025-06-30

# Hashtag, post type, workflow filters
pynteracta posts list --community 79 --hashtag 5 --hashtag 12
pynteracta posts list --community 79 --post-type 1
pynteracta posts list --community 79 --workflow-status 3 --workflow-status 4

# Custom-field filters (COLUMN:TYPEID:VAL[,VAL])
pynteracta posts list --community 79 --field-filter 1411:4:226
pynteracta posts list --community 79 --field-filter "1954:2:1780264800000,1780955999999"
pynteracta posts list --community 79 --field-filter 1957:3:firewall

# Multiple custom-field filters
pynteracta posts list --community 79 \
    --field-filter 1411:4:226,512 \
    --field-filter 1957:3:error

# Workflow screen-field filters (same grammar, targets screenFieldFilters)
pynteracta posts list --community 79 --screen-field-filter 2001:1:7
pynteracta posts list --community 79 \
    --field-filter 1411:4:226 \
    --screen-field-filter 2001:4:7,9

# Personal and pinned filters
pynteracta posts list --community 79 --followed-by-me --only-pinned
pynteracta posts list --community 79 --to-manage --mentioned
pynteracta posts list --community 79 --to-manage-standard-tasks --to-manage-processes

# Description, creator group, modification date range, visibility
pynteracta posts list --community 79 --description "budget" --visibility 1
pynteracta posts list --community 79 --created-by-group 12 --modified-from 2026-01-01
pynteracta posts list --community 79 --hashtag 3 --hashtag 5 --hashtags-and   # AND instead of OR

# Generic passthrough (for long-tail communityPostFilters fields)
pynteracta posts list --community 79 --filter draft_type=1

# Count matching posts (prints just the number), resume from a page token
pynteracta posts list --community 79 --mentioned --count
pynteracta posts list --community 79 --page-size 50 --page-token eyJwYWdlIjoyfQ
```

**Paging flags:**

| Flag | Description |
|---|---|
| `--page-size INT` | Items per page. |
| `--all` | Walk every page. Mutually exclusive with `--page-token` and `--count` (exit 2). |
| `--page-token TEXT` | Fetch one specific page. When the response has a follow-up page, `Next page token: <token>` is printed on **stderr** (suppressed by `--quiet`); stdout stays the plain payload. |
| `--count` | Print **only** the total number of matching items (`totalItemsCount`) and exit 0. All filter flags apply; rendering flags are ignored. Exit 1 if the server returns no total. |

**Ordering flags:**

| Flag | Description |
|---|---|
| `--order-by TEXT` | Sort field (see table below). |
| `--desc / --asc` | Sort direction. Descending is the default; `orderBy` (default `postLastModifyAndCommentTimestamp`) and `orderDesc` are always sent. |
| `--pinned-first / --no-pinned-first` | Pinned posts appear before others. |

Valid `--order-by` values: `postCustomId`, `postTitle`, `postCreatorUser`,
`postCreationTimestamp`, `postLastModifyUser`, `postLastModifyTimestamp`,
`postLastModifyAndCommentTimestamp`, `postViewedByMeTimestamp`, `postModifiedByMeTimestamp`,
`postCommentedByMeTimestamp`, `postScheduledPublication`, `postRecency`,
`postCustomField-{id}`. Invalid values exit with code 6 (`EXIT_VALIDATION`).

**Filter flags:**

| Flag | Description |
|---|---|
| `--title TEXT` | Filter by post title (partial match). |
| `--contains-text TEXT` | Full-text search across title + body. |
| `--created-by INT` | Filter by creator user ID. Repeatable. |
| `--hashtag INT` | Filter by hashtag ID. Repeatable. |
| `--post-type INT` | Filter by post type (1=CUSTOM, 2=EVENTO, 3=QUESTIONARIO). Repeatable. |
| `--workflow-status INT` | Filter by workflow status ID. Repeatable. |
| `--created-from TEXT` | Creation date lower bound (ISO-8601 string or epoch-ms integer). |
| `--created-to TEXT` | Creation date upper bound. |
| `--followed-by-me / --no-followed-by-me` | Only posts followed by the current user. |
| `--to-manage / --no-to-manage` | Only posts the current user needs to manage. |
| `--to-manage-standard-tasks / --no-to-manage-standard-tasks` | Only posts with standard tasks the current user has to manage. |
| `--to-manage-processes / --no-to-manage-processes` | Only posts with workflow transitions the current user has to perform. |
| `--only-pinned / --no-only-pinned` | Only pinned posts. |
| `--description TEXT` | Filter by post description (partial match). |
| `--created-by-group INT` | Filter by creator group ID. Repeatable. |
| `--modified-from TEXT` | Last-modification lower bound (ISO-8601 string or epoch-ms integer). |
| `--modified-to TEXT` | Last-modification upper bound. |
| `--hashtags-and / --no-hashtags-and` | Combine `--hashtag` values with AND (default: OR). |
| `--visibility INT` | Filter by visibility id. |
| `--mentioned / --no-mentioned` | Only posts where the current user is mentioned. |

**Custom-field filter (`--field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Format: `COLUMN_ID:TYPE_ID:VALUE[,VALUE]` — all three segments are required.

| `TYPE_ID` | Operator | `VALUE` |
|---|---|---|
| `1` | EQUAL | single value |
| `2` | INTERVAL | two epoch-ms integers (`from,to`) |
| `3` | LIKE | substring |
| `4` | IN | one or more enum/entity IDs |
| `5` | CONTAINS | single value |
| `6` | IS_NULL_OR_IN | one or more IDs |
| `7` | IS_EMPTY | empty, but the third segment is mandatory: `COLUMN:7:` (trailing colon) |

Tokens that look like integers are coerced to `int`; others remain `str`. The flag is repeatable.
A malformed value (fewer than three segments, or a non-integer `COLUMN`/`TYPE_ID`) exits with
code 1 and names the offending flag; the same applies to `--screen-field-filter`.

**Workflow screen-field filter (`--screen-field-filter COLUMN:TYPEID:VAL[,VAL]`):**

Identical grammar, parser and `TYPE_ID` table as `--field-filter`, but the entries are sent as
`screenFieldFilters` (workflow screen fields) instead of `postFieldFilters` (custom post fields).
The two flags can be combined freely and are both repeatable. Column ids for screen fields are
the workflow screen-field ids defined in the community's post-definition (list them with
`communities workflow COMMUNITY_ID`). Values are passed through without client-side validation,
like `--field-filter`.

**Opt-in validation (`--validate`):**

With `--validate`, the command fetches the community post-definition once and checks every
`--field-filter` / `--screen-field-filter` before sending: the column id must exist (among the
custom fields for `--field-filter`, among the workflow screen fields for
`--screen-field-filter`), the
`TYPE_ID` must match the field type where the pairing is known, and enum parameters must be
valid enum value ids. A failing check exits with code 6 (`EXIT_VALIDATION`) and no list call is
made. Without field filters the flag is a no-op (no extra request).

```bash
pynteracta posts list --community 79 --field-filter 1411:4:226 --validate
```

**Generic passthrough (`--filter KEY=VALUE`):**

For `communityPostFilters` fields not exposed as explicit flags, pass `KEY=VALUE`. The key is
converted from `snake_case` to `camelCase`. Values are typed: `true`/`false` (any case) become
booleans, integer literals become integers, everything else stays a string. Repeatable.

See [Filtering and sorting posts](../guides/filtering-posts.md) for a complete example-driven guide
including the Python API, custom-field discovery, builder API, and opt-in validation.

### `posts get-by-client-uid`

Fetches a post by its client UID (the `customId` field set by the API consumer).

```bash
pynteracta posts get-by-client-uid MY-UID-001
pynteracta posts get-by-client-uid MY-UID-001 --web-url --output json
```

### `posts capabilities`

Shows per-post capability flags for the authenticated principal (can view, modify, delete,
comment, like, follow, etc.).

```bash
pynteracta posts capabilities 21269
pynteracta posts capabilities 21269 --output json
```

Curated table shows the core flags (`can_view_detail`, `can_modify`, `can_delete`,
`can_view_comment`, `can_add_comment`, `can_edit_like`, `can_edit_follow`). Use `--full` to
expose all flags including `canEditComment`, `canEditWorkflowScreenData`, etc.

### `posts history`

Lists edit/event history entries for a post.

```bash
pynteracta posts history 21269
pynteracta posts history 21269 --all --page-size 50
pynteracta posts history 21269 --output json
```

### `posts global-stream`

Cross-community home feed stream. Returns posts created/modified/touched/deleted across all
communities the principal has access to.

```bash
pynteracta posts global-stream
pynteracta posts global-stream --all
pynteracta posts global-stream --sync-token <token>
```

### `posts community-list`

Lists posts in a community using the `data/community-list/{communityId}` endpoint
(`ListCommunityPostsRequestDTO`). The CLI command exposes **paging only** (`--page-size`,
`--all`) plus `--web-url` and the rendering flags: it has no filter or ordering flags. The
endpoint's own filters (title, description, date ranges, workflow status, …) are reachable from
Python via `client.posts.community_list(community_id, **filters)` or `community_list_raw()`.

**Distinction from `posts list`:** `posts list` calls `data/list/community/{communityId}` with
`ListCommunityPostsFilteredRequestDTO` and is the command with the full filter/sort surface
(curated flags, custom-field filters, `--validate`, `--count`, `--page-token`). Use `posts list`
whenever you need to filter; use `posts community-list` only to page through a community's posts
as the other endpoint returns them.

```bash
pynteracta posts community-list --community 79
pynteracta posts community-list --community 79 --all --page-size 50
pynteracta posts community-list --community 79 --output json
```

### `posts check-visibility`

Checks which of the requested posts are visible to the current principal.
Pass `--with-comments` to also resolve comment visibility per post.

```bash
pynteracta posts check-visibility 21269 21270
pynteracta posts check-visibility 21269 21270 --with-comments
pynteracta posts check-visibility 21269 --output json
```

### `posts comments`

Lists comments for a post.

```bash
pynteracta posts comments 21269
pynteracta posts comments 21269 --all --output json
```

### Writing posts

Create, edit, copy, delete and comment **custom posts**, and drive their workflow. Every write
command sends one request and never retries: a `409` (`occToken` mismatch) exits with code **9**
and the message `Post POST_ID changed since it was read: fetch it again and retry.` Simple fields
come from flags; the full request body (attachments, non-scalar values) from `--json FILE`, or
`--json -` for stdin. Flags override the keys of the JSON body. `--attach PATH` (repeatable, on
`create`, `comment`, `edit` and `copy`) uploads a file and attaches it, after the attachments of
`--json`; the uploads happen in order before the write, and the first one that fails stops the
command with exit code **11** and nothing is written.

`--custom-data FIELD_ID=VALUE` and `--screen-data FIELD_ID=VALUE` are repeatable; `true`/`false`
and integers are typed, anything else is a string (use `--json` for lists and objects). They are
merged **field by field**: flags over `--json` over the values read from the server. Values read
from the server that reference catalog entries, users or groups are sent back **as ids** (the
server returns them as objects but only accepts ids); values from flags and `--json` are sent as
given, so write references as ids there too (`--json` with `{"customData": {"2003": [89]}}`).
Rich-text (delta) fields read from the server are sent back unchanged; a new value for a delta
field must be a **Quill delta** JSON, because `deltaAreaFormat` applies to every delta field of the
request. Plain text is possible only with `--json` and `"deltaAreaFormat": 2`, and then every delta
field sent must be plain text too.
`--description` (and `--text` for comments) sends plain text (`descriptionFormat` / `commentFormat`
`2`); use `--json` for a Quill delta. `--scheduled-publication` is an ISO 8601 date-time read in
the `--timezone` zone (IANA name, default `Europe/Rome`) unless it has an offset.

#### `posts create COMMUNITY_ID`

```bash
pynteracta posts create 79 --title "Safety procedures Q4" --description "In force from January." \
    --custom-data 1411=226 --custom-data 1413=true --watcher-user 1042 --visibility 1
pynteracta posts create 79 --title Draft --draft --scheduled-publication 2026-12-31T18:00
pynteracta posts create 79 --json body.json --announcement
```

| Option | Request field |
|---|---|
| `--title` | `title` |
| `--description` | `description` + `descriptionFormat: 2` |
| `--custom-data ID=VALUE` (repeatable) | `customData` |
| `--watcher-user` (repeatable) | `watcherUserIds` |
| `--visibility` | `visibility` (`1` private, `2` public) |
| `--announcement` | `announcement` (always sent, `false` by default) |
| `--draft` | `draft` |
| `--scheduled-publication`, `--timezone` | `scheduledPublication` (`{datetime, timezone}`) |
| `--workflow-init-state` | `workflowInitStateId` |
| `--client-uid` | `clientUid` (find the post again with `posts get-by-client-uid`) |
| `--attach PATH` (repeatable) | `attachments` (uploaded file, after those of `--json`) |
| `--json FILE\|-` | any field of `CreateCustomPostRequest` (unknown keys are rejected) |

The table shows `id`, `community_id`, `title`, `visibility`, `current_state`, `next_occ_token`. A
custom value the server rejects exits with code **6** and prints the server's detail.

#### `posts edit POST_ID`

Same flags as `posts create` except `--announcement` and `--client-uid`, plus
`--remove-watcher-user` (`--watcher-user` adds watchers) and `--occ-token`. The command is a
**patch**: it reads the post (`post-data-for-edit`) and sends back its title, rich-text
description, custom data and visibility, overridden by `--json` and then by the flags.
`--description` replaces the description with plain text. A draft stays a draft: when the post
as read is a draft the command sends `draft: true` (Interacta would otherwise publish it), and a
scheduled draft keeps its scheduled publication; to publish it, pass `--json` with
`{"draft": false}`. `--attach PATH` uploads a file and
adds it (`addAttachments`). `--occ-token N` sends `N` instead of the token just read (the read
still happens, to keep the other fields).

Custom fields the community declares read-only are not sent back, because Interacta would refuse
the whole edit. To find them the command also reads the post definition, and if that read fails it
stops without writing. A read-only field you give with `--custom-data` or `--json` is sent as it
is, and Interacta decides.

```bash
pynteracta posts edit 21269 --title "Safety procedures Q4 (rev. 2)"
pynteracta posts edit 21269 --custom-data 1411=300 --remove-watcher-user 1042
pynteracta posts edit 21269 --occ-token 5 --visibility 2
```

#### `posts edit-custom-data POST_ID`

Changes only the custom fields: the custom data as read are sent back with the fields given by
`--custom-data` or `--json` replaced (one of the two is required).

Read-only custom fields are left out as in `posts edit`.

```bash
pynteracta posts edit-custom-data 21269 --custom-data 1411=300
```

#### `posts copy POST_ID`

Copies a post into a new one: same flags as `posts create` except `--client-uid`, plus
`--occ-token`. The post is read (`post-data-for-copy`) and its title, description, custom data,
visibility and announcement flag are copied unless overridden; `--attach PATH` adds an uploaded
file to the copy (`addAttachments`). The table shows the **new** post.

Read-only custom fields are left out as in `posts edit`. When one of them had a value the copy
still succeeds, and a warning on standard error names the fields without their values:
`Read-only fields not copied: 1412 (Ticket).` With `--quiet` there is no warning.

```bash
pynteracta posts copy 21269 --title "Safety procedures Q1"
```

#### `posts edit-watchers POST_ID`

```bash
pynteracta posts edit-watchers 21269 --add 1099 --remove 1042
pynteracta posts edit-watchers 21269 --add 1099 --output json   # {"post_id", "added_user_ids", "removed_user_ids"}
```

At least one of `--add` and `--remove` is required.

#### `posts edit-attachments POST_ID`

Adds, replaces or removes the attachments of a post in one request (no `occToken` needed).
`--add PATH` uploads a file and attaches it; `--update ID=PATH` uploads `PATH` as a **new
version** of attachment `ID` (the server keeps the id, bumps the version and takes the new file
name); `--remove ID` removes an attachment. All three are repeatable and at least one is
required (exit code 2 otherwise). Files are uploaded first, in order: if one is rejected the
command exits with code **11** and the post is not changed.

```bash
pynteracta posts edit-attachments 21269 --add minutes.pdf
pynteracta posts edit-attachments 21269 --update 9466=report-v2.pdf --remove 9470
```

The table shows `post_id`, `added` and `updated` (as `id name`) and `removed_ids`;
`--output json --full` returns the whole response.

#### `posts delete POST_ID` and `posts mark-erasable POST_ID`

`delete` removes the post; `mark-erasable` removes it and marks it for future physical erasure.
After either command the post is no longer readable (`404`). Both print the id of the post you
asked for (the server answers `postId: 0` to `mark-erasable`).
Both read the post first and ask for confirmation with its id and title
(`Delete post 21269 "Safety procedures Q4"? [y/N]`). `--yes` (`-y`) skips the prompt; without an
interactive terminal `--yes` is **required** (exit code 2, nothing is deleted).

```bash
pynteracta posts delete 21269
pynteracta posts mark-erasable 21269 --yes --output json   # {"post_id": 21269}
```

#### `posts comment POST_ID`

```bash
pynteracta posts comment 21269 --text "Read and approved"
pynteracta posts comment 21269 --text "Agreed" --parent 5501 --client-uid reply-1
```

`--text` or `--json` is required. `--attach PATH` (repeatable) uploads files and attaches them
to the comment. The table shows `id`, `creator`, `text`, `creation_ts`.

```bash
pynteracta posts comment 21269 --text "Signed copy attached" --attach signed.pdf
```

#### `posts get-for-create`, `posts get-for-edit`, `posts get-for-copy`

Show the data the server prepares for a creation form (`posts get-for-create COMMUNITY_ID`), an
edit (`posts get-for-edit POST_ID`) or a copy (`posts get-for-copy POST_ID`). The edit and copy
tables start with `occ_token`, the concurrency token the write needs. `--no-attachments` skips
the attachments; `--output json --full` returns the whole response.

```bash
pynteracta posts get-for-edit 21269
pynteracta posts get-for-copy 21269 --no-attachments --output json --full
```

#### Workflow: `posts workflow-screen`, `posts workflow-execute`, `posts workflow-edit-screen`

`posts capabilities POST_ID` lists the permitted transitions (`workflow_operations`, as
`ID name`). `posts workflow-screen POST_ID [--operation ID]` shows the screen of the current state,
or of a transition, with its `screen_occ_token` and one row per field (`screen_data.<id>`).

```bash
pynteracta posts workflow-screen 21269 --operation 12
pynteracta posts workflow-execute 21269 12                         # transition without a screen
pynteracta posts workflow-execute 21269 12 --screen-data 5=approved
pynteracta posts workflow-edit-screen 21269 --screen-data 5=reviewed
```

`workflow-execute` without screen data sends an empty body and reads nothing. With
`--screen-data` or `--json` it reads the transition's screen first, sends back its data with your
fields replaced and the `screen_occ_token` just read; `--screen-occ-token N` sends `N` instead.
`workflow-edit-screen` does the same on the screen of the current state.

---

### Writing event posts

Event posts (type 2) have their own commands. They follow the rules of the custom-post commands
above: one request per write, never retried, exit code **9** on a `409`, flags over `--json`
over the post as read, `--attach` uploads before the write and exit code **11** on a failed
upload. Inside the `event` block the merge is key by key; `--invite-user` and `--invite-group`
replace the invited users or groups as a whole. `--description` sends plain text.

**Dates.** `--start` and `--end` take an ISO 8601 date-time (`2026-11-05T10:00`) or a date
(`2026-11-05`, read as local midnight), interpreted in the `--timezone` zone (IANA name). With an
explicit offset (`2026-11-05T10:00+02:00`) the zone is ignored and the date is sent in UTC.
`--all-day` sends `allDay: true` and the dates as dates only (`2026-11-05`), without a time zone:
the server rejects a time or a time zone on all-day events. The same happens whenever the merged
event block is all-day, also when `allDay` comes from `--json` or from the post as read.

**Invitees.** The server requires invitees on create, edit and copy, with at least one guest:
no invitees, or collaborators only (`--invite-type 2`), fail with exit code **6**
(`REQUIRED_FIELD event.inivations`). Without `--invite-type` the invitees are guests.

#### `posts create-event COMMUNITY_ID`

```bash
pynteracta posts create-event 79 --start 2026-11-05T10:00 --end 2026-11-05T12:00 \
    --location "Room A" --invite-user 1042 --invite-group 3 \
    --title "Quarterly review" --description "Agenda attached." --attach agenda.pdf
pynteracta posts create-event 79 --start 2026-11-05 --end 2026-11-06 --all-day \
    --location "Everywhere" --invite-group 3 --title "Company days"
pynteracta posts create-event 79 --json event.json   # event.startAt in the file
```

| Option | Request field |
|---|---|
| `--start`, `--end`, `--timezone` (default `Europe/Rome`) | `event.startAt`, `event.endAt` (`{localDatetime}`), `event.timezone` |
| `--all-day` | `event.allDay` |
| `--location` | `event.location` |
| `--invite-user`, `--invite-group` (repeatable) | `event.invitations.users`, `.groups` (`{id}` items) |
| `--invite-type` | `typeId` of every invitee (`0` guest, `2` collaborator); without it the invitees are guests |
| `--notify-on-edit` | `event.invitations.sendEditPostNotifications` |
| `--title`, `--description` | `title`, `description` + `descriptionFormat: 2` |
| `--cover PATH` | `coverImageContentRef` (uploaded file, before `--attach`) |
| `--attach PATH` (repeatable) | `attachments` |
| `--watcher-user`, `--watcher-group` (repeatable) | `watcherUserIds`, `watcherGroupIds` |
| `--visibility` | `visibility` (`1` private, `2` public) |
| `--announcement`, `--pinned`, `--draft` | `announcement`, `pinned`, `draft` (sent only when given) |
| `--scheduled-publication` | `scheduledPublication` |
| `--client-uid` | `clientUid` |
| `--json FILE\|-` | any field of `CreateEventPostRequestDTO` (e.g. `linkPreview`, invitees with different types) |

`--start` is required unless `--json` has `event.startAt` (exit code 2 otherwise, no request);
the server also requires `--end`, `--location` and the invitees. The table shows `id`,
`community_id`, `title`, `visibility`, `next_occ_token`: write responses do not carry the event
block, so read it with `posts get-event-for-edit`.

#### `posts edit-event POST_ID`

Same flags as `posts create-event` except `--announcement` and `--client-uid`, plus
`--remove-watcher-user`, `--remove-watcher-group` (`--watcher-user` and `--watcher-group` add
watchers) and `--occ-token`. The command is a **patch**: it reads the post
(`event-post-data-for-edit`) and sends back its title, rich-text description, visibility, cover
and event block (dates, time zone, all-day flag, location, invitees as `{id, typeId}`, without
the read-only keys), overridden by `--json` and then by the flags. Without `--timezone`,
`--start` and `--end` are read in the zone of the event; with `--timezone` the zone of the
event changes. `--cover PATH` replaces the cover. The server replaces the whole post, which is
why the command sends back what it read; the invitees are the exception, because the form returns
them empty: pass them again with `--invite-user`/`--invite-group` (or `invitations` in `--json`)
on every edit, or the server rejects the edit.

```bash
pynteracta posts edit-event 21269 --location "Room B" --invite-user 1042
pynteracta posts edit-event 21269 --start 2026-11-06T09:00 --end 2026-11-06T11:00 --invite-user 1042
pynteracta posts edit-event 21269 --invite-user 1042 --invite-user 1099 --notify-on-edit
```

#### `posts copy-event POST_ID`

Copies an event post into a new one: same flags as `posts create-event` plus `--occ-token`. The
post is read (`event-post-data-for-copy`) and its title, description, visibility, announcement
flag, cover and event block are copied unless overridden. `--timezone` defaults to
`Europe/Rome`. The table shows the **new** post. As with `edit-event`, pass the invitees again.

```bash
pynteracta posts copy-event 21269 --title "Quarterly review (Q1)" \
    --start 2027-02-04T10:00 --end 2027-02-04T12:00 --invite-user 1042
```

#### `posts participate POST_ID yes|maybe|no`

Answers the invitation as the authenticated identity (the technical identity with a service
account, accepted even when it is not invited). `--notes TEXT` adds a note in plain text, sent
as a one-line rich-text delta (the only format the server accepts). Prints `Participation to post 21269 recorded: yes`;
`--output json` prints `{"post_id", "answer", "type_id"}`. Any other answer is a usage error
(exit code 2, no request); a post that does not exist or is not an event exits with code **5**.

```bash
pynteracta posts participate 21269 yes --notes "Arriving late"
pynteracta posts participate 21269 no --output json
```

#### `posts get-event-for-create`, `posts get-event-for-edit`, `posts get-event-for-copy`

Show the data the server prepares for a new event post (`posts get-event-for-create
COMMUNITY_ID`), an edit or a copy (`POST_ID`). The edit and copy tables start with `occ_token`,
then `title`, `start_at`, `end_at`, `timezone`, `all_day`, `location` (and `community_id`,
`participants_count` for edit), `visibility`. `--no-attachments` skips the attachments;
`--output json --full` returns the whole response.

```bash
pynteracta posts get-event-for-edit 21269
pynteracta posts get-event-for-copy 21269 --no-attachments --output json --full
```

## `communities` commands

Retrieve community configuration settings.

### `communities list`

List all communities the authenticated principal can post in.

```bash
pynteracta communities list
pynteracta communities list --output json
```

### `communities list-by-view-post`

List the communities where the authenticated principal can **view** posts at a given
capability level (`GET communication/settings/communities/view-post`). `--level` takes
`private`, `public` or `all` (case-insensitive); without it the parameter is not sent and the
server decides. Same columns (`id`, `name`) and output options as `communities list`.

```bash
pynteracta communities list-by-view-post
pynteracta communities list-by-view-post --level public --output json
```

On the test tenant, with a service account, every level and no level returned the same 15
communities, while `communities list` (where the principal can post) returned 9.

### `communities details COMMUNITY_ID`

Show details for a single community.

```bash
pynteracta communities details 10
pynteracta communities details 10 --web-url --output json
```

### `communities details-bulk`

Retrieve details for multiple communities in one call.

```bash
pynteracta communities details-bulk --id 10 --id 20
```

### `communities post-definition COMMUNITY_ID`

Show the post structure (custom field definitions) for a community. Includes field type names from the `FieldType` enum.

```bash
pynteracta communities post-definition 10
pynteracta communities post-definition 10 --output json
```

### `communities post-definitions`

Show post definitions for multiple communities.

```bash
pynteracta communities post-definitions --id 10 --id 20
```

### `communities workflow COMMUNITY_ID`

Show the workflow of a community's post definition. `--show` picks what to list:

| `--show` | Columns |
|---|---|
| `fields` (default) | `id`, `label`, `type` (the `FieldType` name, or the number of an unknown type) |
| `states` | `id`, `name`, `initial`, `terminal` |
| `transitions` | `id`, `name`, `from_state`, `to_state` (state names), `has_screen` |

The screen-field ids are the column ids of `posts list --screen-field-filter`; the state ids are
the values of `--workflow-status`. A community without a workflow lists nothing and exits 0.
`--output`, `--full`, `--fields` and `--export` work as in the other commands; with `--full`
each row is the element as Interacta returns it.

```bash
pynteracta communities workflow 79
pynteracta communities workflow 79 --show states
pynteracta communities workflow 79 --show transitions --output json
```

---

## `catalogs` commands

Retrieve post-definition catalogs and their entries.

### `catalogs list`

List post-definition catalogs by ID.

```bash
pynteracta catalogs list --id 5 --id 8
pynteracta catalogs list --id 5 --load-entries
```

Pass the IDs you need: without `--id` the server answers an empty list, whether you log in with a
service account or with Google OAuth2 (verified on the test tenant). The catalog IDs used by a
community's fields are in the `catalog_id` key of the field metadata in
`communities post-definition ID --full --output json`.

### `catalogs entries CATALOG_ID`

List entries for a catalog. Use `--all` to paginate through all pages.

```bash
pynteracta catalogs entries 5
pynteracta catalogs entries 5 --all --page-size 50
pynteracta catalogs entries 5 --label "Eng" --order-by label --order-asc
pynteracta catalogs entries 5 --output json
```

### Writing catalogs and entries

The write commands need admin permissions. Names and labels are maps by language: pass them as
repeatable `LANG=TEXT` pairs (`--name it=Sedi --name en=Sites` → `{"it": "Sedi", "en":
"Sites"}`); a value without `=` or with an empty language exits with code **2** and sends
nothing. `--json FILE|-` gives the full request body; flags win over its keys, and the language
maps are merged one language at a time. Every command sends **one** write and never retries: a
`409` exits with code **9** (`Catalog 5 changed since it was read: fetch it again and retry`).

Catalogs and entries are never removed: `delete` sets the logical `deleted` flag and `restore`
clears it. A disabled catalog disappears from `catalogs list`: asked for by id, the server
answers `400` (`NOT_EXISTS`).

#### `catalogs create`

```bash
pynteracta catalogs create --name it=Sedi --name en=Sites
pynteracta catalogs create --name it=Province --parent 3
```

Table: `catalog_id`, `name`, `parent_catalog_id`, `next_occ_token`.

#### `catalogs edit CATALOG_ID`

A **patch**: Interacta replaces the whole name map on every edit (the languages you omit lose
their text), so the command reads the edit form first and sends back the name map, updated one
language at a time by `--name`, and the parent, replaced by `--parent`. The `deleted` flag is
never sent: use `delete` and `restore`. The concurrency token is the one just read, or
`--occ-token` (the form is read anyway, for the patch).

```bash
pynteracta catalogs edit 5 --name en=Sites          # keeps the other languages
pynteracta catalogs edit 5 --parent 4 --occ-token 8
```

#### `catalogs delete CATALOG_ID` and `catalogs restore CATALOG_ID`

`delete` reads the catalog and asks `Delete catalog 5 "Sedi"? [y/N]` (the `it` name, or the
first language); `--yes` skips the prompt and is required without an interactive terminal (exit
code **2** otherwise). `restore` asks nothing.

```bash
pynteracta catalogs delete 5            # → Catalog 5 deleted
pynteracta catalogs restore 5           # → Catalog 5 restored
pynteracta --output json catalogs delete 5 --yes   # {"catalog_id": 5, "deleted": true}
```

#### `catalogs create-entry CATALOG_ID`

```bash
pynteracta catalogs create-entry 5 --label it=Bologna --external-id BO
pynteracta catalogs create-entry 5 --label it=Imola --parent-entry 10 --parent-entry 11
```

Table: `entry_id`, `catalog_id`, `label`, `external_id`, `next_occ_token`.

#### `catalogs edit-entry CATALOG_ID ENTRY_ID`

A **patch** like `catalogs edit`: Interacta replaces the label map and clears the external id
and the parent entries missing from the request, so the command sends back the label map
(updated by `--label`), the parent entries (replaced as a whole by `--parent-entry`) and the
external id (replaced by `--external-id`).

```bash
pynteracta catalogs edit-entry 5 100 --label en=Bologna
pynteracta catalogs edit-entry 5 100 --external-id BO2
```

#### `catalogs delete-entry CATALOG_ID ENTRY_ID` and `catalogs restore-entry CATALOG_ID ENTRY_ID`

As `delete` and `restore`, with the prompt `Delete entry 100 "Bologna" of catalog 5? [y/N]` and
the messages `Entry 100 of catalog 5 deleted|restored` (`--output json`: `{"catalog_id": 5,
"entry_id": 100, "deleted": …}`).

---

## `attachments` commands

Retrieve attachment metadata, single attachment detail, and visibility checks.

> **Resource grouping note (D-v0.3-1):** All three attachment endpoints live under the
> `attachments` CLI group even though `attachments get` calls an API path under
> `communication/posts/data/attachment-detail-by-id/{id}`.  The URL prefix is a server-side
> implementation detail; the resource group is `attachments`.

> **`--web-url` is intentionally absent (D-v0.3-3b):** Bare attachments have no canonical
> deep-link URL in the Interacta web app.  `--output`, `--full`, `--fields`, and `--export`
> all compose as usual.

> **Default table = metadata only (D-v0.3-3a):** The default table shows `id`, `name`,
> `content_mime_type`, `size`, and `type` (use the camelCase `contentMimeType` with `--fields`).  Short-lived `temporaryContent*Link` download and
> preview URLs are exposed only via `--full`, `--fields`, `--export`, or `--output json`.

### `attachments list`

List all attachments for a given post.

```bash
pynteracta attachments list --post 21269
pynteracta attachments list --post 21269 --all --page-size 50
pynteracta attachments list --post 21269 --output json --full
pynteracta attachments list --post 21269 --type 1 --mime-category multimedia
pynteracta attachments list --post 21269 --order-by name --order-asc
```

Filter options:

| Flag | Description |
|---|---|
| `--type INT` | Filter by attachment type (1=STORAGE, 2=DRIVE). Repeatable. |
| `--entity-type INT` | Filter by entity type (1=POST, 2=TASK, 3=COMMENT, 4=POST_FILE_PICKER, 5=SCREEN_FILE_PICKER). Repeatable. |
| `--mime-type TEXT` | Filter by MIME type string. Repeatable. |
| `--mime-category TEXT` | Filter by MIME category: `multimedia` or `other`. |
| `--order-by TEXT` | Sort field: `name`, `mimeType`, `size`, `creatorUserId`, `creationTimestamp`, `entityType`. |
| `--order-desc / --order-asc` | Sort direction (default: descending). |

Niche filters (`aiSupportedFilter`, `postFilePickerFieldId`, `wfScreenFilePickerFieldId`,
`language`) are not surfaced as CLI flags; use the Python API `list_for_post_raw(req)` for
those.

### `attachments get ATTACHMENT_ID`

Fetch a single attachment by ID.

```bash
pynteracta attachments get 3001
pynteracta attachments get 3001 --output json --full
```

The response includes the parent post's basic info (`post_id` in the curated table).
Temporary content links are accessible via `--full` or `--output json`.

### `attachments check-visibility ATTACHMENT_ID...`

Check which of the supplied attachment IDs are visible to the current principal.

```bash
pynteracta attachments check-visibility 3001 3002
pynteracta attachments check-visibility 3001 --output json
```

### `attachments upload PATH`

Upload a file to the tenant's temporary storage and print its reference: `name`, `content_ref`
and `temporary_download_url` (a signed link that expires). The reference can be attached with
`--json` (`{"attachments": [{"name": …, "contentRef": …}]}`); `--attach` on the write commands
does the upload for you. `--name` uploads the file under another name. A file rejected by the
storage exits with code **11**; nothing is retried.

```bash
pynteracta attachments upload report.pdf
pynteracta attachments upload report.pdf --name "Q4 report.pdf" --output json
```

`--output json --full` prints the whole server response, including the fields of the signed
upload policy: they are temporary credentials, keep that output private.

---

## `groups` commands

List groups, their members, and fetch group detail. `groups get` uses the
`admin/manage/groups/{groupId}/edit` endpoint (returns members + `occToken`).
`--web-url` on `groups get` deep-links to the admin group page.

### `groups list`

```bash
pynteracta groups list
pynteracta groups list --filter engineering
pynteracta groups list --order-by name --order-asc --all
pynteracta groups list --status 1 --status 2 --workspace 10   # repeatable filters
pynteracta groups list --web-url                              # adds the admin group URL
pynteracta groups list --output json
```

Sort is via `order_type_id` internally; valid `--order-by` values: `name`, `email`.
`--status INT` (→ `statusFilter`) and `--workspace INT` (→ `workspaceIds`) are repeatable.
`--filter TEXT` here is the **full-text** filter on name and email, not the generic
`KEY=VALUE` passthrough available on `posts list` / `users list`.

### `groups members GROUP_ID`

```bash
pynteracta groups members 201
pynteracta groups members 201 --all --page-size 50
pynteracta groups members 201 --output json
```

### `groups get GROUP_ID`

```bash
pynteracta groups get 201
pynteracta groups get 201 --web-url     # includes admin group URL
pynteracta groups get 201 --output json --full
```

`occ_token` is the concurrency token for `groups edit` and `groups edit-members` (shown with
`--full` or `--output json`). `creation_timestamp` renders as a UTC datetime string in table output and as epoch-ms in
JSON/YAML, consistently with `posts get`.

### `groups create`

Create a group. **Only the fields you give are sent.**

```bash
pynteracta groups create --name QA --email qa@tenant.example.com --member 1042 --member 1099
pynteracta groups create --name "Service accounts" --system      # visible: false
pynteracta groups create --json body.json --output json --full
```

| Option | Request field |
|---|---|
| `--name`, `--email`, `--external-id` | `name`, `email`, `externalId` |
| `--visible` / `--system` | `visible` (`true` = usable in mentions, `false` = system group) |
| `--member ID` (repeatable) | `memberIds` |
| `--json FILE\|-` | any field of `CreateGroupRequestDTO` (unknown keys are rejected) |

The default table shows `group_id`, `name`, `email`, `visible`, `members_count`, `next_occ_token`.

### `groups edit GROUP_ID`

Edit a group. Same flags as `groups create` except `--member`: the members are changed with
`groups edit-members`, never here.

The command behaves like a **patch**: the fields you do not mention keep their value. Interacta's
edit endpoint requires `name` and clears the email, external id and visibility that are missing
from the request, so the command reads the edit form first and sends back its name, email,
external id, visibility **and the member list as read**, overridden by `--json` and then by the
flags. `--json` with `memberIds` replaces the whole list.

```bash
pynteracta groups edit 201 --name "QA team"
pynteracta groups edit 201 --system --occ-token 6     # send token 6 instead of the one read
```

`409` → exit code **9** with `Group 201 changed since it was read: fetch it again and retry`; the
command never retries on its own.

### `groups edit-members [GROUP_ID]`

Add and remove members. With a `GROUP_ID`, `--add ID` and `--remove ID` (repeatable, at least one)
change that group, with the token read from its edit form or the one of `--occ-token` (then
nothing is read):

```bash
pynteracta groups edit-members 201 --add 1042 --add 1099 --remove 1007
pynteracta groups edit-members 201 --add 1042 --occ-token 6
```

Without a `GROUP_ID`, `--json FILE|-` edits several groups in one request
(`EditMultipleGroupsMembersRequestDTO`: `groupMembers`, one `{id, occToken, addUserIds,
deleteUserIds}` per group). The server answers `200` with the groups that succeeded and those
that were changed in the meantime; the output has one row per group with `result` = `success` or
`concurrency_error`, and the command exits with code **9** if any group is in conflict. Nothing is
retried.

```bash
pynteracta groups edit-members --json members.json
pynteracta groups edit-members --json members.json --output json
```

The default table shows `group_id`, `name`, `members_count`, `next_occ_token` (the token returned
by the server, valid for the next members edit) and, in bulk, `result`.

### `groups delete GROUP_ID`

Delete a group. The group is read first and its id and name shown in a confirmation prompt
(`Delete group 201 "QA"? [y/N]`). `--yes` (`-y`) skips the prompt; without an interactive
terminal it is **required** (exit code 2, nothing deleted).

```bash
pynteracta groups delete 201
pynteracta groups delete 201 --yes --output json   # {"group_id": 201}
```

---

## `hashtags` commands

List hashtags for a community. Uses the admin endpoint.

### `hashtags list COMMUNITY_ID`

```bash
pynteracta hashtags list 79
pynteracta hashtags list 79 --name engineering
pynteracta hashtags list 79 --include-deleted --all
pynteracta hashtags list 79 --output json
pynteracta hashtags list 79 --export hashtags.csv
```

---

## `admin-manage` commands

Admin-only **read-form** helpers: each fetches the editable state of an entity (the
`GET admin/manage/.../edit` endpoints) together with an `occToken` for the write operations. The
user credentials are written with `users edit-credentials`, catalogs and entries with the
`catalogs` write commands, the workspace with `admin-manage edit-workspace`.

`occToken` is **not** shown in the default table of the read commands; it is reachable via
`--full`, `--output json`, or `--export` (combined with `--full`). There is no `--web-url`
flag on these commands (they are admin forms, not user-facing pages).

### `admin-manage workspace WORKSPACE_ID`

```bash
pynteracta admin-manage workspace 88
pynteracta admin-manage workspace 88 --output json --full
pynteracta admin-manage workspace 88 --fields id,name
```

Default table: `id`, `name`, `admin_users_count`, `member_users_count`, `admin_groups_count`,
`member_groups_count`. The editable `contentData` block (name/description/members) is on `.raw`.

### `admin-manage catalog CATALOG_ID`

```bash
pynteracta admin-manage catalog 5
pynteracta admin-manage catalog 5 --output json
```

Default table: `id`, `name` (i18n map), `deleted`, `community_associations_count`.

### `admin-manage catalog-entry CATALOG_ID ENTRY_ID`

```bash
pynteracta admin-manage catalog-entry 5 100
pynteracta admin-manage catalog-entry 5 100 --output json --full
```

Default table: `id`, `label` (i18n map), `external_id`, `deleted`, `parents_count`.

### `admin-manage user-credentials USER_ID`

```bash
pynteracta admin-manage user-credentials 1042
pynteracta admin-manage user-credentials 1042 --output json
```

Default table: `has_google_credentials`, `has_microsoft_credentials`, `has_custom_credentials`,
`custom_username`, `custom_active`. The full per-provider configuration is on `.raw`; `occ_token`
is the token for `users edit-credentials --occ-token`.

### `admin-manage edit-workspace WORKSPACE_ID`

Edit a workspace: name, description, members, roles, cover image and logo.

```bash
pynteracta admin-manage edit-workspace 88 --add-user 1042 --remove-group 7
pynteracta admin-manage edit-workspace 88 --name "Operations" --description it="Spazio operazioni"
pynteracta admin-manage edit-workspace 88 --add-user-role 1042=4 --remove-role-association 9
pynteracta admin-manage edit-workspace 88 --cover cover.png --logo logo.png
```

The command is a **patch**: Interacta requires the name on every edit (`400 REQUIRED_FIELD`
otherwise), so it reads the edit form first and sends back the name, the translations and the
description as read, updated by `--name`, `--description LANG=TEXT` (repeatable) and `--json`
(maps merged one language at a time), together with the members and roles you add or remove.
`--add-user-role USER_ID=ROLE_ID` and `--add-group-role GROUP_ID=ROLE_ID` are repeatable; a
malformed pair exits with code **2**. Translations of the name go through `--json`. Without any
option and without `--json` the command exits with code **2** and sends nothing.

`--cover PATH` and `--logo PATH` upload the files first (in this order, with the mechanism of
`attachments upload`) and stop at the first failed upload with exit code **11**, before the edit
is sent. The concurrency token is the one just read, or `--occ-token`. After the edit the form
is read again and shown, because the edit response has no member counts (if that read fails,
the edit stays done: a warning, the edit response and exit code 0).

Table: `id`, `name`, `admin_users_count`, `member_users_count`, `admin_groups_count`,
`member_groups_count`, `occ_token`. `409` → exit code **9** with `Workspace 88 changed since it
was read: fetch it again and retry`; nothing is retried.

---

## `tasks` commands

Fetch task detail, and — since 0.10.0 — create, edit and delete tasks. A task belongs to a post (`post_id`); `--web-url` deep-links to the **parent post**, since tasks have no standalone web view (D-v0.4-3).

The default table shows curated fields: `id`, `post_id`, `title`, `state`, `priority`,
`description` (truncated `descriptionPlainText`), `attachments_count`, `creation_timestamp`.
`descriptionDelta` (Quill rich-text JSON) and survey payloads (`surveyData`,
`surveyDataCommentsInfo`) are accessible only via `--full` or `--output json` through `.raw`
(D-v0.4-4).

### `tasks get TASK_ID`

Fetch a single task by ID.

```bash
pynteracta tasks get 7001
pynteracta tasks get 7001 --output json
pynteracta tasks get 7001 --output json --full
pynteracta tasks get 7001 --web-url        # includes parent-post URL
pynteracta tasks get 7001 --fields id,title,state
pynteracta tasks get 7001 --export tasks.csv
```

`creation_timestamp` renders as a UTC datetime string in table output and as epoch-ms in
JSON/YAML, consistently with `posts get`.

**`state` vs `currentWorkflowState`:** `state` is an integer code representing the task lifecycle
(open/closed/etc.). `currentWorkflowState` is the post's workflow state DTO and is only reachable
via `.raw.currentWorkflowState` (D-v0.4-3, Q-v0.4-3).

### `tasks create POST_ID`

Create a task on a post. Simple fields come from flags; sub-tasks and attachments (references to
files the server already knows) come from `--json FILE`, or `--json -` to read the body from
stdin. Flags override the keys of the JSON body. **Only the fields you give are sent.**

```bash
pynteracta tasks create 21269 --title "Prepare the quarterly report" --priority 2 \
    --assignee-user 1042 --watcher-user 1042 --watcher-user 1099 \
    --expiration 2026-12-31T18:00 --timezone Europe/Rome
pynteracta tasks create 21269 --json body.json            # full request body from a file
echo '{"title": "From stdin", "subTasks": [{"description": "Step 1"}]}' \
    | pynteracta tasks create 21269 --json -
pynteracta tasks create 21269 --title T --output json --full   # whole response, nextOccToken included
```

| Option | Request field |
|---|---|
| `--title` | `title` |
| `--description` | `descriptionPlainText` |
| `--expiration`, `--timezone` | `expiration` (`{datetime, timezone}`) |
| `--priority` | `priority` |
| `--assignee-user`, `--assignee-group` | `assigneeUserId`, `assigneeGroupId` |
| `--watcher-user`, `--watcher-group` (repeatable) | `watcherUserIds`, `watcherGroupIds` |
| `--client-uid` | `clientUid` |
| `--attach PATH` (repeatable) | `attachments` (uploaded file, after those of `--json`) |
| `--json FILE\|-` | any field of `CreateTaskRequestDTO` (unknown keys are rejected) |

`--expiration` is an ISO 8601 date-time. Without an offset it is read in the `--timezone` zone
(IANA name, default `Europe/Rome`); with an explicit offset (`2026-12-31T18:00+01:00`) the value
is sent in UTC. The default table shows `id`, `post_id`, `title`, `state`, `priority`,
`expiration`, `assignee`; `--output json --full` returns the whole server response.

### `tasks edit TASK_ID`

Edit a task. Same flags as `tasks create`, plus `--remove-watcher-user` and `--remove-watcher-group`
(`--watcher-*` add watchers, `--remove-watcher-*` remove them). `--attach PATH` uploads a file and
adds it (`addAttachments`); a failed upload exits with code **11** and the task is not changed.

The command behaves like a **patch**: the fields you do not mention keep their value. Interacta's
edit endpoint replaces the whole task and clears whatever is missing from the request (and rejects
a task without assignee or expiration), so the command reads the task first and sends back its
title, rich-text description, expiration, priority, assignee and sub-tasks, overridden by `--json`
and then by the flags. `--description` replaces the rich-text description with plain text.
Sub-tasks sent back this way are re-created by the server with new ids. Watchers and attachments
are not resent: they have their own add/remove semantics.

```bash
pynteracta tasks edit 7001 --title "Review quarterly report (updated)"
pynteracta tasks edit 7001 --occ-token 3 --priority 1          # send token 3 instead of the one read
pynteracta tasks edit 7001 --watcher-user 1099 --remove-watcher-user 1042
```

Interacta protects edits with an optimistic concurrency token (`occToken`). The command uses the
token it reads; `--occ-token N` sends `N` instead (the read still happens, to keep the other
fields). If the task changed since it was read, the server answers `409` and the command exits
with code **9** and the message `The resource changed since it was read (occToken mismatch): fetch
it again and retry.` The command never retries on its own.

### `tasks delete TASK_ID`

Delete a task. The task is read first and its id and title shown in a confirmation prompt
(`Delete task 7001 "Review quarterly report"? [y/N]`). `--yes` (`-y`) skips the prompt. Without an
interactive terminal `--yes` is **required**: the command refuses (exit code 2) and nothing is
deleted.

```bash
pynteracta tasks delete 7001                 # interactive confirmation
pynteracta tasks delete 7001 --yes           # scripts
pynteracta tasks delete 7001 -y --output json   # {"task_id": 7001, "post_id": 21269}
```

---

## `mcp` commands

The MCP server, locally on stdio or as a network server, and the bridge to the network server.
See the guides: [Local MCP server](../guides/mcp-server.md) (tools, client configuration, task
writes), [Network MCP server](../guides/mcp-network-server.md) (running the service) and
[Connecting to the network MCP server](../guides/mcp-bridge.md) (Claude Code and Claude Desktop).

### `mcp serve`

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
with code `2` and name the option. See [Writes](../guides/mcp-server.md#writes) in the guide.

- Needs the `mcp` extra: without it the command exits with code `2` and names
  `pynteracta[mcp]`.
- An unknown profile or an invalid configuration exits with code `2` before the protocol starts.
- Starting the server makes no network request and never opens the browser: sign in first with
  `auth login --google`.
- Standard output carries the protocol only; logs go to standard error, at every `--log-level`.
- With a service-account profile the server starts and warns on standard error that it acts
  with a technical identity.

#### Network server: `--transport http`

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
- See the [Network MCP server](../guides/mcp-network-server.md) guide.

### `mcp bridge`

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
- See [Connecting to the network MCP server](../guides/mcp-bridge.md).

---

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Generic CLI error (bad args, I/O) |
| 2 | Configuration error |
| 3 | Authentication error |
| 4 | Permission denied |
| 5 | Not found |
| 6 | Validation error |
| 7 | Transport error |
| 8 | Server error |
| 9 | Conflict: the resource changed since it was read (`409`, `occToken` mismatch) — fetch it again and retry |
| 10 | Unexpected internal error |
| 11 | Upload rejected by the storage (`--attach`, `attachments upload`, `posts edit-attachments`, `posts create-event/edit-event/copy-event --cover`, `admin-manage edit-workspace --cover/--logo`): nothing was written |
