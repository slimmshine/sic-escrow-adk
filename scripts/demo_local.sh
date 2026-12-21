#!/usr/bin/env bash
# One-command local demo for the SIC ADK integration.
#
#   1. clones siccfo/sic-escrow (once) and starts a throwaway Anvil chain
#   2. deploys MockUSDC + SICEscrow with the repo's script/DeployLocal.s.sol
#   3. runs scripts/demo_local.py: poster agent posts, worker agent claims and
#      submits, poster accepts, worker is paid (all through npx sic-escrow-mcp)
#
# Nothing touches Base mainnet. Needs: foundry (anvil, forge), node 20+ (npx),
# git, and the Python venv with `pip install -e .`.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SIC_DIR="${SIC_SRC_DIR:-$ROOT/.sic-escrow}"
RPC_PORT="${ANVIL_PORT:-8545}"
RPC_URL="http://127.0.0.1:$RPC_PORT"
PYTHON="${PYTHON:-$ROOT/.venv/bin/python}"

export PATH="$HOME/.foundry/bin:$PATH"
export FOUNDRY_DISABLE_NIGHTLY_WARNING=1
for tool in git anvil forge npx; do
  command -v "$tool" >/dev/null || { echo "missing: $tool" >&2; exit 1; }
done
[ -x "$PYTHON" ] || { echo "missing python venv: $PYTHON (run: python3 -m venv .venv && .venv/bin/pip install -e .)" >&2; exit 1; }

if [ ! -d "$SIC_DIR/.git" ]; then
  echo "cloning siccfo/sic-escrow into $SIC_DIR"
  git -c advice.detachedHead=false clone --quiet --depth 1 https://github.com/siccfo/sic-escrow.git "$SIC_DIR"
fi
if [ ! -d "$SIC_DIR/lib/forge-std" ]; then
  mkdir -p "$SIC_DIR/lib"
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch v1.11.0 https://github.com/foundry-rs/forge-std "$SIC_DIR/lib/forge-std"
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch v5.3.0 https://github.com/OpenZeppelin/openzeppelin-contracts "$SIC_DIR/lib/openzeppelin-contracts"
fi

ANVIL_PID=""
cleanup() { [ -n "$ANVIL_PID" ] && kill "$ANVIL_PID" 2>/dev/null || true; }
trap cleanup EXIT

if ! curl -s -m 5 -X POST -H 'Content-Type: application/json' \
     --data '{"jsonrpc":"2.0","id":1,"method":"eth_chainId","params":[]}' "$RPC_URL" | grep -q '"result"'; then
  echo "starting anvil on $RPC_PORT"
  anvil --port "$RPC_PORT" --silent >/dev/null 2>&1 &
  ANVIL_PID=$!
  sleep 3
fi

echo "deploying SICEscrow + MockUSDC on $RPC_URL"
(cd "$SIC_DIR" && PRIVATE_KEY="${DEPLOYER_KEY:-0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80}" \
  forge script script/DeployLocal.s.sol --rpc-url "$RPC_URL" --broadcast >/dev/null)

DEPLOY_JSON="$SIC_DIR/broadcast/DeployLocal.s.sol/31337/run-latest.json"
USDC=$("$PYTHON" -c "import json,sys;d=json.load(open(sys.argv[1]));print(next(t['contractAddress'] for t in d['transactions'] if t['contractName']=='MockUSDC'))" "$DEPLOY_JSON")
ESCROW=$("$PYTHON" -c "import json,sys;d=json.load(open(sys.argv[1]));print(next(t['contractAddress'] for t in d['transactions'] if t['contractName']=='SICEscrow'))" "$DEPLOY_JSON")

echo "USDC=$USDC ESCROW=$ESCROW"
echo

SIC_RPC_URL="$RPC_URL" SIC_ESCROW_ADDRESS="$ESCROW" SIC_USDC_ADDRESS="$USDC" \
  "$PYTHON" "$ROOT/scripts/demo_local.py"
