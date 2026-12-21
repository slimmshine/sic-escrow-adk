"""ADK McpToolset wiring for the sic-escrow-mcp stdio server."""

from __future__ import annotations

from typing import Iterable, Mapping

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters

from .config import sic_mcp_env

# Tools exposed by sic-escrow-mcp 0.3.x (see SIC sdk/README.md).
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


def sic_toolset(
    *,
    allow_writes: bool = False,
    private_key: str | None = None,
    tool_filter: Iterable[str] | None = None,
    timeout: float = 60.0,
    command: str = "npx",
    package: str = "sic-escrow-mcp",
    env_overrides: Mapping[str, str] | None = None,
) -> McpToolset:
    """Create a Google ADK McpToolset backed by `npx -y sic-escrow-mcp`.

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

    params = StdioServerParameters(
        command=command,
        args=["-y", package],
        env=env,
    )
    return McpToolset(
        connection_params=StdioConnectionParams(server_params=params, timeout=timeout),
        tool_filter=list(tool_filter),
    )
