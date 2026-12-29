#!/usr/bin/env bash
# Install the pinned sic-escrow-mcp server locally and print its audit state.
#
#   ./scripts/audit_server.sh
#
# Produces server/node_modules with sic-escrow-mcp 0.1.1 and a tree-wide zod
# override (GHSA-mrhx-c7xc-m3w5, zod < 4.6.6). Point the ADK toolset at that
# tree with:
#   SIC_ADK_MCP_SERVER_JS=server/node_modules/sic-escrow-mcp/dist/mcp.js ./scripts/demo_local.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/server"

npm install --no-fund --no-audit
echo "--- npm ls zod ---"
npm ls zod
echo "--- npm audit ---"
npm audit
echo "--- server entry ---"
ls -l "$ROOT/server/node_modules/sic-escrow-mcp/dist/mcp.js"
