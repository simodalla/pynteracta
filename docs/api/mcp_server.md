# MCP server

`pynteracta.mcp_server` starts the MCP server from Python, locally on stdio or as a network
server over HTTP, and the bridge to a network server; it is what `pynteracta mcp serve` and
`pynteracta mcp bridge` call. Requires the `mcp` extra (`pip install "pynteracta[mcp]"`); see
the guides [Local MCP server](../guides/mcp-server.md),
[Network MCP server](../guides/mcp-network-server.md) and
[Connecting to the network MCP server](../guides/mcp-bridge.md).

Importing the module does not import the MCP library and does not configure logging: the
functions do both when they are called, and raise `ImportError` naming `pynteracta[mcp]` if the
extra is missing.

```python
from pathlib import Path

from pynteracta.mcp_server import bridge, bridge_logout, serve

# Local server on stdio; blocks until the MCP client closes standard input.
serve("work", enable_task_writes=True, log_level="INFO", config_file=Path("config.toml"))

# Write groups: comments and posts only in community 12, as a dry run.
serve("work", enable_writes=["comments", "posts"], write_communities=[12], dry_run_writes=True)

# Network server over HTTP; the other settings, write groups included, come from
# PYNTERACTA_MCP_* and from the [mcp_server] table of config.toml.
serve("tenant", transport="http", http={"public_url": "https://mcp.example.org"})

# Bridge to a network server, for clients that start only local processes.
bridge("https://mcp.example.org/mcp", login_timeout=300)
removed = bridge_logout("https://mcp.example.org/mcp")
```

::: pynteracta.mcp_server
    options:
      members:
        - serve
        - build_server
        - bridge
        - bridge_logout
