# FPAC Soil MCP Server

[![CI](https://github.com/AndrewBrown-USDA/fpac-soil-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/AndrewBrown-USDA/fpac-soil-mcp/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastMCP](https://img.shields.io/badge/FastMCP-2.0+-green.svg)](https://github.com/jlowin/fastmcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An [MCP](https://modelcontextprotocol.io/) server that lets compatible assistants query USDA Natural Resources Conservation Service (NRCS) soil data, USDA National Agricultural Statistics Service (NASS) land-cover and agricultural data, and U.S. Census boundaries for preliminary **Farmland Protection Policy Act (FPPA)** screening.

---

## Table of Contents

- [Overview](#overview)
- [Architecture & Data Flow](#architecture--data-flow)
- [Features](#features)
- [Data Sources](#data-sources)
- [FPPA Regulatory Scope & Limitations](#fppa-regulatory-scope--limitations)
- [Installation & Setup](#installation--setup)
- [Execution Modes](#execution-modes)
- [Standard MCP Client Configuration](#standard-mcp-client-configuration)
- [Tool Reference](#tool-reference)
- [Resources, Prompts & HTTP Routes](#resources-prompts--http-routes)
- [Configuration](#configuration)
- [Evaluation](#evaluation)
- [For Contributors](#for-contributors)
- [License](#license)

---

## Overview

Federal projects and environmental reviews may need preliminary information about **Prime Farmland**, **Unique Farmland**, or **Farmland of Statewide or Local Importance**. This MCP server lets compatible clients query official soil and related public datasets using a point, map-unit key, project area, or corridor.

The server reports source data and screening context to support review. It does not replace consultation with USDA NRCS or make an official FPPA determination.

---

## Architecture & Data Flow

The server exposes MCP tools, resources, and guided prompts through FastMCP. Tool handlers validate MCP inputs, coordinate domain and spatial operations, and call dedicated clients for USDA and Census services. Responses retain source provenance, coverage, and screening limitations. HTTP deployments also expose `/health` and `/meta`; these routes are separate from the MCP tool surface.

```mermaid
flowchart TB
    HOST["Compatible assistants / MCP clients"]
    APP["Example agent and map app<br/>Chat, AOI/corridor maps, assessment questionnaire"]

    subgraph SERVER["FPAC Soil MCP server"]
        MCP["FastMCP<br/>stdio / SSE / Streamable HTTP"]
        SOIL["Soil tools<br/>Point, map-unit, interpretations, geometry"]
        ANALYSIS["Analysis tools<br/>Polygon, corridor, preliminary LESA"]
        URBAN["Urban screening"]
        CDL["CDL histogram and context"]
        MARKET["Optional Farmers Market listings"]
        REF["Guidance tools, resources and prompts<br/>Notices, classes, assessment criteria"]
        RESULT["Typed results and map layer descriptors"]
        DISPLAY["Map display geometry in MCP _meta<br/>gov.usda.fpac-soil/map"]
    end

    SDA["NRCS Soil Data Access<br/>SSURGO soils and ratings"]
    CENSUS["Census TIGERweb<br/>Urban areas and counties"]
    NASS["NASS QuickStats<br/>Optional county agricultural context"]
    COVER["NASS Cropland Data Layer<br/>Mapped land cover"]
    FOOD["USDA Local Food Portal<br/>Farmers Market directory"]
    GIS["Future GIS clients<br/>Consume the same MCP map contract"]

    HOST --> MCP
    APP -->|"Streamable HTTP"| MCP
    MCP --> SOIL & ANALYSIS & URBAN & CDL & MARKET & REF
    SDA -->|"Soils and ratings"| SOIL & ANALYSIS
    CENSUS -->|"Boundary geometry"| ANALYSIS & URBAN
    NASS -->|"County context for corridors"| ANALYSIS
    COVER -->|"Land-cover evidence"| CDL
    FOOD -->|"Directory context"| MARKET
    SOIL & ANALYSIS & URBAN & CDL & MARKET & REF --> RESULT
    RESULT -->|"Evidence for assistants"| HOST
    RESULT -->|"Analysis and layer descriptions"| APP
    RESULT -->|"include_map=true: display output in _meta"| DISPLAY
    DISPLAY -->|"Display data, separate from model content"| APP
    RESULT -.-> GIS
    DISPLAY -.-> GIS
```

The example app uses the server's map layer descriptions and separate display
metadata to render screening results. Dashed connections show future GIS clients
consuming the same map contract, not an existing GIS deployment.

The implementation is organized into transport and registration (`mcp/`), domain workflows (`domain/`), shared geospatial operations (`spatial/`), upstream adapters (`clients/`), and typed contracts and policy (`models/`, `core/`). The detailed component diagram, data flows, and deployment boundaries are in the [Architecture Guide](docs/architecture.md).

---

## Features

- **Soil and farmland information**: Look up soil map units and USDA farmland classifications by point, map-unit key, or project-area boundary.
- **Project-area summaries**: Review farmland categories, acreage, soil productivity ratings, and overlap with Census urban boundaries.
- **Preliminary LESA screening**: Calculate candidate Land Evaluation and Site Assessment results from available soil data and supplied Site Assessment inputs. Criterion 2 points may be supplied by an analyst with a rationale; the server does not automatically derive them from CDL.
- **Cropland Data Layer context**: Explore mapped CDL classes in an area and nearby bands. CDL is a land-cover dataset; it does not verify active farming, determine farmland classification, or automatically produce a Criterion 2 score.
- **Corridor screening**: Summarize soil and agricultural context along a line-based project corridor and compare alternatives.
- **Optional agricultural context**: Retrieve county agricultural statistics and nearby Farmers Market directory listings when those integrations are enabled.
- **Traceable results**: Responses identify sources, coverage, and limitations to help users interpret screening evidence.

### Productivity index selection

The polygon, corridor, and preliminary LESA tools accept these four values for
`productivity_index`:

| Tool value | Index |
| :--- | :--- |
| `nccpi` (default) | National Commodity Crop Productivity Index, version 3 |
| `csr2` | Iowa Corn Suitability Rating |
| `cpi` | Crop Productivity Index |
| `storie` | California Revised Storie Index |

Use the lowercase values above in tool arguments; index labels in results may
be uppercase. Availability depends on the soil survey and location, so an accepted
index may still have missing ratings.

The selected index is used for Land Evaluation. Polygon and corridor results
also report separate NCCPI v3 national-baseline context; that context does not
replace the selected index in scoring. Check coverage and limitations for both.
See the [tool usage guide](docs/tool-usage.md) for argument examples and result handling.

---

## FPPA Regulatory Scope & Limitations

### 7 CFR Part 657 vs. 7 CFR Part 658

| Reference | What it covers | How this service uses it |
| :--- | :--- | :--- |
| **7 CFR Part 657** | USDA criteria for Prime, Unique, and Statewide or Local Important Farmland. | Reports the SSURGO farmland classification associated with queried soil map units. |
| **7 CFR Part 658** | FPPA review requirements, including formal evaluation and agency review. | Provides preliminary screening context only; it does not complete an official review or form. |

### Regulatory Notice

> **IMPORTANT LIMITATION**:
> Results are preliminary screening information, not an official FPPA determination. The server can calculate candidate Land Evaluation and Site Assessment scores from available data and supplied inputs, but does not issue official scores, complete Form AD-1006 or NRCS-CPA-106, or replace review by USDA NRCS. Contact the appropriate USDA NRCS office for formal review.

The `populate_draft_form` tool accepts a **caller-supplied fillable AcroForm PDF** for AD-1006 (site projects) or NRCS-CPA-106 (linear projects). Its request uses a typed `template` (`media_type: "application/pdf"` and `content_base64`) and a versioned `mapping` record containing `schema_version`, caller-declared `template_id` and `template_revision`, and mappings from semantic keys to PDF text-field names with required/optional status. The caller must set `inputs_confirmed: true` to attest that supplied inputs are confirmed; the server records the assertion but does not verify its truth. Optional `lesa` must be a matching `PreliminaryLESAResponse` from `calculate_preliminary_lesa`; optional `additional_values` supply other text values.

Example request shape (the template content below is a placeholder for the caller's PDF bytes encoded as base64):

```json
{
  "form_type": "AD-1006",
  "template": {
    "media_type": "application/pdf",
    "content_base64": "<base64-encoded caller-supplied PDF>"
  },
  "metadata": {
    "project_name": "Example project",
    "agency": "Example agency",
    "project_type": "site",
    "county": "Example county",
    "state": "CO"
  },
  "mapping": {
    "schema_version": "1.0",
    "template_id": "caller-template",
    "template_revision": "revision-1",
    "mappings": [
      {
        "semantic_key": "project_name",
        "pdf_field_name": "ProjectName",
        "required": true
      }
    ]
  },
  "inputs_confirmed": true
}
```

The tool returns the generated, watermarked PDF as an `application/pdf` embedded resource; structured output contains artifact metadata, not `pdf_base64` or source field values. It reports populated, missing-required, and missing-optional semantic keys. Unavailable mapped values remain blank, including missing LESA scores. Templates must be unsigned, unencrypted, fillable AcroForm PDFs (not flat or XFA forms), no more than 10 MiB and 20 pages; the generated PDF is also capped at 10 MiB. Streamable HTTP accepts request bodies up to 16 MiB so a maximum-size PDF encoded as base64 plus its JSON request can reach the tool-level 10 MiB validation. The server does not persist or log raw templates, generated PDF bytes, or field values. This is a preliminary, review-only artifact, not an official determination or completed NRCS form; the tool does not fetch or bundle agency forms or fill signature/certification fields.

Before use, verify the selected MCP client's trace/log retention policy: downstream client traces and logs are outside the server's retention guarantee. Deployed size, latency, and retention behavior must be verified separately under the G88 acceptance gate; this local contract does not establish G87 template availability or G88 deployment acceptance. Review every draft with the appropriate NRCS office before use.

---

## Data Sources

| Source | Information used | Important context |
| :--- | :--- | :--- |
| [USDA NRCS Soil Data Access (SDA)](https://sdmdataaccess.nrcs.usda.gov/) | SSURGO soil map units, farmland classifications, geometry, and selected soil interpretations. | Soil inventory data; not a site-specific agency determination. |
| [USDA NASS Cropland Data Layer (CDL)](https://www.nass.usda.gov/Research_and_Science/Cropland/Release/) | Annual mapped land-cover class distributions for project areas and nearby zones. | Mapped classes are not evidence of current activity, ownership, or official farmland status. |
| [USDA NASS Quick Stats](https://quickstats.nass.usda.gov/) | Optional county-level agricultural statistics used for context in corridor screening. | Disabled by default; see [Configuration](#configuration). Agricultural Census or survey summaries, not parcel-level measurements. |
| [USDA Local Food Portal Farmers Market Directory](https://www.usdalocalfoodportal.com/fe/datasharing/) | Optional Farmers Market directory listings near a requested location. | Disabled by default; see [Configuration](#configuration). Listings do not establish current operation or service availability. |
| [U.S. Census Bureau TIGERweb](https://tigerweb.geo.census.gov/) | Census urban-area and county boundaries. | Boundary overlap is screening context and should be confirmed for formal review. |

CDL results include observed class codes and labels, class counts or shares, product vintage, coverage status, and source provenance. The context tool summarizes the area of interest, a one-mile exterior ring, and a 30-metre exterior band when complete coverage can be established. The histogram tool accepts caller-selected CDL class codes; neither tool assigns farmland classes, decides whether land is actively farmed, or automatically scores Site Assessment Criterion 2. Analysts may provide Criterion 2 points as Site Assessment inputs with a rationale; those proposed points are not an official NRCS score.

These datasets describe different things: SSURGO farmland classes are soil-based classifications, soil productivity ratings describe selected soil interpretations, and CDL classes represent mapped land cover. They are complementary screening evidence and should not be treated as interchangeable.

---

## Installation & Setup

### Requirements

- **Python**: `>=3.11`
- **Package Manager**: [uv](https://docs.astral.sh/uv/) (recommended) or `pip`

### Using `uv` (Recommended)

```powershell
git clone https://github.com/AndrewBrown-USDA/fpac-soil-mcp.git
Set-Location fpac-soil-mcp
uv sync
```

### Using Standard `pip`

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

---

## Execution Modes

The server supports local MCP clients and network-hosted deployments:

- **Standard I/O (`stdio`)**: Default mode for a local MCP client.
- **Server-Sent Events (`sse`)** / **Streamable HTTP (`http`)**: Network modes for remote MCP clients.

### Local Stdio

```powershell
uv run fpac-soil-mcp
```

### Network SSE / HTTP

```powershell
$env:MCP_TRANSPORT="sse"
$env:MCP_HOST="0.0.0.0"
$env:MCP_PORT="8000"
uv run fpac-soil-mcp
```

The standalone server does not configure authentication. Keep network listeners on a trusted network or behind an access-control proxy; do not expose them directly to the public internet.

### Docker Container

The repository includes a production multi-stage `Dockerfile` with dedicated build and slim runtime stages (`ghcr.io/astral-sh/uv:python3.11-bookworm-slim`), non-root `appuser` execution, and a built-in container health check.

```powershell
# Build container image
docker build -t fpac-soil-mcp .

# Run container over stdio
docker run -i --rm -e MCP_TRANSPORT=stdio fpac-soil-mcp

# Run container over SSE / HTTP
docker run -d --rm -p 127.0.0.1:8000:8000 -e MCP_TRANSPORT=sse -e MCP_HOST=0.0.0.0 -e MCP_PORT=8000 --name fpac-soil-mcp fpac-soil-mcp
```

### Docker Compose development stack

The root `compose.yaml` runs the MCP server, Python agent/map app, and JavaScript harness together. The agent uses local-development mode and needs an OpenAI-compatible model API; by default, it expects that API on the host at `http://host.docker.internal:8090/v1`.

```powershell
Copy-Item .env.compose.example .env.compose
# Edit .env.compose and set AGENT_MODEL to the model ID served by your model API.
docker compose --env-file .env.compose up --build
```

Open the agent/map app at `http://127.0.0.1:3000` and the MCP harness at `http://127.0.0.1:3030`. The MCP server is also available on `http://127.0.0.1:8000/mcp`. Published ports bind to loopback by default; change the `*_PUBLISHED_PORT` values in `.env.compose` to avoid local port conflicts.

The harness connects to the MCP service over Streamable HTTP and loads the shared evaluation corpus. The app and harness wait for the MCP health check before starting. The agent's explicit local MCP URL is restricted to the Compose `mcp` service hostname or loopback addresses.

To run the optional llama.cpp service, place a GGUF model in the configured model directory, set `LLAMA_CPP_MODEL_FILE`, change `LOCAL_LLM_BASE_URL` to `http://llama:8080/v1`, then start with the profile:

```powershell
docker compose --env-file .env.compose --profile llm up --build
```

Model files are mounted read-only and are not downloaded by Compose. The default stack does not start a model service. Stop the stack with `docker compose --env-file .env.compose down`.

---

## Standard MCP Client Configuration

Example configuration for an MCP client.

### Standard I/O (`stdio`) Boilerplate

```json
{
  "mcpServers": {
    "fpac-soil": {
      "command": "uv",
      "args": [
        "--directory",
        "C:\\path\\to\\fpac-soil-mcp",
        "run",
        "fpac-soil-mcp"
      ],
      "env": {
        "MCP_TRANSPORT": "stdio"
      }
    }
  }
}
```

*Note for Windows hosts: use Windows-style directory paths (e.g., `"D:\\workspace\\fpac-soil-mcp"`).*

### Streamable HTTP (`http`)

```json
{
  "mcpServers": {
    "fpac-soil": {
      "url": "http://127.0.0.1:8000/mcp"
    }
  }
}
```

For SSE transport, use `http://127.0.0.1:8000/sse`.

---

## Tool Reference

Tools accept validated coordinates, map-unit keys, or project geometries.
MCP tool discovery provides the full input and output schemas; the
[tool usage guide](docs/tool-usage.md) covers argument examples and result handling.

| Tool | What it does |
| :--- | :--- |
| `populate_draft_form` | Fill a typed caller-supplied PDF template using a versioned field mapping; return a watermarked, review-only embedded PDF and metadata, not an official determination. |
| `explain_fppa_screening_scope` | Explain the difference between preliminary screening and formal FPPA review. |
| `list_farmland_classes` | List USDA NRCS farmland-class categories and regulatory references. |
| `get_farmland_classification_by_point` | Look up soil map unit and farmland classification at a coordinate. |
| `get_farmland_classification_by_mukey` | Look up soil and farmland information by SSURGO map-unit key. |
| `get_soil_polygons_by_geometry` | Return intersecting SSURGO map-unit polygons and attributes. |
| `get_soil_interpretations` | Retrieve USDA soil interpretation ratings for map units. |
| `check_urban_area_exemption` | Screen a point or project area against Census 2020 Urban Areas. |
| `analyze_farmland_by_polygon` | Summarize soil map units, farmland classes, acreage, urban context, and selected productivity ratings in a project area. |
| `analyze_cdl_histogram` | Summarize selected Cropland Data Layer classes in a project area. |
| `analyze_cdl_context` | Summarize mapped Cropland Data Layer classes in the project area and two surrounding zones. |
| `search_farmers_markets` | Find USDA Local Food Portal Farmers Market directory listings near a coordinate. |
| `analyze_corridor_fppa` | Summarize soil and agricultural context along a linear corridor, by county, with optional alternatives. |
| `calculate_preliminary_lesa` | Calculate preliminary LESA screening context from supplied project information and available soil data. |

Invalid requests return MCP errors. Valid requests may return partial evidence
when a source is unavailable; inspect coverage, errors, and limitations rather
than treating a successful tool call as proof of complete data.

---

## Resources, Prompts & HTTP Routes

### Resources

- `fppa://regulatory-notice`: Regulatory scope and limitations.
- `fppa://screening-guidance`: Preliminary screening and formal-review context.
- `fppa://farmland-classes`: SSURGO farmland-class definitions and references.
- `fppa://site-assessment-criteria`: Site Assessment criteria and scoring references.

### Prompts

Four guided prompts cover general screening, corridor analysis, urban-area context, and site assessment. MCP clients can discover their available arguments and render them when needed.

### HTTP routes

For network transports, `GET /health` reports service health and `GET /meta` returns server metadata and citations. Discover MCP tools, resources, and prompts through the MCP protocol.

---

## Configuration

The default transport is `stdio`. For a network deployment, set `MCP_TRANSPORT`
to `sse` or `http` and configure `MCP_HOST` and `MCP_PORT`.

Optional integrations are disabled by default:

| Integration | Enable with | Credential |
| :--- | :--- | :--- |
| NASS Quick Stats | `NASS_ENABLED=true` | `NASS_API_KEY` |
| Farmers Market directory | `USDA_LOCAL_FOOD_ENABLED=true` | `USDA_LOCAL_FOOD_API_KEY` |

Set credentials in the server process environment or a local, untracked `.env`
file. Do not commit or share keys. See [`.env.example`](.env.example) for supported
settings and the [Quickstart Guide](QUICKSTART.md) for client setup.

## Evaluation

Offline tests check MCP input/output contracts and mocked upstream behavior.
Opt-in Pi and Databricks evaluations check agent behavior separately. See the
[evaluation guide](docs/evaluation.md) for how to run these checks and handle
their artifacts.

## For Contributors

The [development guide](docs/development.md) covers local checks, the browser
workbench, and Databricks serverless setup. See [AGENTS.md](AGENTS.md) for repository
conventions, the [architecture guide](docs/architecture.md) for implementation
boundaries, and the [evaluation guide](docs/evaluation.md) for validation and
artifact handling.

---

## License

This project is in the worldwide public domain domestically under 17 U.S.C. § 105 and licensed under the [MIT License](LICENSE.md) internationally and for third-party contributions. See [INTENT.md](INTENT.md) and [LICENSE.md](LICENSE.md) for full licensing details and government notices.
