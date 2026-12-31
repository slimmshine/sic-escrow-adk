#!/usr/bin/env python3
"""Two ADK agents hire, deliver and pay through SIC escrow on local Anvil.

  poster (LlmAgent) --sic_post_task-->  escrow  <--sic_claim-- worker (LlmAgent)
  poster --sic_accept--> escrow --payout--> worker

Each agent is a real ADK ``LlmAgent`` with its own ``McpToolset`` over
``npx -y sic-escrow-mcp@0.1.2`` (or a local install via SIC_ADK_MCP_SERVER_JS) and its own signer (a public, valueless Anvil test
key). The model is replaced by ``ScriptedPlanner`` so the demo is deterministic
and needs no LLM credentials; everything else (Runner, tools, transactions) is
real. Writes stay off unless SIC_ADK_ALLOW_WRITES and SIC_MCP_ALLOW_WRITES are
true; this script sets both for the local chain only.

Usage (after deploying script/DeployLocal.s.sol on a local anvil):

  SIC_RPC_URL=http://127.0.0.1:8545 \
  SIC_ESCROW_ADDRESS=0x... SIC_USDC_ADDRESS=0x... \
  python scripts/demo_local.py

Refuses any chain other than Anvil (31337/1337). Keys are never printed.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import urllib.request
import re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from sic_escrow_adk import sic_toolset  # noqa: E402
from sic_escrow_adk.scripted_llm import ScriptedPlanner  # noqa: E402

logging.getLogger("google_adk").setLevel(logging.ERROR)

# Public Anvil default accounts. Not secret, worthless test keys.
POSTER_KEY = os.environ.get(
    "DEMO_POSTER_KEY",
    "0x7c852118294e51e653712a81e05800f419141751be58f605c371e15141b007a6",
)  # anvil account #3 (minted 10,000 MockUSDC by DeployLocal.s.sol)
WORKER_KEY = os.environ.get(
    "DEMO_WORKER_KEY",
    "0x47e179ec197488593b187f80a00eb0da91f1b9d0b13f8733639f19c30a34926a",
)  # anvil account #4

SPEC = (
    "Summarise the SIC escrow README in 3 bullet points. "
    "Demo task posted by an ADK agent against local Anvil."
)
RESULT = (
    "1) SIC locks USDC in escrow for a task. "
    "2) A worker claims and submits a result. "
    "3) The poster accepts and the worker is paid, minus a 0.50% fee."
)
AMOUNT_USDC = os.environ.get("DEMO_AMOUNT_USDC", "2")


def rpc(method: str, params: list) -> dict:
    url = os.environ.get("SIC_RPC_URL", "http://127.0.0.1:8545")
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def chain_id() -> int:
    return int(rpc("eth_chainId", [])["result"], 16)


def usdc_balance(holder: str) -> float | None:
    """MockUSDC.balanceOf(holder), 6 decimals. Returns None if the call fails."""
    try:
        usdc = os.environ["SIC_USDC_ADDRESS"].lower()
        data = "0x70a08231" + holder.lower().replace("0x", "").rjust(64, "0")
        out = rpc("eth_call", [{"to": usdc, "data": data}, "latest"])["result"]
        return int(out, 16) / 1e6
    except Exception:
        return None


def _tool_text(response: dict) -> str:
    """Flatten an MCP tool result (as carried in a FunctionResponse) to text."""
    payload = response.get("response", response)
    parts = payload.get("content") or []
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    return text or json.dumps(payload)


def _json_body(text: str) -> dict:
    try:
        body = json.loads(text)
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


class Phase:
    """One ADK agent + runner + session, printing every tool call."""

    def __init__(self, role: str, toolset, steps: list[dict]):
        self.role = role
        self.planner = ScriptedPlanner(steps=steps, final_text=f"{role} finished")
        self.agent = LlmAgent(
            name=role,
            model=self.planner,
            instruction=f"You are the {role} agent in a SIC escrow demo.",
            tools=[toolset],
        )
        self.runner = InMemoryRunner(agent=self.agent, app_name=f"sic-{role}")
        self.session_id = f"{role}-session"

    async def setup(self) -> None:
        await self.runner.session_service.create_session(
            app_name=f"sic-{self.role}", user_id=self.role, session_id=self.session_id
        )

    async def run(self, prompt: str) -> list[tuple[str, str]]:
        message = types.Content(role="user", parts=[types.Part(text=prompt)])
        results: list[tuple[str, str]] = []
        async for event in self.runner.run_async(
            user_id=self.role, session_id=self.session_id, new_message=message
        ):
            for response in event.get_function_responses():
                results.append((response.name, _tool_text(response.response)))
        return results


async def main() -> int:
    chain = chain_id()
    if chain not in (31337, 1337):
        print(f"Refusing: chain id {chain} is not a local Anvil chain (31337/1337).")
        return 2
    if os.environ.get("SIC_MAINNET", "").lower() in ("1", "true", "yes", "on"):
        print("Refusing: SIC_MAINNET is set; this demo is local-only.")
        return 2
    for key in ("SIC_ESCROW_ADDRESS", "SIC_USDC_ADDRESS"):
        if not os.environ.get(key):
            print(f"Refusing: {key} is not set (run the DeployLocal step first).")
            return 2

    env = {
        "SIC_RPC_URL": os.environ.get("SIC_RPC_URL", "http://127.0.0.1:8545"),
        "SIC_ESCROW_ADDRESS": os.environ["SIC_ESCROW_ADDRESS"],
        "SIC_USDC_ADDRESS": os.environ["SIC_USDC_ADDRESS"],
        "SIC_MAINNET": "false",
    }
    print(f"chain id {chain}, escrow {env['SIC_ESCROW_ADDRESS']}, usdc {env['SIC_USDC_ADDRESS']}")

    poster_tools = sic_toolset(
        allow_writes=True, private_key=POSTER_KEY, env_overrides=env, timeout=120
    )
    worker_tools = sic_toolset(
        allow_writes=True, private_key=WORKER_KEY, env_overrides=env, timeout=120
    )
    worker_addr = str(rpc("eth_accounts", [])["result"][4])

    poster = Phase(
        "poster",
        poster_tools,
        steps=[
            {"tool": "sic_config", "args": {}},
            {"tool": "sic_quote", "args": {"amountUsdc": AMOUNT_USDC}},
            {
                "tool": "sic_post_task",
                "args": {"amountUsdc": AMOUNT_USDC, "inSeconds": "3600", "spec": SPEC},
            },
        ],
    )
    await poster.setup()
    worker = Phase("worker", worker_tools, steps=[])

    task_id = None
    write_calls = {}
    expected_net = None
    final_task_text = ""
    try:
        # 1) poster reads config + quote, then locks the USDC in a new open task
        print("\n== poster: config, quote, post_task ==")
        for name, text in await poster.run("Post a SIC task for a worker to claim."):
            body = _json_body(text)
            if name == "sic_config":
                print(
                    f"[poster] sic_config: chainId={body.get('chainId')} "
                    f"nextTaskId={body.get('nextTaskId')} writesEnabled={body.get('writesEnabled')} "
                    f"signer={body.get('signer')}"
                )
            elif name == "sic_quote":
                expected_net = body.get("workerNetUsdc")
                print(
                    f"[poster] sic_quote: amount={body.get('amountUsdc')} USDC "
                    f"fee={body.get('feeUsdc')} workerNet={body.get('workerNetUsdc')} "
                    f"withinSpendLimit={body.get('withinSpendLimit')}"
                )
            elif name == "sic_post_task":
                task_id = body.get("taskId")
                write_calls["sic_post_task"] = body
                print(
                    f"[poster] sic_post_task: dryRun={body.get('dryRun')} taskId={task_id} "
                    f"amount={body.get('amountUsdc')} fee={body.get('feeUsdc')} tx={body.get('tx')}"
                )
            else:
                print(f"[poster] {name}: {text[:300]}")
        if not task_id:
            print("post_task returned no taskId; aborting.")
            return 1

        # 2) worker claims the open task and submits the result
        worker.planner.steps = [
            {"tool": "sic_claim", "args": {"taskId": str(task_id)}},
            {"tool": "sic_submit", "args": {"taskId": str(task_id), "result": RESULT}},
        ]
        worker.planner._index = 0
        await worker.setup()
        bal_before = usdc_balance(worker_addr)
        print(f"\n== worker {worker_addr}, balance before: {bal_before} USDC ==")
        for name, text in await worker.run("Claim the task, do the work, submit the result."):
            body = _json_body(text)
            if name in ("sic_claim", "sic_submit"):
                write_calls[name] = body
                print(f"[worker] {name}: dryRun={body.get('dryRun')} taskId={task_id} tx={body.get('tx')}")
            else:
                print(f"[worker] {name}: {text[:300]}")

        # 3) poster accepts -> escrow pays the worker
        poster.planner.steps.append({"tool": "sic_accept", "args": {"taskId": str(task_id)}})
        print("\n== poster: accept ==")
        for name, text in await poster.run("Accept the submitted work."):
            body = _json_body(text)
            if name == "sic_accept":
                print(f"[poster] sic_accept: dryRun={body.get('dryRun')} taskId={task_id} tx={body.get('tx')}")
                write_calls["sic_accept"] = body
            else:
                print(f"[poster] {name}: {text[:300]}")

        # 4) worker checks the task state and its USDC balance
        worker.planner.steps = [{"tool": "sic_read_task", "args": {"taskId": str(task_id)}}]
        worker.planner._index = 0
        print("\n== worker: read_task + balance ==")
        for name, text in await worker.run("Confirm the task is accepted and paid."):
            final_task_text = text
            print(f"[worker] {name}: {text[:500]}")
        bal_after = usdc_balance(worker_addr)
        paid = None if bal_before is None or bal_after is None else round(bal_after - bal_before, 6)
        print(f"[worker] balance after: {bal_after} USDC (delta {paid})")
        problems = []
        for tool_name in ("sic_post_task", "sic_claim", "sic_submit", "sic_accept"):
            body = write_calls.get(tool_name) or {}
            if body.get("dryRun") is not False:
                problems.append(tool_name + ": dryRun is not False")
            txv = str(body.get("tx", ""))
            if not re.fullmatch(r"0x[0-9a-fA-F]{64}", txv):
                problems.append(tool_name + ": missing or malformed tx " + txv)
        status = None
        try:
            status = json.loads(final_task_text).get("statusName")
        except Exception:
            mstat = re.search(r"statusName.*?([A-Za-z]+)", final_task_text)
            status = mstat.group(1) if mstat else None
        if status != "Accepted":
            problems.append("final statusName is " + repr(status) + ", expected Accepted")
        if expected_net is None or paid is None:
            problems.append("cannot verify payout: expected_net=" + repr(expected_net) + " paid=" + repr(paid))
        elif abs(float(paid) - float(expected_net)) > 1e-6:
            problems.append("worker payout " + str(paid) + " != quoted workerNet " + str(expected_net))
        if problems:
            print("SELF-CHECK FAILED:")
            for prob in problems:
                print("  - " + prob)
            return 1
        print("SELF-CHECK OK: 4 write txs confirmed, status Accepted, worker delta " + str(paid) + " == quoted " + str(expected_net))
        print(
            f"\nSUCCESS: task #{task_id} posted by poster, claimed+submitted by worker, "
            f"accepted by poster; worker paid {paid} USDC"
        )
        return 0
    finally:
        await poster_tools.close()
        await worker_tools.close()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
