# Development Guide

This guide covers contributor setup and local workbenches. For end-user setup,
see the [Quickstart Guide](../QUICKSTART.md); repository conventions and the
source map are in [AGENTS.md](../AGENTS.md).

## Local checks

From the repository root, install the locked environment with `uv sync`.
Run the offline suite and code-quality checks:

```powershell
uv run pytest -m "not live_network and not agent_eval"
uv run ruff check .
uv run ruff format --check .
```

Live-network tests are opt-in. Pi agent evaluations require the Pi CLI and
credentials; Databricks agent evaluations have separate environment and access
requirements. See the [evaluation guide](evaluation.md) rather than treating
these runs as ordinary unit tests.

## Browser workbench

The [local MCP harness](../eval/fpac_soil_mcp_harness/README.md) connects through
stdio, SSE, or Streamable HTTP:

```powershell
Set-Location eval\fpac_soil_mcp_harness
npm install
npm start
```

Open `http://127.0.0.1:3030`. Use `npm run dev` for watch mode or `npm run check`
for JavaScript syntax checks. The default stdio connection launches the server
from the repository root.

For an existing server, set `MCP_MODE=sse` with
`MCP_URL=http://127.0.0.1:8000/sse`, or `MCP_MODE=http` with
`MCP_URL=http://127.0.0.1:8000/mcp`.

The workbench is local-only. Its deterministic evaluation cases check protocol
results, not LLM tool selection or deployed access control. The
[agent/map app](../apps/agent-fpac-soil-openai-sdk/README.md) and
[Databricks evaluation runner](../eval/databricks/README.md) are separate projects.
All screening remains preliminary.

## Databricks serverless setup

In a serverless notebook's Environment pane, select a custom base environment
using the uploaded repository file
[`databricks/serverless-environment.yaml`](../databricks/serverless-environment.yaml).
Databricks caches its Node/npm and MCP library dependencies. Ad hoc installations
in temporary storage may be lost when compute restarts.

For a serverless shell without a notebook environment, run this from the
repository root before commands needing Node/npm or the Databricks MCP libraries:

```bash
source databricks/bootstrap-serverless.sh
```

The bootstrap uses the same pins and is idempotent. Update shared pins through
the environment file rather than installing a different Node distribution.
