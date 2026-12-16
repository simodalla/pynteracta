# Reusable Google login

The Google sign-in of `pynteracta`, for another package that authenticates a person of the
organisation with a Google service other than Interacta. Requires the `google` extra
(`pip install "pynteracta[google]"`); see
[Authentication → Using the Google login from another package](../getting-started/authentication.md#using-the-google-login-from-another-package).

The names on this page are the public interface: a test compares them with a saved picture, and
an incompatible change goes through a spec and a breaking-change note in the changelog.
Everything else in these modules is internal and free to change, including the entry names
`pynteracta` uses for itself in the keychain and the way a session is written there.

None of these functions writes to standard output or reads standard input: terminal, prompts
and exit codes belong to the caller. Tokens, secrets and the account email never reach logs,
audit log, hooks or exception messages.

Log lines are a separate matter: they go through `structlog` and follow the configuration of
the calling program, which `pynteracta` never sets on import. With `structlog` left
unconfigured they are printed to standard output. Configure logging before the first call,
with your own `structlog` setup or with `pynteracta.logging.setup_default_logging()`, which
writes to standard error (see [Logging](../usage/logging.md)).

## Sign-in and saved session

The generic flow (`sign_in`, or `begin_manual_sign_in` and `complete_sign_in` on a machine
without a browser) returns the tokens and saves nothing. Saving is a separate step, in the
system keychain, under a service name and an entry name chosen by the caller.

::: pynteracta.google_session
    options:
      members:
        - sign_in
        - begin_manual_sign_in
        - complete_sign_in
        - GoogleSignIn
        - ManualSignIn
        - save_session
        - read_session
        - session_status
        - renew_session
        - delete_session
        - revoke_session
        - GoogleSession
        - SessionStatus
        - KEYCHAIN_AVAILABLE
        - save_client_secret
        - read_client_secret
        - delete_client_secret

## Protocol building blocks

For a caller that keeps the session somewhere else, or builds its own flow. `google_transport`
returns the HTTP transport to pass to these functions and to close when done (`with`, or
`close()`): its other methods are not part of the public interface.

::: pynteracta.google_oauth
    options:
      members:
        - google_transport
        - DEFAULT_SCOPES
        - LoginHints
        - Pkce
        - new_pkce
        - build_auth_url
        - LoopbackReceiver
        - loopback_redirect_uri
        - read_redirect_url
        - exchange_code
        - refresh_access_token
        - fetch_email
        - revoke
        - GoogleTokens
        - OAuthClient
        - read_client_file

## System keychain

Open the keychain with `open_service_keychain`: it picks the system keychain and refuses a
missing one, or one that keeps entries in a plain file. A `Keychain` built by hand takes the
backend it is given, without that check.

::: pynteracta.keychain
    options:
      members:
        - open_service_keychain
        - Keychain
        - KeyringBackend

## Errors

The functions above raise the errors of `pynteracta.exceptions`:

- `ConfigurationError`: invalid scopes, empty service or entry name, `keyring` not installed,
  no accepted system keychain, invalid client file. Raised before any network request.
- `AuthenticationError`: consent denied, `state` mismatch, no response within the timeout,
  rejected pasted address, no refresh token, session or client rejected by Google, no saved
  session.
- `TransportError`: timeout or network error towards Google. Nothing is retried.
- `ServerError`: Google answered with a `5xx` status.
