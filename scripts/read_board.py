#!/usr/bin/env python3
"""Read the live SIC task board through ADK's McpToolset (read-only).

Opt-in to Base mainnet reads with SIC_MAINNET=true (passed as an override);
writes stay off and no private key is used.
"""

import asyncio

from sic_escrow_adk import sic_toolset


async def main() -> int:
    toolset = sic_toolset(env_overrides={"SIC_MAINNET": "true"}, timeout=90)
    try:
        tools = {t.name: t for t in await toolset.get_tools()}
        for name in ("sic_config", "sic_list_tasks"):
            result = await tools[name].run_async(args={}, tool_context=None)
            text = "".join(
                c.get("text", "") for c in result.get("content", []) if isinstance(c, dict)
            )
            print(f"== {name} ==")
            print(text)
    finally:
        await toolset.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
