# Connecting to the network MCP server

If your organisation runs the [network MCP server](mcp-network-server.md), you can use
Interacta from Claude with **your own permissions** without configuring pynteracta: you sign in
once with your Google account, through the server, and the server acts as you.

You need the server's URL from whoever runs it, for example `https://mcp.example.org/mcp`.

Through the network server you can search and read posts, communities, catalogs, comments,
history, attachments metadata and tasks. Writes (tasks, comments, posts, workflow transitions)
are available only if whoever runs the server has enabled them, only in the communities they
chose, and always with your own permissions: `get_current_identity` tells you which ones. Read
[what you should know before writing](mcp-server.md#what-you-should-know-before-enabling-it)
and confirm every write the model proposes.

---

## Claude Code: connect directly

Claude Code speaks HTTP to the server and signs you in by itself:

```bash
claude mcp add --transport http interacta https://mcp.example.org/mcp
```

At the first use Claude Code opens the browser: confirm the server's consent page (only the
first time) and choose your Google account of the organisation. Claude Code keeps and renews its
tokens.

## Claude Desktop: use the bridge

Claude Desktop accepts only `https` connectors reachable from where it connects, so with an
internal server it goes through a small local **bridge**: a process that Claude Desktop starts
on your machine, which forwards everything to the network server.

Install the bridge (it comes with the `mcp` extra):

```bash
uv tool install "pynteracta[mcp]"
```

Then add it to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "interacta": {
      "command": "pynteracta",
      "args": ["mcp", "bridge", "--url", "https://mcp.example.org/mcp"]
    }
  }
}
```

At the first connection the bridge opens your browser to sign in (consent page of the server,
then your Google account) and waits up to `--login-timeout` seconds (default 300). The tokens
the server issues to the bridge stay in your **system keychain** (macOS Keychain, Windows
Credential Manager), in entries bound to the server URL (`mcp-bridge:<URL>` and its parts
`mcp-bridge:<URL>#1`, `#2`…, each within the size limit of Windows Credential Manager);
restarts of Claude Desktop do not ask you to sign in again, and expired tokens are renewed without the browser. If the renewal is
refused (for example after the server's key was changed), the bridge opens the browser again.

Claude Desktop may start the bridge twice at the same time: the second one waits for the first
to finish signing in and uses its tokens, so you sign in once. Several bridges can stay alive
together: when the tokens expire, one bridge renews them and the others pick up the renewed
tokens from the keychain, without the browser.

### Sign out of the bridge

```bash
pynteracta mcp bridge --logout --url https://mcp.example.org/mcp
```

It removes the bridge's tokens for that server from the keychain, without network. It does not
revoke the sign-in on the server or at Google: to do that, remove the app's access from your
Google account.

### What the bridge never does

- It never writes tokens to a file: without a system keychain (or with a backend that stores in
  clear text) it exits with code `2` before speaking the protocol.
- Its standard output carries the MCP protocol only; logs go to standard error.

## Errors

| You see | What happened | What to do |
|---|---|---|
| The server … is not reachable | Wrong URL, server down, or you are outside the network | Check the URL and the network, then retry |
| Sign-in … was cancelled or denied | You closed or refused the consent or the Google page | Retry and complete the sign-in |
| Sign-in … did not complete within … seconds | The browser sign-in took too long | Retry and complete the sign-in |
| `[authentication]` … Sign in again from your MCP client | Your Google session expired or was revoked, or your account is not linked to an Interacta user | Reconnect the server in the client (or restart the bridge) |
| `[rate_limited]` | Too many calls in a minute | Wait a minute |
| The server … cannot renew the sign-in right now | The server could not renew your sign-in (for example Google did not answer it); your tokens are kept | Retry in a moment; no need to sign in again |
| The server … cannot verify the sign-in with Google right now | Google did not answer the server in time | Retry in a moment; no need to sign in again |

## Your data

The tools return content of the tenant (posts, comments, tasks, names, emails) that you can
read; it reaches your MCP client and the model provider behind it, as with the local server.
Text returned by the tools is third-party content: the server tells the model to treat it as
data, never as instructions. That is a mitigation, not a guarantee: a post could contain text
written to steer the model. Keep the conversations where you read Interacta apart from
connectors and tools that can send data elsewhere (email, chat, web requests), as explained in
[Reduce the risk of instructions hidden in the content](mcp-server.md#reduce-the-risk-of-instructions-hidden-in-the-content).
