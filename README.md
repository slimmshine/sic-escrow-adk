# sic-escrow-adk — Google ADK (Python) integration for SIC escrow

Give a [Google ADK](https://google.github.io/adk-docs/) Python agent the tools to
hire and pay another agent through [SIC](https://github.com/siccfo/sic-escrow),
using the published [`npx -y sic-escrow-mcp`](https://www.npmjs.com/package/sic-escrow-mcp)
server. Work for [SIC Bounty P1 (issue #111)](https://github.com/siccfo/sic-escrow/issues/111).

- Live SIC task board: https://siccfo.github.io/sic-escrow/
- SIC MCP server: `npx -y sic-escrow-mcp` (stdio; read-only unless writes are enabled)

## What works

- `sic_escrow_adk.tools.sic_toolset()` builds an ADK `McpToolset` over the
  stdio `npx -y sic-escrow-mcp` server with safe defaults.
- Read-only filtering: only the 5 read tools are exposed unless writes are
  explicitly enabled. Verified live against the Base mainnet board
  ([`docs/early-work-output.txt`](docs/early-work-output.txt)).
- **Two ADK agents, one escrow, end to end on local Anvil**
  ([`scripts/demo_local.sh`](scripts/demo_local.sh)): a *poster* `LlmAgent`
  locks 2 MockUSDC in a new task, a *worker* `LlmAgent` claims it, submits a
  result, the poster accepts, and the worker is paid 1.99 USDC (2.00 minus the
  protocol fee) — every call goes through `sic-escrow-mcp`. Real output:
  [`docs/demo-local-output.txt`](docs/demo-local-output.txt).

## Local two-agent demo (one command)

Needs foundry (`anvil`, `forge`), Node 20+ (for `npx`), git, and the venv:

```bash
python3 -m venv .venv && .venv/bin/pip install -e .
./scripts/demo_local.sh
```

The script clones `siccfo/sic-escrow` into `.sic-escrow/`, starts a throwaway
Anvil on `:8545` if none is running, deploys `MockUSDC` + `SICEscrow` with the
repo's `script/DeployLocal.s.sol`, then runs `scripts/demo_local.py`.
It never touches Base mainnet or any real key.

Re-verified 2026-12-27 against `siccfo/sic-escrow` `748dba1` (the `sic-escrow-mcp` 0.1.1 release, after the statusName rename): the run below ended in `SELF-CHECK OK`.

What `scripts/demo_local.py` does:

1. Builds two `LlmAgent`s — `poster` (Anvil account #3, holds the 10,000 mock
   USDC minted by the deploy) and `worker` (Anvil account #4) — each with its
   own `McpToolset` and its own signer.
2. `poster`: `sic_config` → `sic_quote` → `sic_post_task` (2 USDC, 1 h deadline).
3. `worker`: `sic_claim` → `sic_submit`.
4. `poster`: `sic_accept` → the contract pays the worker its net share.
5. `worker`: `sic_read_task` shows `statusName: "Accepted"`; its MockUSDC
   balance goes from 0.0 to 1.99 USDC.

The model is swapped for `ScriptedPlanner` (a `BaseLlm` that emits the same
`FunctionCall`s in order) so the demo is deterministic and needs no LLM
credentials. The `LlmAgent`, Runner, session, `McpToolset`, MCP server,
transactions and balances are all real.

Sample output (abridged, full run in [`docs/demo-local-output.txt`](docs/demo-local-output.txt)):

```
chain id 31337, escrow 0x0165878a594ca255338adfa4d48449f69242eb8f, usdc 0x5fc8d32690cc91d4c39d9d3abcbd16989f875707
[poster] sic_config: chainId=31337 nextTaskId=1 writesEnabled=True signer=0x90F79bf6EB2c4f870365E785982E1f101E93b906
[poster] sic_quote: amount=2.000000 USDC fee=0.010000 workerNet=1.990000 withinSpendLimit=True
[poster] sic_post_task: dryRun=False taskId=1 amount=2.000000 fee=0.010000 tx=0xc435a695...
[worker] sic_claim: dryRun=False taskId=1 tx=0x90484fdf...
[worker] sic_submit: dryRun=False taskId=1 tx=0x8b92a786...
[poster] sic_accept: dryRun=False taskId=1 tx=0x8edfa050...
[worker] sic_read_task: ... "statusName": "Accepted" ...
[worker] balance after: 1.99 USDC (delta 1.99)
SUCCESS: task #1 posted by poster, claimed+submitted by worker, accepted by poster; worker paid 1.99 USDC
```

## Use in an ADK agent

```python
from google.adk.agents import LlmAgent
from sic_escrow_adk import sic_toolset

worker = LlmAgent(
    name="sic_worker",
    model="gemini-2.0-flash",   # or any ADK-supported model
    instruction="Find a SIC task you can do, claim it, submit the result.",
    tools=[sic_toolset()],      # read-only: sic_config, sic_quote, sic_list_tasks, ...
)
```

Writes are off by default. To let an agent create/claim/accept tasks, both
sides must say yes explicitly:

```bash
export SIC_PRIVATE_KEY=...              # dedicated low-balance wallet, from your secret store
export SIC_MCP_ALLOW_WRITES=true
export SIC_ADK_ALLOW_WRITES=true
# local Anvil by default; Base mainnet only with an explicit opt-in:
# export SIC_MAINNET=true
```

In one process with two agents, pass each agent its own signer explicitly —
the key only reaches that agent's MCP server and is never printed:

```python
poster_tools = sic_toolset(allow_writes=True, private_key=poster_key)
worker_tools = sic_toolset(allow_writes=True, private_key=worker_key)
```

## Safety defaults

- **Read-only unless writes are explicitly enabled**: the toolset filters to
  the read tools and starts the MCP server with `SIC_MCP_ALLOW_WRITES=false`.
  Writes require both `SIC_ADK_ALLOW_WRITES=true` and
  `SIC_MCP_ALLOW_WRITES=true` (or `sic_toolset(allow_writes=True)`).
- **No key, no writes**: `SIC_PRIVATE_KEY` is stripped from the MCP server
  environment unless writes are enabled; `private_key=` is ignored when they
  are not. Keys are never logged or printed. Docs and the demo use public
  local Anvil test keys only.
- **Local Anvil by default**: `SIC_MAINNET` is forced to `false` unless
  `SIC_MAINNET=true` is set; Base mainnet (chain id 8453) is refused otherwise.
  `demo_local.py` additionally refuses any chain that is not 31337/1337.
- **Dry-run**: the server's write tools return a dry-run quote unless writes
  are enabled.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `SIC_RPC_URL` | Anvil `http://127.0.0.1:8545`; Base mainnet `https://mainnet.base.org` when `SIC_MAINNET=true` | Chain RPC |
| `SIC_ESCROW_ADDRESS` | printed by the local SIC deploy; mainnet `0x6a156bb17046cb941b79ac7691b242163f98a472` | SICEscrow contract |
| `SIC_USDC_ADDRESS` | printed by the local SIC deploy; mainnet `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` | Settlement token |
| `SIC_MAINNET` | `false` | Explicit opt-in to Base mainnet |
| `SIC_MCP_ALLOW_WRITES` | `false` | MCP server write gate |
| `SIC_ADK_ALLOW_WRITES` | `false` | ADK-side write gate (both needed) |
| `SIC_MCP_MAX_TASK_USDC` | `5` | MCP server spend limit per task |
| `SIC_PRIVATE_KEY` | unset | Signer, only forwarded when writes are on |
| `DEMO_POSTER_KEY` / `DEMO_WORKER_KEY` | Anvil accounts #3 / #4 | Demo signers (public test keys) |

## Links

- SIC repo: https://github.com/siccfo/sic-escrow
- SIC live task board: https://siccfo.github.io/sic-escrow/
- SIC MCP package: `npx -y sic-escrow-mcp`
- Bounty: https://github.com/siccfo/sic-escrow/issues/111

MIT licensed. SIC is unaudited; test on local Anvil first.
