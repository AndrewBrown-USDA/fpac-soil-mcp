# MCP Tool Usage

This guide is for client developers and analysts supplying tool arguments.
MCP tool discovery is the source of truth for full input and output schemas.
See the [README](../README.md#tool-reference) for the tool catalog and the
[Quickstart Guide](../QUICKSTART.md) for assistant-facing examples.

All results are preliminary screening evidence, not official FPPA determinations,
certified LESA scores, or completed Form AD-1006 / NRCS-CPA-106.

## Productivity indices

`analyze_farmland_by_polygon`, `analyze_corridor_fppa`, and
`calculate_preliminary_lesa` accept exactly `nccpi`, `csr2`, `cpi`, and `storie`
for `productivity_index`, with `nccpi` as the default.

The [index table](../README.md#productivity-index-selection) identifies the
corresponding ratings. Public arguments are lowercase; uppercase index labels
in response fields are not accepted argument values. Acceptance does not
guarantee a rating exists for the requested location.

Land Evaluation uses the selected index. Polygon and corridor map-unit results
also carry `nccpi_baseline_*` fields as supplementary national context. Missing
baseline ratings remain null, and a failed baseline request reports error
coverage. Land Evaluation remains based on the selected index.

### Argument validation

Uppercase values and aliases are rejected before upstream calls. Supply only
arguments in the discovered tool schema; baseline context is part of polygon
and corridor results without an additional argument.

Internal SDA client normalization and SDV registry aliases are not public MCP
selectors. The [SDV metadata contract](sdv-metadata-contract.md) documents that
lower-level interface separately.

## Polygon analysis

Arguments for `analyze_farmland_by_polygon`:

```json
{
  "geojson": {
    "type": "Polygon",
    "coordinates": [[
      [-93.65, 42.02],
      [-93.63, 42.02],
      [-93.63, 42.04],
      [-93.65, 42.04],
      [-93.65, 42.02]
    ]]
  },
  "productivity_index": "csr2"
}
```

GeoJSON coordinates are longitude, latitude in degrees. This is an illustrative
AOI, not a claim about its classification or ratings. Polygon tools reject
Points and malformed geometries before upstream queries.

For display-capable clients, `include_map=true` on polygon, corridor, or
soil-boundary tools requests map display geometry in result
`_meta["gov.usda.fpac-soil/map"]`. This does not change analytical geometry or
ratings. See the [architecture guide](architecture.md#map-contract-and-example-application)
for the body/metadata distinction.

## Corridor analysis

Arguments for `analyze_corridor_fppa`:

```json
{
  "centerline": "LINESTRING(-93.62 42.02, -93.55 42.08, -93.45 42.15)",
  "buffer_distance": 75,
  "buffer_units": "feet",
  "productivity_index": "nccpi"
}
```

The buffer distance applies on each side of the centerline. Optional
`indirect_geometry` represents staging/access areas; `alternatives` supplies
additional alignments. Use discovery for their complete schemas.
NASS county statistics require the optional integration to be enabled.

## Site Assessment inputs

Use `fppa://site-assessment-criteria` for questions, accepted facts, scoring
rules, and citations. The optional `site_assessment_inputs` object supports:

| Field | Use |
| --- | --- |
| `criteria_facts` | Registry-defined facts keyed by criterion number, with verification and provenance |
| `criteria_inputs` | Analyst-proposed points keyed by criterion number, with a rationale |
| `project_farm_acres` | Affected farm-holding acreage |
| `county_average_farm_acres` | Supplied county-average farm acreage |

For example, this is a **partial**, illustrative input object, not a complete
assessment or evidence about a real project:

```json
{
  "project_farm_acres": 350,
  "criteria_inputs": {
    "2": {
      "awarded_points": 7,
      "justification": "Illustrative analyst proposal; supporting evidence must be reviewed."
    }
  }
}
```

Do not supply both a fact and a point override for the same criterion. Omitted
criteria remain incomplete/unavailable, not verified zero-point findings.
Assumed points may contribute to `conservative_total_lesa_upper_bound`, a separate
bound that is not an evaluated score or threshold result. Proposed Criterion 2
points require a rationale; CDL does not automatically produce those points.

## Farmers Market directory search

Arguments for `search_farmers_markets`:

```json
{
  "longitude": -93.62,
  "latitude": 42.03,
  "radius_miles": 30
}
```

Coordinates are WGS84 degrees. The radius must be greater than zero and at most
100 miles. Enable the integration and set its API key as described in
[Configuration](../README.md#configuration).

Results include search parameters, `listings`, retrieval `provenance`, and
limitations. `status` is `success` for a valid response (including no listings),
`unavailable` when disabled or missing a key, or `error` on upstream failure.
Unavailable/error results include `error_message`. Invalid inputs are MCP errors,
not valid empty searches.

Listings do not establish current operation, service availability, active
farming, or an official FPPA/LESA determination.

## Result handling

Invalid arguments return MCP errors. Valid requests can retain typed partial
results when an upstream source fails. Inspect tool-specific coverage, errors,
provenance, and limitations; do not equate call success with complete evidence.
An empty lookup, an unavailable source, and a failed query are different states.
Missing ratings are not evidence of zero productivity.
