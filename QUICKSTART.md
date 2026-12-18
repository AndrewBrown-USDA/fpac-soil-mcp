# Quickstart Guide: FPAC Soil MCP Server

Connect an MCP-compatible assistant to the server and try preliminary soil and
FPPA screening. Results support analyst review; they are not official FPPA
determinations, certified LESA scores, or completed agency forms.

## 1. Install and run

You need Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```powershell
git clone https://github.com/AndrewBrown-USDA/fpac-soil-mcp.git
Set-Location fpac-soil-mcp
uv sync
uv run fpac-soil-mcp
```

The default transport is standard I/O (`stdio`). An MCP client normally launches
this process itself; a manually launched server waits for protocol messages,
not interactive chat.

## 2. Connect your MCP client

Add this to your client's MCP configuration, replacing the directory with the
repository's absolute path:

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

The configuration file's location and connection controls depend on your client.
Use its tool-discovery view to confirm the server is connected.
For Streamable HTTP, SSE, or Docker setup, see the
[README](README.md#execution-modes).

## 3. Try a screening task

These are illustrative inputs, not preverified classifications or project facts.
Ask your assistant to report sources, coverage, and limitations alongside results.

### Discover the server

> List the FPAC Soil tools, resources, and guided prompts. Explain what preliminary
> screening can tell me and what requires formal USDA NRCS review.

### Look up a point or map unit

> Retrieve the soil map unit and farmland classification at latitude 41.8781,
> longitude -93.0977. Report the source and any missing information.

For a known SSURGO map-unit key, ask for a lookup by `mukey`. To inspect ratings,
ask `get_soil_interpretations` for the interpretation and map units of interest.
Do not assume a point is prime, non-prime, or exempt before reviewing evidence.

### Analyze a project area

> Analyze farmland acreage and Census urban-area overlap for this project area.
> Use `productivity_index="csr2"` and explain any missing ratings.

Supply a GeoJSON Polygon or MultiPolygon with that request. The
[tool usage guide](docs/tool-usage.md#polygon-analysis) provides a complete example.
You can also request soil map-unit boundaries or CDL land-cover context for the
same area.

The four accepted index values are `nccpi` (default), `csr2`, `cpi`, and `storie`.
Use lowercase values; rating availability varies by location. Polygon and
corridor results also report separate NCCPI v3 baseline context, without replacing
the selected scoring index. See [index selection](README.md#productivity-index-selection).

### Screen a corridor or compare alternatives

> Screen this corridor by county using a 75-foot buffer on each side:
> `LINESTRING(-93.62 42.02, -93.55 42.08, -93.45 42.15)`.
> Report farmland acreage, ratings, coverage, and any unavailable county data.

You can supply alternative alignments and indirect staging areas. NASS county
statistics are optional and require configuration. For Site Assessment, ask the
assistant to use `fppa://site-assessment-criteria` and collect supported inputs
before requesting preliminary LESA scoring. Missing criteria are not verified
zero-point findings, and a conservative upper bound is not an evaluated score.

### Find nearby Farmers Market listings

> Find Farmers Market directory listings within 30 miles of longitude -93.62,
> latitude 42.03. Report the source and any availability limitations.

Enable this optional integration first using the
[configuration settings](README.md#configuration). Directory listings do not
confirm current operation or determine FPPA eligibility.

## 4. Use guided prompts and interpret results

Clients that support MCP prompts can discover these templates:

| Prompt | Purpose |
| --- | --- |
| `fppa_screening_assistant` | General preliminary screening |
| `fppa_corridor_screening_assistant` | Linear-project workflow |
| `fppa_urban_exemption_assistant` | Urban-boundary screening context |
| `fppa_site_assessment_assistant` | Site Assessment evidence and review |

Check coverage and limitations even when a tool call succeeds. Invalid inputs
return MCP errors; valid requests with source failures may retain useful partial
evidence. Neither partial evidence nor a complete response is an official agency
determination.

## Further reading

- [README](README.md): capabilities, data sources, deployment, and configuration.
- [Tool usage](docs/tool-usage.md): argument examples, compatibility, and result fields.
- [Development](docs/development.md): checks, browser workbench, and serverless setup.
- [Evaluation](docs/evaluation.md): evaluation checks and artifact handling.
