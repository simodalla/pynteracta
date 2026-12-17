# Sign-in and profiles

`auth` signs you in and shows who you are; `config` manages the profiles, one for each tenant or
identity you use. Everything is saved in `config.toml`: see
[Configuration](../../getting-started/configuration.md).

## Examples

### Set up a profile with a service account

Create the profile, make it the current one and sign in with the JSON key of the service account:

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

From now on every command uses this profile.

### Check what is configured

`auth status` does not contact the tenant. Add `--check` to try the sign-in too.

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

### Sign in with your Google account

The browser opens, you choose the account and later commands renew the session on their own. The
client id is the one of your organization's OAuth client.

```bash
pynteracta --base-url https://interacta.example.it auth login --google \
  --google-client-id 000000000000-example.apps.googleusercontent.com
```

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

See [Authentication → Google OAuth2](../../getting-started/authentication.md#google-oauth2) for the requirements,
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

Save a setting in a profile. Without `--profile` it writes to the profile named `default`, even
when another one is the current profile.

```bash
pynteracta config set base_url https://interacta.example.it
pynteracta config set service_account_key ~/keys/sa.json --profile staging
```

### `config get`

Show one setting of the current profile, or of the one given with `--profile`.

```bash
pynteracta config get base_url
```

### `config list`

Show the settings of every profile, or of one. `*` marks the current profile.

```bash
pynteracta config list              # all profiles
pynteracta config list --profile staging
```

### `config use-profile`

Choose the current profile, the one used when `--profile` is missing.

```bash
pynteracta config use-profile staging
```

### `config add-profile`

Add a profile. It does not become the current one.

```bash
pynteracta config add-profile staging --base-url https://staging.interacta.example.it
```

Without `--base-url` the profile is incomplete: set `base_url` before using it.

### `config remove-profile`

Remove a profile from `config.toml`.

```bash
pynteracta config remove-profile staging
```
