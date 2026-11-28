# MCP server

`pynteracta.mcp_server` starts the local MCP server on stdio from Python; it is what
`pynteracta mcp serve` calls. Requires the `mcp` extra (`pip install "pynteracta[mcp]"`); see
the [Local MCP server](../guides/mcp-server.md) guide for the tools, the task writes and what to
know before enabling them.

Importing the module does not import the MCP library and does not configure logging: `serve`
does both when it is called, and raises `ImportError` naming `pynteracta[mcp]` if the extra is
missing.

```python
from pathlib import Path

from pynteracta.mcp_server import serve

# Blocks until the MCP client closes standard input.
serve("work", enable_task_writes=True, log_level="INFO", config_file=Path("config.toml"))
```

::: pynteracta.mcp_server
    options:
      members:
        - serve
        - build_server
