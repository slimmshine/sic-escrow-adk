"""ADK McpToolset wiring for the sic-escrow-mcp stdio server."""

from __future__ import annotations

import os
from typing import Iterable, Mapping

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters

from .config import sic_mcp_env

# Tools exposed by sic-escrow-mcp 0.1.1 (see SIC sdk/README.md).
SIC_READ_TOOLS = [
    "sic_config",
    "sic_quote",
    "sic_list_tasks",
    "sic_read_task",
    "sic_preview_resolve",
]
SIC_WRITE_TOOLS = [
    "sic_post_task",
    "sic_assign_worker",
    "sic_claim",
    "sic_submit",
    "sic_accept",
    "sic_finalize",
    "sic_dispute",
    "sic_resolve",
    "sic_refund",
    "sic_cancel",
]
SIC_ALL_TOOLS = SIC_READ_TOOLS + SIC_WRITE_TOOLS


DEFAULT_MCP_PACKAGE = "sic-escrow-mcp@0.1.1"


def sic_toolset(
    *,
    allow_writes: bool = False,
    private_key: str | None = None,
    tool_filter: Iterable[str] | None = None,
    timeout: float = 60.0,
    command: str = "npx",
    package: str = DEFAULT_MCP_PACKAGE,
    server_js: str | None = None,
    env_overrides: Mapping[str, str] | None = None,
) -> McpToolset:
    """Create a Google ADK McpToolset backed by `npx -y sic-escrow-mcp@0.1.1`.

    Read-only by default: only the read/dry-run tools are exposed and the MCP
    server is started with writes disabled. Pass ``allow_writes=True`` (plus a
    SIC_PRIVATE_KEY in the environment and SIC_MCP_ALLOW_WRITES=true) to
    expose the write tools.

    ``private_key`` lets two agents in one process each run their own MCP
    server under their own signer (used by scripts/demo_local.py with the
    public local Anvil test keys). It is only honoured when writes are enabled
    and is never printed.
    """
    overrides = dict(env_overrides or {})
    if allow_writes:
        overrides.setdefault("SIC_ADK_ALLOW_WRITES", "true")
        overrides.setdefault("SIC_MCP_ALLOW_WRITES", "true")
    env = sic_mcp_env(overrides, private_key=private_key)

    if tool_filter is None:
        tool_filter = SIC_ALL_TOOLS if allow_writes else SIC_READ_TOOLS

    # Optional: run a local, audit-clean install (./scripts/audit_server.sh)
    # instead of downloading through npx -- either explicitly or through
    # SIC_ADK_MCP_SERVER_JS=server/node_modules/sic-escrow-mcp/dist/mcp.js.
    server_js = server_js or os.environ.get("SIC_ADK_MCP_SERVER_JS") or None
    if not server_js:
        package = os.environ.get("SIC_ADK_MCP_PACKAGE") or package

    if server_js:
        params = StdioServerParameters(
            command="node",
            args=[str(server_js)],
            env=env,
        )
    else:
        params = StdioServerParameters(
            command=command,
            args=["-y", package],
            env=env,
        )
    return McpToolset(
        connection_params=StdioConnectionParams(server_params=params, timeout=timeout),
        tool_filter=list(tool_filter),
    )
