"""Environment for the sic-escrow-mcp stdio server.

Safe by default:
  * local Anvil (http://127.0.0.1:8545) unless SIC_MAINNET=true is set explicitly
  * SIC_MCP_ALLOW_WRITES=false and the private key is NOT forwarded unless
    BOTH SIC_ADK_ALLOW_WRITES=true and SIC_MCP_ALLOW_WRITES=true are set
  * spend limit defaults to 5 USDC per task

Nothing here prints or logs secret values.
"""

from __future__ import annotations

import os
from typing import Mapping

MAINNET_DEFAULTS = {
    "SIC_RPC_URL": "https://mainnet.base.org",
    "SIC_ESCROW_ADDRESS": "0x6a156bb17046cb941b79ac7691b242163f98a472",
    "SIC_USDC_ADDRESS": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
}

LOCAL_DEFAULTS = {
    "SIC_RPC_URL": "http://127.0.0.1:8545",
    # The repo's DeployLocal.s.sol addresses are printed by the demo; set these
    # in the environment when running against your own local deploy.
    "SIC_ESCROW_ADDRESS": "",
    "SIC_USDC_ADDRESS": "",
}

_TRUE = {"1", "true", "yes", "on"}


def _flag(value: str | None) -> bool:
    return (value or "").strip().lower() in _TRUE


def sic_mcp_env(overrides: Mapping[str, str] | None = None) -> dict[str, str]:
    """Return the environment passed to `npx -y sic-escrow-mcp`.

    Starts from the current process environment (so PATH/npx work) and
    normalises the SIC_* variables. SIC_PRIVATE_KEY is only forwarded when
    writes are enabled explicitly on the ADK side too.
    """
    env = dict(os.environ)
    env.setdefault("SIC_MCP_MAX_TASK_USDC", "5")

    mainnet = _flag(env.get("SIC_MAINNET")) or _flag(
        (overrides or {}).get("SIC_MAINNET")
    )
    for key, value in (MAINNET_DEFAULTS if mainnet else LOCAL_DEFAULTS).items():
        if not env.get(key) and not (overrides and (overrides or {}).get(key)):
            if value:
                env[key] = value

    env["SIC_MAINNET"] = "true" if mainnet else "false"

    adk_writes = _flag(env.get("SIC_ADK_ALLOW_WRITES"))
    mcp_writes = _flag(env.get("SIC_MCP_ALLOW_WRITES"))
    writes = adk_writes and mcp_writes
    env["SIC_MCP_ALLOW_WRITES"] = "true" if writes else "false"

    if not writes:
        # Never leak a key into the MCP server when writes are off.
        env.pop("SIC_PRIVATE_KEY", None)
    elif not env.get("SIC_PRIVATE_KEY"):
        raise RuntimeError(
            "Writes are enabled but SIC_PRIVATE_KEY is not set. Provide it via "
            "your secret store; do not put real keys in source files."
        )

    if overrides:
        for key, value in overrides.items():
            if key.startswith("SIC_") and key != "SIC_PRIVATE_KEY":
                env[key] = str(value)
    return env
