# AGENTS.md - FPAC Soil MCP Server

## Quick Start

```powershell
# Install locked runtime and development dependencies
uv sync

# Run the MCP server over stdio (default)
uv run fpac-soil-mcp

# Run the mocked test suite
uv run pytest -m "not live_network and not agent_eval"

# Run one test file
uv run pytest tests\test_sda_client.py

# Lint and check formatting
uv run ruff check .
uv run ruff format --check .

# Run the repository validation target
make check

# Build and run the container
docker build -t fpac-soil-mcp .
docker run -i --rm -e MCP_TRANSPORT=stdio fpac-soil-mcp
```

Live network tests require external network access:

```powershell
uv run pytest -m live_network
```

## Find Things

- `src\fpac_soil_mcp\mcp\app.py` - FastMCP factory, server assembly, and console-script entry point (`main()`).
- `main.py` - optional root-level development entry point script.
- `src\fpac_soil_mcp\core\config.py` - environment and `.env` settings.
- `src\fpac_soil_mcp\core\constants.py` - regulatory notices, limitations, citations, and farmland class definitions.
- `src\fpac_soil_mcp\models\soil.py` - Pydantic soil-query responses, source metadata, and structured errors.
- `src\fpac_soil_mcp\models\case.py` - FPPA case records and reviews.
- `src\fpac_soil_mcp\models\integration.py` - census geography and agricultural-statistics schemas.
- `src\fpac_soil_mcp\models\spatial.py` and `src\fpac_soil_mcp\models\lesa.py` - polygon/corridor responses, alternatives, productivity selectors, and Site Assessment inputs/results.
- `src\fpac_soil_mcp\models\draft_forms.py` - typed caller-supplied PDF templates, versioned mappings, and metadata for review-only draft artifacts.
- `src\fpac_soil_mcp\models\coverage.py` - shared soil-mapping and rating-coverage vocabularies.
- `src\fpac_soil_mcp\core\authority.py` - statutory and regulatory authority references, determination categories, and legal thresholds.
- `src\fpac_soil_mcp\core\privacy.py` - data governance, section 1619 compliance, and coordinate privacy guardrails.
- `src\fpac_soil_mcp\domain\workflow.py` - workflow tracking and FPPA evaluation guidance.
- `src\fpac_soil_mcp\domain\official_sources.py` - official dataset provenance, layer, and endpoint registry.
- `src\fpac_soil_mcp\clients\cdl.py` and `src\fpac_soil_mcp\models\cdl.py` - USDA NASS Cropland Data Layer client and responses.
- `src\fpac_soil_mcp\models\map.py` and `src\fpac_soil_mcp\spatial\map_builder.py` - map contract, display layers, and validation.
- `src\fpac_soil_mcp\domain\site_assessment.py` - registry-backed FPPA Site Assessment logic.
- `src\fpac_soil_mcp\domain\fppa.py` and `src\fpac_soil_mcp\domain\lesa.py` - FPPA screening and preliminary LESA scoring.
- `src\fpac_soil_mcp\clients\http.py` - shared HTTP retries, timeouts, and structured errors.
- `src\fpac_soil_mcp\clients\sda\` - SDA client (`client.py`), fixed SQL (`sql_templates.py`), and validated SDV metadata (`sdv_registry.py`).
- `src\fpac_soil_mcp\clients\tigerweb.py` - Census 2020 Urban Areas and county queries.
- `src\fpac_soil_mcp\clients\nass.py` - NASS QuickStats county agricultural context.
- `src\fpac_soil_mcp\clients\farmers_market.py` - USDA Farmers Market directory client.
- `src\fpac_soil_mcp\spatial\geometry.py` - GeoJSON validation, WKT generation, geodesic acreage, and buffering.
- `src\fpac_soil_mcp\domain\polygon_analyzer.py` - exact clipped soil aggregation and polygon screening.
- `src\fpac_soil_mcp\domain\corridor_analyzer.py` - corridor footprints, county partitions, acreage reconciliation, and alternative evaluation.
- `src\fpac_soil_mcp\domain\nccpi_baseline.py` - national baseline context separate from the selected primary index.
- `src\fpac_soil_mcp\mcp\tools\` - grouped tool implementations and centralized registration; `results.py` validates polygon requests and separates map display `_meta`.
- `src\fpac_soil_mcp\mcp\resources\` - reference resources and URI endpoints.
- `src\fpac_soil_mcp\mcp\prompts\` - guided FPPA prompts.
- `src\fpac_soil_mcp\mcp\routes.py` - HTTP-only `/health` and `/meta` routes.
- `src\fpac_soil_mcp\data\` - bundled official data registries and regional scoring references (`official_sources.v1.json`, `regional_scoring.v1.json`).
- `eval\common\` - harness-neutral matching, dataset loader, and validation code shared by Pi and Databricks tiers.
- `eval\contract\` - T0 offline contract tests over the in-memory FastMCP client.
- `eval\fixtures\` - fixtures shared by evaluation runners.
- `eval\pi\` - Pi agent evaluation runner and evaluation tests.
- `eval\databricks\` - T1 Databricks-native agent loop, scorers, runner, notebook, and system prompts; see `eval\databricks\README.md`.
- `eval\criterion2_benchmark.py` - Criterion 2 MCP benchmark runner.
- `eval\fpac_soil_mcp_harness\` - local Node.js browser client/workbench; see its nested `AGENTS.md`.
- `apps\agent-fpac-soil-openai-sdk\` - Databricks chat agent app that calls the deployed MCP server; separate uv project; see its nested `AGENTS.md`.
- `tests\` - pytest test suite (unit, mocked API, integration, and live tests); shared mocks in `tests\conftest.py`.
- `.github\workflows\` - GitHub Actions workflows, including CI.
- `docs\decisions\` - durable architecture decision records.
- `docs\evaluation.md` - evaluation tiers and safe handling of opt-in evaluation artifacts.
- `docs\cfr\` - eCFR reference copies of 7 CFR Part 657 (prime and unique farmlands) and Part 658 (FPPA, LESA and Site Assessment criteria): source XML, generated Markdown, and `manifest.json`; see `docs\cfr\README.md`.
- `scripts\fetch_ecfr.py` - standard-library eCFR fetcher behind `make ecfr` (refresh `docs\cfr\`) and `make ecfr-check` (stale check).
- `planning\` - delivery-planning artifacts; start with `planning\MASTER_PLAN.md` (product mission, target architecture, governance, server roadmap, and delivery tracks), then inspect the directory for execution-specific files.
- `pyproject.toml` - package metadata, dependencies, script entry point, pytest markers, and Ruff settings.
- `Makefile` - canonical install, run, test, evaluation, lint, format, and Docker targets.
- `requirements.txt` - generated pinned requirements export; update with `make requirements`.
- `.env.example` - supported environment variables and defaults.
- `Dockerfile` - production container build.
- `databricks\serverless-environment.yaml` - shared, cached Databricks serverless notebook environment (Node/npm, Databricks MCP libraries); see `QUICKSTART.md`.
- `databricks\bootstrap-serverless.sh` - idempotent install of the same pins for serverless shells without a notebook environment (for example Genie Code).
- `server.json` and `manifest.yaml` - MCP registry and capability metadata.
- `README.md` and `QUICKSTART.md` - user-facing setup, client configuration, API behavior, and regulatory scope.
- `docs\architecture.md` - server component responsibilities, request/data flow, upstream services, and deployment boundaries.

## Workflows

### Add or Change an MCP Tool

1. Implement behavior in `domain\`, `clients\`, or `spatial\` under `src\fpac_soil_mcp\`.
2. Define or update response types in the appropriate `models\` module.
3. Add the callable under `src\fpac_soil_mcp\mcp\tools\`.
4. Export and register it through `src\fpac_soil_mcp\mcp\tools\__init__.py`; `mcp.app.create_mcp_server()` consumes the registrar. Preserve explicit output schemas, invalid-input errors, and `_meta` map separation.
5. Add mocked tests under `tests\`; add a `live_network` test only when the behavior requires the real service.
6. Update `README.md`, `manifest.yaml`, and `server.json` when the public MCP surface changes.

### Add or Change Resources, Prompts, or HTTP Routes

- Resources: implement under `src\fpac_soil_mcp\mcp\resources\`, then wire through its `__init__.py`.
- Prompts: implement under `src\fpac_soil_mcp\mcp\prompts\`, then wire through its `__init__.py`.
- Routes: register in `src\fpac_soil_mcp\mcp\routes.py`; verify with a network transport, not stdio.
- Keep component registration centralized in `mcp.app.create_mcp_server()`.

### Add or Change Client or Domain Modules

1. Base HTTP communication on `clients\http.py` or the dedicated `clients\` module.
2. Add analysis in `domain\polygon_analyzer.py`, `domain\corridor_analyzer.py`, or spatial routines in `spatial\geometry.py`.
3. Centralize regulatory rules and governance policies in `core\constants.py`, `core\authority.py`, and `core\privacy.py`.
4. Add comprehensive mocked tests in `tests\` covering edge cases and error responses.

### Validate a Change

```powershell
make check
```

Run the Pi evaluation suite:

```powershell
make test-eval
```

Run T1 Databricks evaluation:

```powershell
make eval-databricks
```

Run `make test-live` separately when changing requests, SQL templates, parsing, retries, or live integration behavior.

Run `make app-check` when changing anything under `apps\agent-fpac-soil-openai-sdk\` (root `make check` skips `apps\`).

## Infrastructure

- Python: `>=3.11`; package and environment management use `uv` with `uv.lock`. Every uv project pins PyPI as its default index so lock files never record the Databricks package proxy (ADR 0013).
- Console entry point: `fpac-soil-mcp = fpac_soil_mcp.mcp.app:main`; `main.py` is the container/development entry point.
- Default transport: `stdio`.
- Network transports: set `MCP_TRANSPORT=sse` or `MCP_TRANSPORT=http`; default bind is `127.0.0.1:8000`. Use `make run-sse` or `make run-http`.
- Configuration loads from environment variables and an optional repository-root `.env`; copy `.env.example` for local overrides.
- External APIs and Upstream Services:
  - **USDA NRCS Soil Data Access (SDA)**: Tabular API for SSURGO/STATSGO2 soil survey queries, configured by `SDA_TABULAR_URL`.
  - **US Census Bureau TIGERweb**: 2020 Census Urban Areas and Counties (Layer 0) REST API for urbanized area screening and county FIPS resolution.
  - **USDA NASS QuickStats**: Agricultural statistics REST API for county-level farmland baseline contexts, configured by `NASS_API_KEY`.
- HTTP routes: `/health` and `/meta` are registered on the FastMCP application for network transports.
- Tests use mocked `httpx` transports by default. Tests marked `live_network` contact external services (USDA SDA, Census TIGERweb) and are opt-in.
- SDA responses use `JSON+COLUMNNAME`, where the first table row contains column names; parsing is centralized in `clients\sda\client.py`.
- Databricks serverless shells (for example Genie Code) restart often and wipe `/tmp`. Start every shell command that needs `node`, `npm`, `npx`, or the Databricks MCP libraries with `source databricks/bootstrap-serverless.sh` (fast no-op when installed; puts the wrappers on `PATH` and sets `FPAC_SERVERLESS_PYTHON`). Do not install Node from nodejs.org; change versions only in `databricks\serverless-environment.yaml`.
- Databricks Apps deployment uses `app.yaml` and Streamable HTTP on `/mcp`; container defaults are defined in `Dockerfile`.

### Operational Rules

- Preserve the preliminary-screening limitation in every soil-query response: this service does not produce an official FPPA determination, LESA score, Form AD-1006, or NRCS-CPA-106.
- Keep regulatory language and citations centralized in `core\constants.py`; do not duplicate divergent notices in tools.
- Check regulatory wording, point schedules, and citations (for example the Site Assessment bands in `data\site_assessment.v1.json`) against `docs\cfr\`, not memory or model recall. Run `make ecfr-check` before relying on the stored copies and `make ecfr` to refresh them; never edit the generated files by hand.
- Accept only validated coordinates or numeric positive `mukey` values. Do not add user-supplied SQL passthrough.
- Keep SDA queries in fixed templates and retain explicit errors, retry behavior, source metadata, and coverage status.
- Enforce Section 1619 and coordinate privacy protections via `core\privacy.py` where agricultural producer data or sensitive locations are processed.
- Do not make live network tests part of the default offline test path.
- Do not commit `.env`, credentials, local virtual environments, caches, or generated bytecode.

## References

- `README.md` - architecture, MCP interface, configuration, client setup, and FPPA legal context.
- `docs\architecture.md` - detailed architecture diagram, layer responsibilities, data sources, and deployment boundaries.
- `QUICKSTART.md` - shortest installation and client connection path.
- `.env.example` - configuration reference.
- `manifest.yaml` - published MCP tools and resources.
- `server.json` - MCP server launch metadata.
- `planning\MASTER_PLAN.md` - product mission, target architecture, governance, server roadmap, and delivery tracks.
- `docs\decisions\` - architecture decision records.
- `docs\sdv-metadata-contract.md` - SDV metadata rating contract: registry records, validation, per-table behavior, provenance IDs, caveats.
- `docs\cfr\title-7-part-657.md` and `docs\cfr\title-7-part-658.md` - readable eCFR text of 7 CFR Parts 657 and 658 (as-of date and hashes in `docs\cfr\manifest.json`).
- [eCFR 7 CFR Part 658](https://www.ecfr.gov/current/title-7/part-658) and [eCFR 7 CFR Part 657](https://www.ecfr.gov/current/title-7/part-657)
- [FastMCP documentation](https://gofastmcp.com/)
- [USDA NRCS Soil Data Access](https://sdmdataaccess.nrcs.usda.gov/)
- [USDA Web Soil Survey](https://websoilsurvey.sc.egov.usda.gov/)
- [US Census Bureau TIGERweb REST Services](https://tigerweb.geo.census.gov/)
- [USDA NASS QuickStats API](https://quickstats.nass.usda.gov/api)

### Browser Evaluation Harness

- `eval\fpac_soil_mcp_harness\` is the local Node.js/Express browser harness for exercising the MCP server through stdio, SSE, or Streamable HTTP; see its nested `AGENTS.md` and `README.md`.
- `eval\eval_cases.v1.json` is the shared evaluation corpus used by the harness and Python evaluation runners.
- From the repository root, use `Set-Location eval\fpac_soil_mcp_harness; npm install`, then `npm start` or `npm run dev`; run `npm run check` after JavaScript changes.
- The harness defaults to `http://127.0.0.1:3030` and is a local client/workbench, not a production deployment or official FPPA determination system.
