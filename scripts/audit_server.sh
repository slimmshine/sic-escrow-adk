#!/usr/bin/env bash
# Install the pinned sic-escrow-mcp server locally and print its audit state.
#
#   ./scripts/audit_server.sh
#
# Produces server/node_modules with sic-escrow-mcp 0.1.2 (zod ^4.6.6 upstream)
# and a tree-wide ws override to 8.23.4 (ws < 8.23.4 advisories). Point the ADK toolset at that
# tree with:
#   SIC_ADK_MCP_SERVER_JS=server/node_modules/sic-escrow-mcp/dist/mcp.js ./scripts/demo_local.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/server"

npm install --no-fund --no-audit
echo "--- npm ls zod ws ---"
npm ls zod ws
echo "--- npm audit ---"
npm audit
echo "--- server entry ---"
ls -l "$ROOT/server/node_modules/sic-escrow-mcp/dist/mcp.js"
