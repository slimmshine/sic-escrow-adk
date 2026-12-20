#!/usr/bin/env python3
"""Connect to sic-escrow-mcp through an ADK McpToolset and list its tools.

Read-only. Runs the MCP server with writes off and no private key; only
lists what the server advertises (no RPC call is made).
"""

import asyncio
import sys

from sic_escrow_adk import sic_toolset


async def main() -> int:
    allow_writes = "--allow-writes" in sys.argv
    toolset = sic_toolset(allow_writes=allow_writes)
    try:
        tools = await toolset.get_tools()
        print(f"connected to sic-escrow-mcp, {len(tools)} tools")
        for tool in tools:
            desc = (tool.description or "").strip().splitlines()[0][:100]
            print(f"  {tool.name}: {desc}")
    finally:
        await toolset.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
