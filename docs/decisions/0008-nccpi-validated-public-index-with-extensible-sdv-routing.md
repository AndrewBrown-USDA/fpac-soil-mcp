---
id: "0008"
title: "NCCPI, CSR2, CPI, and Storie as Validated Public Productivity Indexes"
status: "Accepted"
date: 2026-09-28
authors:
  - "Andrew G. Brown"
supersedes: null
superseded_by: null
source_context: "EXECUTION_PLAN_17, EXECUTION_PLAN_26, EXECUTION_PLAN_27, EXECUTION_PLAN_57"
---

# 8. NCCPI, CSR2, CPI, and Storie as Validated Public Productivity Indexes

Public MCP calls use the lowercase argument values `nccpi`, `csr2`, `cpi`,
and `storie`. Uppercase enum names below are internal index labels.
See the [tool usage guide](../tool-usage.md#productivity-indices).

## Context and Problem Statement

FPPA Land Evaluation scores require soil productivity ratings. The appropriate
productivity index varies by state: Iowa uses CSR2, Minnesota uses CPI,
California uses the Revised Storie Index, and most states default to NCCPI v3.
EP17 implemented dynamic Soil Data Viewer (SDV) attribute routing to support
multiple indexes. After implementation and remediation (EP20, EP22, EP23),
EP26 temporarily narrowed the validated public contract to NCCPI only while
lower-level custom query paths were retained for future extensibility.

## Decision Drivers

* Different states use different productivity indexes for FPPA Land Evaluation.
* SDA's `sdvattribute` metadata table can dynamically resolve storage locations
  for any named attribute.
* EP20 revealed that cointerp aggregation rules for state-specific indexes
  required non-trivial fixes; EP22-23 required further remediation.
* Validating each state index against real-world benchmarks requires index-specific
  test fixtures and domain expertise per state.
* Shipping unvalidated state indexes in the public tool API risks incorrect
  Land Evaluation scores.

## Considered Options

1. **NCCPI as the validated public contract, extensible lower-level SDV routing
   retained** — expose only `ProductivityIndexType.NCCPI` through the public
   MCP tool API. Retain lower-level SDA client methods that accept custom
   index metadata for future validated state indexes. Unsupported index
   requests are rejected before reaching SDA.
2. **Full multi-index public API** — expose CSR2, CPI, Storie, and NCCPI in the
   public enum without per-index validation.
3. **NCCPI only, no extensibility** — hardcode NCCPI everywhere and remove
   dynamic routing infrastructure.

## Decision Outcome

Chosen option: **Validated public indexes with extensible SDV routing
retained**. The current public contract is the four-selector set NCCPI, CSR2
(Iowa Corn Suitability Rating), CPI (Crop Productivity Index), and STORIE
(California Revised Storie Index). EP27 and EP31 validated the extensibility
claim of the original design. Adding the state indexes required only:
1. A new `ProductivityIndexType.CSR2` enum value
2. Fixed SQL templates for `mapunit.iacornsr`
3. Routing branches in `get_productivity_ratings` / `get_county_max_productivity_rating`
4. Expanded NCCPI-only guards in polygon, corridor, and tool layers
5. Live-verified benchmark fixture (IA169 county max = 96)

No architectural changes were needed, confirming the extensible design.

### Consequences

* **Positive**: `ProductivityIndexType` enum contains the four validated public
  selectors `NCCPI`, `CSR2`, `CPI`, and `STORIE`.
  Unsupported index requests are rejected at the tool level before reaching
  SDA, preventing unvalidated scores from reaching users.
* **Positive**: The lower-level `sda_client.py` methods still support dynamic
  SDV attribute routing with explicit validated metadata, so adding a future
  state index requires adding the enum value and test fixtures, not architectural
  changes.
* **Positive**: Null/unrated screening with explicit notices prevents mathematical
  distortion and provides transparency in LE scoring.
* **Positive**: CSR2 is now available for Iowa-based Land Evaluation, using
  the direct `mapunit.iacornsr` column (integer scale 5-100). Non-Iowa counties
  correctly return None for CSR2.
* **Positive**: CPI is now available for ND/SD/MN-based Land Evaluation, using
  component-weighted `component.cropprodindex` (integer scale 1-100). Non-populated
  counties correctly return None.
* **Positive**: Storie is now available for California-based Land Evaluation,
  reusing the NCCPI cointerp SQL templates with rule name
  "AGR - California Revised Storie Index (CA)" (float scale 0-1).
  Non-California counties correctly return None.
* **Negative**: Three remediation waves (EP20 cointerp rules, EP22 productivity
  preservation, EP23 productivity ratings) were needed before EP26 could
  confidently narrow the public contract.

## Validation & Compliance

EP17 (2026-09-28) established dynamic SDV routing. EP20 (commit `9cbcc7ed`)
fixed cointerp aggregation rules. EP22-23 remediated productivity preservation.
EP26 (commit `cc822eaa`) temporarily narrowed the public contract:
STATE_26 line 48 records "public and test contracts now expose validated
national NCCPI only." EP27 (2026-10-15 → 2026-10-19) validated and added the
state-specific productivity indexes, making all four members of the current
public contract:
* `ProductivityIndexType` enum: NCCPI, CSR2, CPI, STORIE
* CSR2: `SDA:MAPUNIT_IACORNSR` — fixed SQL, IA169 max = 96.0
* CPI: `SDA:COMPONENT_CROPPRODINDEX` — component-level, MN167 max = 100.0
* Storie: `SDA:COINTERP_STORIE_CA` — reuses NCCPI cointerp template,
  CA077 max ≈ 0.995
* Benchmark fixtures in `tests/fixtures/le_benchmarks.json`

EP31 (2026-10-19) code-review remediation of EP27:
* Extracted `VALIDATED_PRODUCTIVITY_INDEXES` (auto-all frozenset) and
  `SUPPORTED_INDEX_MSG` (dynamically generated) constants in `models.py`
* Consolidated inline guard tuples across 5 source files to use the frozenset
* Added `_round_for_index()` rounding helper and alias frozensets in `sda_client.py`
* Fixed CPI `compkind != 'miscellaneous area'` filter (B5) and zero-sentinel (B4)
* Added rounding-precision and guard-acceptance tests

The public response fields are generic (`productivity_rating`,
`productivity_rating_class`, and `productivity_rating_source`). Selector
aliases normalize before routing, filtering, sentinel handling, and rounding.
NCCPI and STORIE use a 0–1 scale with three-decimal output; CSR2 uses 5–100
and CPI uses 1–100 with integer output. Provenance is selector-specific:
`SDA:NCCPI_V3`, `SDA:MAPUNIT_IACORNSR`, `SDA:COMPONENT_CROPPRODINDEX`, and
`SDA:COINTERP_STORIE_CA`. Index-aware sentinels are excluded before
aggregation; valid CSR2/CPI `99.0` remains rated. County normalization uses a
validated override when supplied, otherwise the selected index's per-area-symbol
county maximum. The former `nccpi_rating` and `nccpi_class` aliases remain
removed from the public schema.

The retained architectural boundary is `sda_client.py`: dynamic SDV routing
remains there, and no dedicated routing module is extracted.

### Amendment (2026-10-27, EP39)

This amendment clarifies the decision above; status stays Accepted and the
public selector set is unchanged.

* Storie aggregation now follows the SDV method for its record, Dominant
  Condition (tie-break: lower value wins), instead of the component-weighted
  average described above. Public Storie values change; the CA077 county
  maximum stays 0.995. NCCPI, CSR2, and CPI values are unchanged.
* 2026-10-28: CPI now applies its SDV nulls-as-zero flag (null-rated
  components count as 0 beside rated ones; map units with no CPI data stay
  unrated). A few public CPI values drop (MN167: 2800029 from 83 to 79); the
  MN167 county maximum stays 100. NCCPI and CSR2 values remain unchanged. See
  [ADR 0014](0014-registry-validated-sdv-metadata-contract.md).
* Generic SDV routing is governed by
  [ADR 0014](0014-registry-validated-sdv-metadata-contract.md): only
  registry-validated `sdvattribute` records can be rated, and the four public
  selectors run through the same registry engine. The `SQL_PRODUCTIVITY_*`
  templates and `_round_for_index()` named above have been retired; precision,
  sentinels, and provenance now come from the registry.

### Amendment (2026-11-18, EP57)

This amendment extends the decision above; status stays Accepted and the
public selector set is unchanged.

* `analyze_farmland_by_polygon` and `analyze_corridor_fppa` now always return
  the NCCPI v3 national baseline for every map unit, whatever
  `productivity_index` is selected. The purpose is simpler tool calling and
  consistent baseline productivity data across states.
* Each `SoilMapUnitAcreage` carries `nccpi_baseline_rating`, `_rating_class`,
  `_rating_source`, `_coverage_status`, `_rated_pct` and `_total_pct`. For an
  NCCPI primary they equal the primary values and no extra SDA call is made;
  any other selector costs one NCCPI interpretation query per analysis (per
  county segment for corridors). The polygon CSV gains
  `nccpi_baseline_rating` and `nccpi_baseline_rating_class`.
* Null means no rating: unpopulated, miscellaneous and non-soil map units,
  sentinel values, and a failed baseline query all yield null, never 0 or
  any value readable as a rating. A failed baseline query adds one limitation
  line and leaves the primary ratings unchanged. Coverage status is null when
  SDA returns no row.
* Land Evaluation is still computed only from `productivity_index`; the
  baseline is context and never enters LE, relative ratings or benchmarks.
* Breaking: the `include_nccpi` argument is removed from both tools, the
  analyzers and their callers. MCP clients that still send it receive a
  validation error.
* Follow-ups, not decided here: an NCCPI relative rating against a county
  benchmark, a single SDA call that returns primary and baseline together, and
  showing the baseline on the map.
