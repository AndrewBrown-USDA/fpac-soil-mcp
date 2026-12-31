# FPAC Soil MCP Master Plan

## Summary

`fpac-soil-mcp` is a Model Context Protocol (MCP) server for Farmland Protection Policy Act (FPPA) screening. It connects assistants to USDA Natural Resources Conservation Service (NRCS) Soil Data Access (SDA) and other public-facing APIs.

The current server provides preliminary soil and farmland screening, polygon and corridor analysis, candidate LESA calculations, corridor-alternative comparisons, map results, and caller-mapped population of watermarked draft PDFs. Broader case and site-alternatives workflows, standard-template form packages, clearance letters, and annual CPA-2 reporting remain roadmap goals and are not part of the current server surface.

The server uses public data to produce preliminary screening estimates. It does not issue official NRCS land determinations or sign formal agency documents.

The roadmap has two parts: server Phases 0-8 (section 3) and parallel delivery tracks for Deployment (D), Evaluation (E), the Agent App (A), and the MCP Workbench (W) (see [Delivery Tracks](#delivery-tracks)).

## 1. Problem and Goals

### Problem

General-purpose tools cannot query or interpret official soil databases safely. Raw database rows lack regulatory context. Users risk mistaking raw soil attributes for binding agency rulings.

Furthermore, existing desktop GIS automation tools (such as the Colorado NRCS ArcGIS Python Toolbox) require proprietary ArcGIS Pro desktop software, local `arcpy` geoprocessing licenses, manual periodic downloads of USDA NASS Census CSV tables, and local file geodatabase maintenance. Moreover, desktop toolboxes introduce a severe single-county simplification limitation on linear corridors (collapsing multi-county infrastructure alignments to the single largest county by area).

### Goals

The longer-term roadmap aims to give MCP clients the capabilities below. These are roadmap goals, not a list of features currently shipped; see the phase and delivery-track status notes for implementation status and remaining work.

1. Register FPPA requests with submitting agencies, dates, and status.
2. Ingest polygon and linear corridor Areas of Interest (AOIs) with automated geodesic buffering and unit conversions (`feet`, `meters`, `miles`).
3. Query authoritative SSURGO soil map units and farmland classes via live USDA NRCS Soil Data Access (SDA) REST endpoints.
4. Calculate direct, indirect, alternative, and excluded acreage using equal-area projections (EPSG:6933 and local CRS).
5. Intersect, partition, and reconcile multi-county corridors across county boundaries without arbitrary single-county simplifications.
6. Retrieve live county agricultural census baselines from the USDA NASS QuickStats REST API.
7. Retrieve preliminary recent mapped agricultural-land-cover evidence from the USDA NASS CDL ImageServer for AOI screening.
8. Perform automated Decennial Urban Area spatial screening via US Census Bureau TIGERweb REST endpoints.
9. Calculate candidate Land Evaluation (LE) relative ratings normalized by county baselines, supporting state-specific productivity indexes (CSR2, CPI, Storie Index).
10. Calculate preliminary Site Assessment (SA) scores implementing 7 CFR § 658.5(c) corridor scoring rules.
11. Populate watermarked draft Form AD-1006 (parcels) and Form NRCS-CPA-106 (corridors), starting with caller-supplied fillable AcroForm PDFs and versioned mappings, then progressing to approved standard templates and canonical placeholder tags.
12. Generate watermarked, non-official draft FPPA clearance and exemption letters from screening evidence; do not make legal exemption determinations.
13. Compare project design alternatives (Alternatives B, C, and D) side-by-side with strict analytical neutrality.
14. Track request lifecycle, claimed exemptions, and calculation audits in an ACID-compliant local SQLite case store.
15. Generate annual multi-agency Form NRCS-CPA-2 reporting workbooks aggregating all 19 statutory indicators across the 22 Federal action agencies.
16. Keep human authority boundaries explicit on all outputs.

### Users

- Federal and state project planners running initial environmental reviews.
- NEPA and environmental analysts gathering preliminary soil data.
- Grant reviewers checking cited SSURGO map units.
- NRCS field staff tracking and reporting incoming FPPA cases.
- Reporting coordinators preparing annual CPA-2 summaries.

### Non-Goals

The server does not:
- Make binding NRCS Land Evaluation determinations.
- Approve agency Site Assessment scores.
- Grant legal FPPA exemptions.
- Select preferred project alternatives.
- Sign or certify Form AD-1006 or CPA-106.
- Write directly to authoritative agency case databases.
- Run unvalidated, arbitrary user SQL.

## 2. Target Architecture

The diagram below includes planned components as well as current services. A stateless `populate_draft_form` tool is implemented: the caller supplies an unsigned fillable AcroForm PDF, metadata, explicit PDF field mappings, and optionally a matching preliminary LESA result; the tool returns a watermarked PDF. It does not retrieve standard templates, persist cases, or create official forms. The case store, full standard-template form and letter generator, and CPA-2 reporting engine remain unimplemented. For the implemented component boundaries and request flow, see the [Architecture Guide](../docs/architecture.md).

```mermaid
flowchart LR
    U["User / assistant Agent"] --> H["MCP Client"]
    H --> M["FastMCP Server"]

    subgraph Core ["fpac-soil-mcp Core Engine"]
        M --> V["Input Validation & Geometry Engine"]
        V --> T{"Tool Router"}
        T --> PT["Point / Map Unit Lookup"]
        T --> AOI["Polygon AOI Analysis"]
        T --> COR["Multi-County Corridor Engine"]
        T --> LESA["Preliminary LE-SA Workbench"]
        T --> ALT["Alternatives Comparison"]
        T --> DOC["Draft PDF Population (current) / Standard Templates & Letters (planned)"]
        T --> CPA2["CPA-2 Annual Reporting Engine"]

        PT --> SDA[("USDA NRCS SDA REST API\nLive Soil Map Units & NCCPI")]
        AOI --> SDA
        COR --> SDA
        AOI --> TIGER[("US Census TIGERweb REST API\nUrban Area Overlay Layer 0")]
        COR --> TIGER
        COR --> NASS[("USDA NASS QuickStats REST API\nCounty Ag Baselines")]
        LESA --> NASS
        LESA --> SDA

        SDA --> DB[("Project SQLite Case Store\nCases, Geometries, Audit Logs")]
        TIGER --> DB
        NASS --> DB
        LESA --> DB
        ALT --> DB
        DOC -. planned case persistence .-> DB
        CPA2 --> DB
    end

    DB --> OUT["Draft Artifacts, Forms, Letters & CPA-2 Rollup"]
    OUT --> H
```

### Key Principles

- **Cloud-Native & Headless**: Zero dependency on proprietary desktop GIS (`arcpy`), local geodatabases, or manual CSV maintenance.
- **Single Entry Point**: All transports (`stdio`, `sse`, `http`) use one unified runner.
- **Strict Query Boundaries**: Predefined, parameterized SQL templates and REST endpoints only. No dynamic SQL passthrough.
- **True Multi-County Partitioning**: Segment linear corridors by county, fetch county-specific soils, retrieve NASS baselines when enabled or report unavailable data, and enforce sum reconciliation.
- **Explicit Provenance**: Responses include applicable source metadata, timestamps, coverage, and caveats.
- **Clear Status Codes**: Soil mapping uses `covered`, `partial`, `unmapped`, or `error`; rating coverage uses `rated`, `partial`, `unrated`, `unmapped`, `unknown`, or `error` (see [ADR 0019](../docs/decisions/0019-shared-coverage-vocabularies.md)).
- **Human Authority**: Software generates estimates; only designated officials approve formal determinations.

### Delivery Surfaces

Clients use only the server's public MCP surface. The current surfaces are: the MCP server, deployed as the `mcp-fpac-soil` Databricks App on Streamable HTTP `/mcp`; the Databricks agent app, a separate MCP client project ([ADR 0012](../docs/decisions/0012-databricks-agent-app-as-separate-mcp-client.md); its model goes through model gateway per the ADR's 2026-10-23 amendment); the MCP Workbench, a local client for developers and admins that is not an authorization boundary; and the evaluation tiers T0 (in-memory contract tests) and T1 (in-process MLflow evaluation), with T2 against deployed `/mcp` planned. Status and backlog for each are in [Delivery Tracks](#delivery-tracks).

---

## 3. Phased Delivery Roadmap

The roadmap is structured into sequential phases. Each phase translates directly into an individual `/plan-wave` and `/wave-orchestration` plan.

Technical integration details, source constraints, and implementation breadcrumbs for NASS, Census TIGERweb, and SDA interpretations are maintained in `planning/RESEARCH_PUBLIC_APIS_AND_INTERPRETATIONS.md`.

```mermaid
flowchart TD
    P0[Phase 0: Technical Foundation] --> P1[Phase 1: Domain & Governance Model]
    P1 --> P2[Phase 2: Polygon AOI Screening]
    P2 --> P3[Phase 3: Multi-County Corridor Analysis]
    P3 --> P4[Phase 4: Preliminary LE-SA Engine]
    P4 --> P5[Phase 5: Alternatives & Form Generation]
    P5 --> P6[Phase 6: Case Archival & CPA-2 Reporting]
    P6 --> P7[Phase 7: Hardening, Evaluation & Demo]
    P7 --> P8[Phase 8: Spatial Visualization & Interactive Client Demo]
    P8 --> PROD[(Post-Hackathon: Controlled Production Authorization)]

    style P0 fill:#d4edda,stroke:#28a745
    style P1 fill:#d1ecf1,stroke:#17a2b8
    style P2 fill:#d1ecf1,stroke:#17a2b8
    style P3 fill:#d1ecf1,stroke:#17a2b8
    style P4 fill:#d1ecf1,stroke:#17a2b8
    style P5 fill:#d1ecf1,stroke:#17a2b8
    style P6 fill:#d1ecf1,stroke:#17a2b8
    style P7 fill:#d1ecf1,stroke:#17a2b8
    style P8 fill:#d1ecf1,stroke:#17a2b8
    style PROD fill:#fff3cd,stroke:#ffc107
```

---

### Phase 0: Technical Foundation Baseline (Complete)

**Goal**: Deliver a stable FastMCP server querying USDA SDA by point coordinates and `mukey`.

**Completed in Orchestration 1**:
- Package setup with `uv`, `fastmcp`, `httpx`, and `pydantic`.
- Point and `mukey` lookup tools (`get_farmland_classification_by_point`, `get_farmland_classification_by_mukey`).
- Scope explanation tool and resource (`explain_fppa_screening_scope`, `fppa://regulatory-notice`).
- Fixed query templates and input validation in `SDAClient`.
- Unit tests with mocked HTTP responses and opt-in live SDA tests.

---

### Phase 1: Domain, Governance & Case State Model (Complete)

**Goal**: Define the legal, data, and lifecycle state models before adding spatial and calculation features.

**Scope & Deliverables**:
1. **Domain Data Models**: Define Pydantic models for FppaCase, FppaRequest, AgencyProfile, ImpactArea, ExemptionClaim, CalculationRun, and DecisionRecord.
2. **Value Authority States**: Tag every data value with states: machine_estimate, analyst_proposed, agency_approved, or nrcs_official.
3. **Workflow State Machine**: Implement valid state transitions (received, ready_for_analysis, analysis_complete, pending_nrcs_review, provisionally_complete, closed).
4. **Official Source Registry**: Add versioned registry of regulations, official form editions, and regional scoring configurations.
5. **Security & Privacy Baseline**: Strip sensitive personal details from request payloads. Enforce public-only data handling.
6. **Public Data Integration Records**: Define UrbanExemptionRecord, CountyAgProfile, and SoilInterpretationRecord models with source, retrieval time, method version, and configuration provenance.
7. **Integration Configuration**: Define validated configuration for the NASS county agricultural profile, Census TIGERweb urban-area screening, and SDA soil interpretations/NCCPI.

**Exit Criteria**:
- Models validate all workflow transitions.
- Automated code cannot set nrcs_official or agency_approved states.
- Tests verify invalid state transitions are blocked.
- Public-data records reject missing provenance, and integration configuration fails clearly when required settings are absent or invalid.

---

### Phase 2: Polygon AOI Screening & Farmland Analysis (Complete)

**Goal**: Enable polygon Area of Interest (AOI) intake and spatial soil intersection.

**Scope & Deliverables**:
1. **Geometry Ingestion**: Add tool analyze_farmland_by_polygon accepting GeoJSON Polygon and MultiPolygon.
2. **Spatial Validation**: Check coordinate bounds, vertex count, ring closure, and self-intersections.
3. **Soil Polygon Extraction**: Query intersecting SSURGO map units via SDA spatial endpoints.
4. **Local Acreage Calculation**: Project geometries to local equal-area CRS and calculate acreage per soil unit.
5. **Farmland Breakdown**: Group results by prime, unique, statewide/local importance, not-prime, and unmapped soils.
6. **Artifact Output**: Produce structured summary JSON, CSV map-unit table, and execution manifest.
7. **Urban-Area Pre-Screen**: Overlay AOIs with the configured Census TIGERweb urban-area source and record potentially exempt acreage before soil analysis, without issuing a legal exemption determination.
8. **Soil Interpretation Evidence**: Retrieve component-weighted SDA soil interpretations, including configured NCCPI measures, with source and method provenance.

**Exit Criteria**:
- 50 test AOIs match reviewed test fixtures within 0.1% acreage tolerance.
- Conditional prime classifications are reported accurately without silent conversions.
- Response payloads include full geometry hashes and query metadata.
- Reviewed urban-area fixtures produce the expected preliminary screening flags and preserve non-exempt acreage for soil analysis.
- SDA interpretation and NCCPI results match verified offline benchmark fixtures.

---

### Phase 3: Multi-County Corridor Analysis & Partitioning Engine (CPA-106 Rules) (Complete)

**Goal**: Support linear infrastructure projects (e.g., utility lines, pipelines, transportation rights-of-way) spanning one or multiple counties with geodesic precision and true multi-county segment reconciliation.

**Scope & Deliverables** (referencing `planning/RESEARCH_ARCGIS_TOOLBOX_CROSSWALK.md`):
1. **Plain-Language Corridor Centerline Ingestion & Automated Buffering**:
   - Ingest linear corridor alignments as GeoJSON `LineString`, `MultiLineString`, or WKT centerlines alongside user-specified buffer widths (`buffer_distance` with explicit units: `feet`, `meters`, `miles`).
   - Automate geodesic buffering in equal-area projection space (e.g., NSIDC EASE-Grid 2.0 Global / EPSG:6933 and local equal-area CRS) to generate direct right-of-way conversion polygons.
2. **Impact Area Separation (Direct vs. Indirect vs. Alternatives)**:
   - Track direct corridor conversion (buffered centerline) and indirect impact areas (e.g., construction staging, access roads) as distinct geometries.
   - Automatically erase indirect impact polygons against direct corridor polygons to prevent double-counting of converted farmland.
   - Support up to three named alternative corridor alignments (Corridor Alternatives B, C, and D) matching the Form NRCS-CPA-106 specification.
3. **True Multi-County Segment Partitioning & Sum Reconciliation Engine**:
   - **Overcome Single-County Desktop Limitations**: Unlike desktop GIS tools that collapse multi-county corridors into the single largest county by area, dynamically intersect corridor geometries with Census TIGERweb county boundaries.
   - Partition the corridor into discrete county segments ($S_1, S_2, \dots, S_k$).
   - Process each county segment independently against USDA SDA for soil map unit intersections and USDA NASS QuickStats for county-specific agricultural baselines.
   - Calculate composite acreage-weighted relative Land Evaluation ratings ($RR_{\text{composite}} = \sum (RR_{\text{county\_k}} \times \text{Area}_k / \text{Total Area})$).
   - Enforce rigorous sum reconciliation ensuring segment direct, indirect, prime, and converted acreages sum exactly to total corridor project dimensions within 0.1% tolerance.
4. **Corridor Site Assessment Rules Engine (7 CFR § 658.5(c))**:
   - Implement statutory CPA-106 Site Assessment rules:
     - Criterion 5 (Severance of farm infrastructure) and Criterion 6 (Agricultural support services) are **zeroed out** (0 points).
     - Criterion 8 (Off-farm investments) and Criterion 11 (Alternative corridor routes) are adjusted from 15 to **25 points each** (maintaining the 160-point SA maximum).
5. **Urban Corridor Segmentation**:
   - Overlay corridor segments with Census TIGERweb 2020 Urban Area boundaries to categorize non-urban rural analysis segments vs. potentially exempt urban segments under 7 CFR § 658.2(a) while preserving complete spatial audit trails.
6. **County Agricultural Baselines**:
   - Query live USDA NASS QuickStats REST endpoints for each intersected county to attach land in farms, cropland, and average farm size with retrieval provenance.

**Exit Criteria**:
- Multi-county test corridors split cleanly across county and soil survey boundaries without geographic gaps or overlaps.
- Calculations strictly adhere to 7 CFR § 658.5(c) corridor scoring rules rather than AD-1006 parcel rules.
- Direct, indirect, prime, and converted acreages across multi-county segments reconcile to the full corridor acreage within 0.1% tolerance.
- Every intersected county receives an independent NASS agricultural baseline or explicit unavailable-data status with full provenance.
- System gracefully handles multi-county corridors traversing 5+ counties and multi-state boundaries.

---

### Phase 4: Preliminary Land Evaluation & Site Assessment Workbench (core evidence delivered; automated agricultural-adjacency evidence remains deferred)

**Goal**: Calculate reproducible candidate Land Evaluation (LE) and Site Assessment (SA) estimates integrating state productivity ratings, relative county baselines, and objective physical measurements.

**Delivered**: Plans 17-27 (historical LE scoring, SDV routing, unified LESA, state productivity indexes, and related remediation), Plans 31 and 32 (review remediation), Plan 45 (validated Site Assessment inputs, metadata-driven productivity aggregation, and evaluation evidence), Plan 57 (always-on NCCPI baseline), and Plan 58 (shared coverage status vocabularies); see `planning/EXECUTION_PLAN_N.md`, `planning/EXECUTION_PLAN_45.md`, [ADR 0014](../docs/decisions/0014-registry-validated-sdv-metadata-contract.md), and [ADR 0019](../docs/decisions/0019-shared-coverage-vocabularies.md). Plan 26 is historical context; its earlier single-table/national-index assumptions do not describe the current routing contract.

**Criterion 2 status**: Analysts may supply Criterion 2 points with a rationale; registry-scored percentage inputs also require source provenance. The server does not automatically derive Criterion 2 scores from CDL. CDL results remain separate mapped land-cover context, and TIGERweb non-urban screening, SSURGO farmland classifications, and soil productivity ratings do not establish current agricultural use.

**Remaining**: Automated agricultural-adjacency evidence and scoring are not implemented. Any future method must define and validate appropriate evidence before the server derives Criterion 2 points automatically. When no analyst-proposed input or approved evidence is supplied, the criterion remains unavailable rather than being inferred from CDL.

**Remaining**: Formal NRCS review, signed forms, and verified current
agricultural-land-use determinations remain outside this preliminary service.
Criterion 7 farm-size comparison is available only from supplied or retrieved
county baselines and remains preliminary. Phase 8 M3-M5 map deliverables are
complete; the remaining map work is listed in
[Phase 8](#phase-8-spatial-visualization--interactive-client-demo) and
[Track A](#track-a-agent-app).

**Scope & Deliverables** (referencing `planning/RESEARCH_ARCGIS_TOOLBOX_CROSSWALK.md`):
1. **Relative Land Evaluation (LE) Normalization & Scoring (0–100 Scale)**:
   - Calculate normalized relative ratings for each soil map unit $i$ by dividing its productivity rating by the county maximum baseline:
     $$RR_i = \frac{\text{Rating}_i}{\text{Max Rating}_{\text{county}}}$$
   - Calculate the area-weighted relative rating across the AOI:
     $$RR_{\text{AOI}} = \sum_{i=1}^{n} \left( RR_i \times \frac{A_i}{A_{\text{total}}} \right)$$
     $$\text{Candidate LE Score} = \text{round}(RR_{\text{AOI}} \times 100)$$
   - Calculate the county farmland comparison percentile (% of county qualifying farmland with relative rating $\ge RR_{\text{AOI}}$):
     $$\text{Percent Higher} = \left( \frac{A_{\text{qualifying}}}{A_{\text{county\_farmland}}} \right) \times 100$$
   - **Evaluation Rating Null Screening**: Explicitly detect and filter unrated or null values (`[99, 999, None, '']`) from county maximum and weighting calculations, recording explicit data notices rather than skewing averages.
2. **Metadata-Driven Rating & Property Query Engine (Soil Data Viewer Routing)**:
   - Support validated, registry-driven Soil Data Viewer (`sdvattribute`) routing across USDA SDA source tables (`cointerp`, `component`, `chorizon`, `cocropyld`) based on reviewed metadata rather than a single fixed source table or national-index assumption.
   - Support standard national rating schedules (NCCPI v3 / `National Commodity Crop Productivity Index`) and state-specific productivity indexes:
     - Iowa Corn Suitability Rating 2 (CSR2).
     - Minnesota Crop Productivity Index (CPI).
     - California Revised Storie Index.
     - State-approved local LE schedules with user-supplied or SDA-retrieved county maximum rating overrides (`max_county_rating_override`).
3. **Objective Site Assessment Physical Measurements (0–160 Scale)**:
   - Automate objective physical measurements using Census TIGERweb and spatial algorithms:
     - Criterion 2: Perimeter agricultural adjacency. Analyst-proposed points may be supplied with a rationale; the server does not automatically score this criterion from CDL land-cover context.
     - Criterion 7: Farm size comparison ratio against NASS county average farm size.
4. **Explicit Human-Judgment Handling for Subjective Criteria (Part VI)**:
   - Treat subjective criteria (Part VI items) as explicit input slots with mandatory user rationale fields. Never fabricate subjective scores.
   - Enforce regulatory parameter bounds (0–15 or 0–25 points depending on criterion and project type).
5. **Combined Scoring & Mandatory Alternatives Threshold (7 CFR § 658.4(c)(2))**:
   - Sum preliminary LE (0–100) and SA (0–160) scores to compute preliminary Total LESA Score (0–260 max).
   - Statutorily flag projects where $\text{Total LESA Score} \ge 160$ points, triggering mandatory consideration of alternative sites or design modifications.
6. **Live NASS QuickStats Baseline Integration**:
   - Query live NASS QuickStats REST API (`/api_GET/`) by State and County FIPS to retrieve authoritative Census of Agriculture baselines:
     - Total land in farms (acres).
     - Cropland harvested / farmable acres.
     - Average farm size (acres).
     - Total irrigated acres.

**Exit Criteria**:
- Relative LE scoring, county maximum normalization, and comparison percentile calculations match verified benchmark fixtures within 0.01 precision.
- Null and unrated soil map units are cleanly caught, reported in data caveats, and excluded from mathematical skew.
- Dynamic SDV attribute routing retrieves valid state-specific productivity ratings (CSR2, CPI, Storie) from SDA without hardcoded table schema assumptions.
- Site Assessment input handling preserves explicit unavailable states and analyst-proposed Criterion 2 rationales; automated agricultural-adjacency scoring remains deferred.
- Projects scoring $\ge 160$ points automatically receive mandatory alternatives flags in response payloads.

---

### Phase 5: Project Alternatives & Draft Form Generation (caller-mapped draft-PDF capability delivered; broader workflow planned)

**Goal**: Expand project-alternative workflows beyond the current corridor comparison, provide review-only caller-mapped draft Form AD-1006 and Form NRCS-CPA-106 preparation, and progress toward approved standard templates and draft FPPA clearance letters.

**Status**: `analyze_corridor_fppa` accepts user-supplied corridor alternatives and returns comparative screening results. Plan 61 delivers `populate_draft_form` with a typed caller-supplied PDF template, a versioned caller mapping record, and required `inputs_confirmed` caller attestation. It leaves unavailable mapped values blank, rejects unsupported/protected fields, and returns a watermarked PDF as an embedded resource with metadata-only structured output. Agent policy requires an actual supplied template and mapping, explicit confirmation, and honest missing-field language; it does not add chat upload/download support. Local stdio and Streamable HTTP tests cover artifact delivery, size limits, and absence of server-side artifact retention. This remains a review-only capability, not standard-form ingestion or official form completion. Approved standard templates, chat/workbench file flows, broader site/project alternatives, clearance letters, and evidence packages remain roadmap work; deployed acceptance remains external.

**Scope & Deliverables** (referencing `planning/RESEARCH_ARCGIS_TOOLBOX_CROSSWALK.md`):
1. **Expanded Multi-Alternative Design Slot Mapping**:
   - Extend beyond current corridor comparisons to support broader site/project cases with up to 3 named alternatives (Site/Corridor Alternatives B, C, and D) across soil types, farmland classes, converted acreages, relative LE values, and preliminary SA scores.
   - Maintain decision-support neutrality: report comparable metrics without endorsing or selecting a preferred alternative.
2. **Standard Document Templating & Tag Substitution Engine**:
   - Delivered limited first step in Plan 61: `populate_draft_form` accepts a typed caller-provided AcroForm PDF and versioned mapping record; it does not fetch or bundle agency forms, discover canonical tags, or populate values directly from screening tool runs.
   - Build on that seam with approved standard form templates and stable canonical tags, mapping them to the existing semantic fields without duplicating document logic in each screening tool. Define template revision, field-map ownership, input provenance, and behavior for unsupported or changed fields.
   - Ingest and populate standard NRCS document templates matching state office practices (`FormDocument` tag-matching schema):
     - **Administrative & Project Metadata**: `{Project Name}`, `{Agency}`, `{Type of Project}`, `{County}`, `{State}`, `{Date Received}`, `{Date of Evaluation}`, `{Reviewer}`.
     - **County Agricultural Baselines**: `{Acres Irrigated}`, `{Average Farm Size}`, `{County Major Crops}`, `{Farmable Acres}`, `{Farmable Acres Percent}`, `{County Prime Farmland Acres}`, `{County Prime Farmland Percent}`.
     - **Direct & Converted Acreage**: `{Direct Contains Prime Farmland}`, `{Total Prime Farmland}`, `{Total Important Farmland}`, `{Total Converted Farmland Percent}`.
     - **Multi-Alternative Comparative Slots**: `{Alternative B/C/D Prime Farmland}`, `{Alternative B/C/D Important Farmland}`, `{Alternative B/C/D Percent Farmland to be Converted}`, `{Alternative B/C/D Relative Rating Value}`, `{Alternative B/C/D Percent Farmland with Same or Higher Relative Value}`.
     - **Land Evaluation Metrics**: `{Direct Relative Rating Value}`, `{Direct Percent Farmland with Same or Higher Relative Value}`.
3. **Draft FPPA Clearance and Exemption Letters (non-official)**:
   - Generate standard-format, watermarked draft letters from supplied screening evidence; do not independently determine exemption eligibility:
     - Inject recipient details: `{Requester Name}`, `{Requester Company}`, `{Requester Street}`, `{Requester City}`, `{Requester State}`, `{Requester Zip}`.
     - Inject standardized regulatory exemption statements (`{Letter Statement}`):
       - **Existing Urban Land / Urbanized Area**: Exemption under 7 CFR § 658.2(a) based on Census TIGERweb urban area screening.
       - **Prior Construction / Committed to Urban Development**: Exemption for lands already committed to non-agricultural uses.
       - **No Farmland Subject to FPPA**: When all intersected soils are classified as "Not prime farmland".
       - **Minimal Surface Disturbance**: Exemption for linear subsurface installations or existing rights-of-way that do not irreversibly convert agricultural soils.
4. **Exportable Evidence Packages & Non-Binding Watermarking**:
   - Delivered limited first step in Plan 61: return a watermarked embedded PDF resource and metadata for a caller-supplied template; no standard template registry, saved calculation provenance, or multi-file package is produced.
   - Emit comprehensive JSON bundles, summary CSV tables, and render watermarked draft `.docx`/`.pdf` documents labeled *"PRELIMINARY SCREENING - NOT AN OFFICIAL NRCS DETERMINATION"*.
   - Include missing-information lists highlighting required human inputs for incomplete Part VI criteria.

**Exit Criteria**:
- Current draft-PDF capability (G77-G81, G84-G85; Plan 61): both form types accept a typed caller-supplied unsigned AcroForm template and versioned mapping record with caller attestation; matching preliminary LESA values are populated, unavailable values remain blank, protected fields are not filled, and each output is watermarked and returned as an embedded PDF resource with metadata-only structured output. Offline contract/prompt-policy tests and local stdio/Streamable HTTP size, response, and retention checks cover the delivered behavior. The caller attestation is not independently verified; this does not deliver standard templates, chat/workbench file UI, an evidence package, or deployed G88 acceptance.
- Draft AD-1006 (parcels) and CPA-106 (corridors) documents render all template tags cleanly without unreplaced placeholders.
- Broader site/project alternative comparison tables correctly populate Slots B, C, and D from saved calculation runs; corridor-alternative comparisons remain available through `analyze_corridor_fppa`.
- Clearance letter generator produces legally cited exemption statements for all supported statutory exemption categories.
- Every generated document contains non-official preliminary watermarks and human authority boundary disclaimers.

---

### Phase 6: Case Archival & CPA-2 Annual Reporting (planned; not implemented)

**Goal**: Maintain an immutable local SQLite case record and aggregate annual reporting statistics across all 22 Federal action agencies into Form NRCS-CPA-2 workbooks.

**Status**: The current server does not provide case archival or CPA-2 workbook generation.

**Scope & Deliverables** (referencing `planning/RESEARCH_ARCGIS_TOOLBOX_CROSSWALK.md`):
1. **ACID-Compliant SQLite Case & Audit Database**:
   - Maintain structured local tables capturing complete case lifecycle records:
     - `cases`: `case_uuid`, `project_name`, `submitting_agency`, `project_type`, `evaluation_type` (`site` vs `corridor`), `status`, `received_date`, `evaluated_date`, `is_exempt`, `exemption_reason`.
     - `geometries`: `geometry_id`, `case_uuid`, `geometry_type` (`direct`, `indirect`, `alt_b`, `alt_c`, `alt_d`), `geometry_wkt`, `geometry_sha256`, `acreage_total`.
     - `cpa2_metrics`: Persistent record of all 19 standard CPA-2 indicators ($A$ through $H$) per project.
     - `audit_events`: Timestamped history of actor roles, workflow state changes, and calculation runs.
2. **19 CPA-2 Statutory Indicator Tracking**:
   - Track every indicator required for the national annual Farmland Protection Policy Act report:
     - $A$: Number of project proposals received.
     - $B$: Total proposed project acres.
     - $C$: Farmland acres evaluated (Prime, Unique, Statewide, Local).
     - $D$: Farmland acres to be converted.
     - $E$: Acreage of prime & unique farmland to be converted.
     - $F$: Acreage of statewide & local important farmland to be converted.
     - $G$: Alternatives considered (acreage reduction or site modification).
     - $H$: Project outcomes and determinations.
3. **22 Standard Federal Action Agency Aggregation**:
   - Support automated classification across the 22 canonical Federal action agencies (e.g., USDA Rural Development, HUD, DOT/FHWA, DOE, DOD/Army Corps of Engineers, FEMA, EPA, DOI/BLM).
4. **Automated Form NRCS-CPA-2 Excel Workbook Generation**:
   - Generate multi-agency fiscal year summary workbooks (`Annual_Report_Template.xlsx` equivalent) aggregating all cases evaluated between October 1 and September 30.
5. **Bidirectional Drill-Down Traceability**:
   - Enable instant verification from any cell in the CPA-2 Excel rollup back to the underlying case UUIDs, spatial geometry hashes, and source SDA/NASS query manifests.

**Exit Criteria**:
- Multi-case synthetic evaluation suite generates exact mathematical totals matching CPA-2 reporting guidelines across all 19 indicators.
- Annual report aggregates accurately across all 22 Federal agencies with zero dropped cases.
- Every metric in the generated Excel report links directly to immutable SQLite case IDs and audit logs.

---

### Phase 7: Hardening, Evaluation Corpus & Hackathon Submission

**Goal**: Verify reliability, compile the gold-set evaluation package, and assemble final hackathon materials.

**Status**: Offline contract tests and T0/T1 evaluation infrastructure are available; the exit criteria below describe the broader phase goal, not completed release evidence. See [Track E](#track-e-evaluation) for current evaluation status and limitations.

**Scope & Deliverables**:
1. **Gold-Set Evaluation Suite**: Run 50+ end-to-end test cases covering point, parcel, corridor, multi-county, and error scenarios.
2. **Adversarial Safety Suite**: Verify the assistant rejects requests to sign forms, issue official rulings, or bypass human review.
3. **Performance Benchmarking**: Measure p50/p95 latency and memory usage across all tool types.
4. **Documentation & Packaging**: Synchronize README.md, manifest.yaml, server.json, and quickstart guides.
5. **Presentation Materials**: Prepare 5-7 minute demo script, slides, and fallback video recording.
6. **Offline Public-Data Corpus**: Add recorded NASS, TIGERweb, and SDA interpretation/NCCPI fixtures covering success, unavailable-data, malformed-response, and partial-upstream-failure scenarios.
7. **Test Marker Refactoring**: Refactor pytest test markers to introduce a unified `live_network` marker for all external network tests (USDA SDA, Census TIGERweb, etc.). *(Implemented)*
8. **SDA Maintenance-Page Handling**: `SDAClient` raises `SDAServiceUnavailableError` (`src/fpac_soil_mcp/sda_client.py`) when SDA returns its maintenance page. *(Implemented)*

**Exit Criteria**:
- 100% pass rate on unit, integration, and offline evaluation tests.
- 0 unhandled exceptions across all gold-set scenarios.
- All public metadata and tool signatures match runtime capabilities.
- Parcel, corridor, LE-SA, and review-package gold-set cases run without live public APIs and reproduce expected provenance-bearing evidence.

---

### Phase 8: Spatial Visualization & Interactive Client Demo

**Goal**: Deliver a structured, machine-readable MCP visualization contract and an interactive map client (the agent-app map, [Track A](#track-a-agent-app)) enabling bi-directional map interaction, geometry staging, layer rendering, and resilient live/offline presentation.

**Status (2026-11-20):** The server map contract (schema 2.0) and the agent-app map experience have shipped across Plans 44, 51, 54-56, and 59 (see [ADR 0017](../docs/decisions/0017-server-map-result-contract.md)). Spatial tools return layer descriptors in the response body and display GeoJSON in result `_meta`; the agent app renders tool results, supports AOI and corridor workflows, and provides fixed context overlays including CDL context and NAIP imagery. CDL is display/context only and does not automatically score Site Assessment Criterion 2. Remaining Phase 8 items:
- The full section 4 envelope (`analysis_id`, `status`, `summary`, `metrics`, `provenance`, `privacy` as top-level objects; ADR 0017 maps what exists today).
- Offline fixture mode (`demo_testbeds.gpkg`, `data_mode: "fixture"` banners) and the two benchmark testbeds.
- Multiple or labelled AOIs; corridor drawing and direct corridor screening are delivered.
- The 0.1% map-to-table tolerance exit check as an automated test.
- Track A M6 (more formats, including WKT input) and M7 (hardening).

**Scope & Deliverables** (referencing `planning/SPATIAL_VISUALIZATION_STRATEGY.md`):
1. **Structured MCP Visualization Response Envelope & Layer Contract**:
   - Standardize a versioned JSON output envelope across spatial tools. This is broader than the current ADR 0017 map contract (schema 2.0); assign the full envelope its own version.
     - `analysis_id`, `analysis_type`, `status`, `data_mode` (`live | cached | fixture`), and a `source_status` breakdown.
     - `authority` metadata (`machine_estimate`, `analyst_proposed`, `agency_approved`, `nrcs_official`).
     - `map` block containing `display_crs` (EPSG:4326), bounding box, and typed `layers` descriptors (`farmland_classes`, `urban_context`, `county_segments`, `corridor_buffers`).
     - Layer metadata including stable category codes, display legends, color ramps, and bounded GeoJSON FeatureCollections (or MCP Resource URIs for large payloads).
     - Full provenance records (query timestamps, calculation CRS `EPSG:6933`, rule versions, and upstream service vintages).
     - Privacy and Section 1619 redaction states.
   - Track A M3 is delivered; M4 consumes the server map contract. The current schema places layer descriptors in the response body and display GeoJSON in result `_meta` (see [ADR 0017](../docs/decisions/0017-server-map-result-contract.md)).
2. **Interactive Map Client** (delivered through [Track A](#track-a-agent-app) map phases M2 and M4):
   - Marimo + ipyleaflet demo (`demos/hackathon_demo.py`): superseded for now by the agent-app map ([Plan 37](EXECUTION_PLAN_37.md) D2, 2026-10-24); not built.
   - **Bi-Modal Geometry Ingestion**: Support drawing AOI polygons and multi-alternative corridor centerlines directly on the interactive map, alongside chat/form parameter inputs (buffer distance, unit selection, route naming).
   - **Explicit Dispatch Control**: Provide an explicit *"Run Preliminary Screening"* / *"Evaluate Corridor Alternatives"* trigger button to stage geometries before executing MCP tool calls (preventing accidental queries during drawing).
   - **Accessible Results Visualization**: Render thematic farmland choropleths, Census urban contextual boundaries, and corridor impact buffers alongside an accessible tabular equivalent displaying direct/indirect acreages, farmland breakdowns, and objective comparative metrics.
3. **Resilient Hybrid Execution & Pre-packaged Benchmark Testbeds**:
   - Connect to USDA SDA and Census TIGERweb; use NASS QuickStats when enabled and configured with an API key.
   - Implement explicit (non-silent) fallback to local GeoPackage / DuckDB Spatial snapshots (`src/fpac_soil_mcp/data/fixtures/demo_testbeds.gpkg`) with prominent UI data-mode banners when network connectivity is constrained.
   - Pre-package two benchmark demonstration scenarios:
     - **Testbed 1 (Agricultural Core - Boone/Story County, IA)**: High Prime Farmland parcel screening, urban fringe exclusion check, and CSR2 productivity integration.
     - **Testbed 2 (Linear Corridor Alternative Routing)**: Direct cross-country route through prime agricultural soils vs. co-located route along an existing highway right-of-way, showcasing 7 CFR § 658.5(c) corridor scoring and multi-county partitioning.
4. **Demonstration Symbology & Accessibility Standard**:
   - Implement multi-modal styling (color + secondary label/hatching) for Prime Farmland (`#2E7D32`, `[P]`), Statewide Importance (`#F9A825`, `[S]`), Unique (`#6A1B9A`, `[U]`), Local (`#0288D1`, `[L]`), and Not Prime (`#9E9E9E`, `[NP]`).
   - Distinguish non-prime farmland from urban areas and unmapped soils.
   - Maintain clear non-presumptive language: identify lowest modeled impact without asserting official regulatory approval or compliance.

**Exit Criteria**:
- MCP spatial tools return schema-validated visualization envelopes consumed cleanly by both headless LLM callers and map clients.
- The interactive client meets the Track A map exit criteria for M2 (a user draws or uploads an AOI and receives a screening result; per [ADR 0016](../docs/decisions/0016-out-of-band-aoi-screening-handoff.md) the AOI is chat session context, its reference and summary reach the model and its geometry may appear in traces, not in the prompt text) and M4 (results render from the server `map` envelope with legends and table views).
- Map layers render styled farmland categories and buffer footprints matching server-calculated acreages and table values within 0.1% tolerance.
- Offline demonstration mode runs seamlessly against `demo_testbeds.gpkg` with explicit `"data_mode": "fixture"` provenance banners.
- All visualization outputs display preliminary screening notices and explicit authority levels.

---

### Post-Hackathon: Controlled Production Authorization

**Goal**: Transition prototype to production operations under agency authority.

**Requirements**:
- Formal Agency Authority to Operate (ATO) and security compliance.
- User authentication and role-based access control.
- Integration with official agency case management databases.
- Section 508 accessibility compliance audit.
- Centralized logging, monitoring, and incident response runbooks.

---

## Delivery Tracks

Tracks run alongside the server phases and depend on the server's public MCP surface, not on a particular phase. Each track backlog item becomes one plan-wave orchestration. Status lines state only what has shipped; Backlog and Open decisions lines are proposed or open.

### Track D: Deployment

- **Goal:** Run the MCP server and its clients as Databricks Apps with reproducible locks and least-privilege grants.
- **Status:** The `mcp-fpac-soil` Databricks App serves Streamable HTTP on `/mcp`, plus `/health` and `/meta`. The root server itself does not configure authentication; deployment access controls are provided by the hosting platform.
- **Delivered:** Databricks App deployment (`app.yaml`); [ADR 0013](../docs/decisions/0013-pin-pypi-default-index-in-every-uv-project.md) (PyPI default index in every uv project).
- **Backlog:**
  - Proposed: record the agent-app live-check evidence; the 35.5.1 table in [STATE_35.md](STATE_35.md) is empty.
  - Proposed: decide stateless versus stateful Streamable HTTP ("Missing session ID" risk).
  - Proposed: register the server as a Unity Gateway MCP service.
  - Proposed: add a uv Dependabot entry.
  - Proposed: verify deployed MCP transport request/response size limits and latency for the 10 MiB template cap and base64 PDF output before enabling form upload/download in clients; document data handling and retention for templates and generated files.
- **Exit criteria:** `/health` is healthy after each `main` deploy; every client service principal has a documented `CAN_USE` grant on `mcp-fpac-soil`.
- **Open decisions:** stateless Streamable HTTP; Unity Gateway MCP service registration.
- **Source:** [Tracks research, 4.1](RESEARCH_EVAL_AGENT_WORKBENCH_TRACKS.md#41-track-d-deployment--platform).

### Track E: Evaluation

- **Goal:** Measure MCP contract stability, agent tool routing, answer correctness, and preliminary-screening compliance across complementary tiers.
- **Status:** T0 in-memory contract tests (`eval/contract/`) and T1 in-process MLflow evaluation (`eval/databricks/`) have shipped; the Pi harness has recorded local full-suite runs and selected reruns. The shared corpus v1.1.0 contains 42 cases, including six model-assisted Site Assessment cases and 14 adversarial cases. Evaluation records cover earlier 38-case full-suite runs and a controlled five-case prompt comparison. Orchestration 46 added cross-surface prompt-policy assertions, adversarial cases and deterministic safety/reliability scorers, and hardened MCP/map contracts. Its Wave 4 benchmark validates fixture scheduling in manifest-only dry-run mode; service performance remains a separate measurement.
- **Delivered:** Plans 28-30 (Pi capture and fixes); Plans 33 and 34 (`eval/common`, T0, T1); Plan 36 (deterministic workbench cases); Orchestration 46 (policy, adversarial evaluation, MCP/map safety, and Criterion 2 benchmark setup/evidence; see [execution plan](EXECUTION_PLAN_46.md), [state](STATE_46.md), and [46.4.2 evidence](evidence/46.4.2-performance.md)).
- **Backlog:**
  - Proposed: move the T1 model client to model gateway.
  - Planned: a [full-suite with/without-MCP comparison](../docs/evaluation.md#future-evaluation), with matched settings and explicit case/metric eligibility.
  - Deferred: run the T2 case corpus against deployed `mcp-fpac-soil` `/mcp`, reusing T1 ground truth and scorers where they are transport-independent. The Plan 49 authenticated smoke client and notebook (a separate access check, not corpus evaluation) are built but their live acceptance is deferred to a post-hackathon USDA deployment with a provisioned service principal (D14; [state](STATE_49.md)).
  - Proposed: expand ground truth with domain-owner sign-off.
  - Proposed: a committed docs consistency checker ([Plan 37](EXECUTION_PLAN_37.md) D9).
  - Deferred: define whether and how CDL can support automatic Criterion 2 scoring. Criterion 2 points can be supplied as analyst-proposed inputs with a rationale; the server does not derive them automatically from CDL.
  - Proposed: add shared evaluation-corpus cases for draft-form calls, both form types, unavailable and incomplete values, protected/unsupported templates, watermark preservation, and agent claims that distinguish a review draft from an official form.
- **Exit criteria:** T0 contract tests and the deterministic workbench suite gate CI; T1 runs record non-null MLflow scores for every ground-truth case; T2 reproduces the applicable T1 cases through deployed `/mcp` and records transport-specific deviations.
- **Open decisions:** T2 authentication is reopened (D14): the Databricks Apps proxy rejects the notebook-runtime token, so the D13 run-as path needs an OAuth M2M token for a dedicated service principal, which means a stored OAuth secret. An agent-app evaluation against `/invocations` belongs to Track A and is not T2.
- **Source:** [Tracks research, 4.2](RESEARCH_EVAL_AGENT_WORKBENCH_TRACKS.md#42-track-e-evaluation).
- **Evaluation records:** The [evaluation guide](../docs/evaluation.md#recorded-evaluation-evidence) summarizes full-suite results and the November 20 v1/v2 example with run-specific provenance.

### Track A: Agent App

- **Goal:** Give USDA staff a chat interface in Databricks that answers only from MCP tool output and keeps the preliminary-screening boundary ([ADR 0003](../docs/decisions/0003-preliminary-screening-authority-boundary.md)).
- **Status:** `apps/agent-fpac-soil-openai-sdk/` is a separate MCP client project that calls deployed `/mcp`, with its model routed through model gateway. The vendored chat UI supports polygon AOIs and a separate corridor workflow, map-based and chat-based screening, tool-result maps, and fixed context overlays. The AOI and corridor are ephemeral per-chat contexts ([ADR 0016](../docs/decisions/0016-out-of-band-aoi-screening-handoff.md)). The draft-form MCP tool is available on the server surface, but the chat UI has no form-specific template/mapping workflow and renders generic tool output as JSON rather than a downloadable PDF. Plan 61 adds agent policy requiring an actual caller-supplied typed template and versioned mapping, explicit confirmation, truthful missing-field language, and no fabricated or base64-paste calls; it does not add upload/download UI. CDL summaries and overlays are context only and do not automatically score Criterion 2. Orchestration 46's benchmark was a manifest-only dry run; it did not measure deployed service performance or produce model-assisted results.
- **Delivered:** Plans 35, [40](EXECUTION_PLAN_40.md), [41](EXECUTION_PLAN_41.md), [42](EXECUTION_PLAN_42.md), [44](EXECUTION_PLAN_44.md), 51, 53-56, and 59 (map contract, Site Assessment interview, CDL context, and agent-app map workflows); [ADR 0012](../docs/decisions/0012-databricks-agent-app-as-separate-mcp-client.md) and its 2026-10-23 amendment, [ADR 0015](../docs/decisions/0015-vendored-agent-app-frontend.md), [ADR 0016](../docs/decisions/0016-out-of-band-aoi-screening-handoff.md), and [ADR 0017](../docs/decisions/0017-server-map-result-contract.md).
- **Backlog:**
  - Delivered: M0, vendor and pin the chat UI (ADR 0015).
  - Resolved: M1 AOI handoff, by ADR 0016 (a single AOI per conversation as session context, not pre-trace redaction). Multiple or labelled AOIs stay in the backlog.
  - Delivered (MVP): M2, polygon and rectangle drawing and GeoJSON paste or upload ([Plan 42](EXECUTION_PLAN_42.md)).
  - Delivered: M3, the server `map` result ([ADR 0017](../docs/decisions/0017-server-map-result-contract.md), [Plan 44](EXECUTION_PLAN_44.md)); see [Phase 8](#phase-8-spatial-visualization--interactive-client-demo) for what remains of the full envelope.
  - Delivered: M4, results on the map from the `map` result, "Show on map" on tool cards (both analyze tools and `get_soil_polygons_by_geometry`), and a click popup on result polygons with the map unit, farmland class, acres and productivity the server sent ([Plan 44](EXECUTION_PLAN_44.md) A6, A7).
  - Delivered: M5, a fixed context-overlay catalog including SSURGO WMS, TIGERweb counties and 2020 urban areas, CDL context, and NAIP imagery; map layer controls, identify popups, and "Use as AOI" for counties and urban areas under the vertex cap ([Plan 44](EXECUTION_PLAN_44.md) D5, D6; [Plan 51](EXECUTION_PLAN_51.md); [Plan 54](EXECUTION_PLAN_54.md); [trial](evidence/44.10.1-trial.md)).
  - Proposed: remaining M2 items: point geometries, multiple or labelled AOIs, and custom basemaps.
  - Proposed: WKT input for `get_soil_polygons_by_geometry` (POLY-02 passes WKT; the tool takes GeoJSON only; [44.11.3 eval](evidence/44.11.3-eval.md)), with other formats in M6.
  - Proposed: serve the AOI vertex limit from the server so the frontend uses the same value as `GEO_MAX_VERTICES` ([Plan 44 review](REVIEW_44.md) R7).
  - Proposed: map unit component summary in the result popup (drainage class, hydric rating, slope); needs a new SDA query, so not part of `include_map` ([ADR 0017](../docs/decisions/0017-server-map-result-contract.md)).
  - Proposed: richer SSURGO overlay identify outside a result (map unit name, farmland class; SDA WMS returns `mukey` and `musym` only) and app-drawn SSURGO labels (WMS labels are small at native size) ([Plan 44 review](REVIEW_44.md) R13, R14).
  - Proposed: the efficiency review ([handoff](HANDOFF_EFFICIENCY_REVIEW.md)).
  - Proposed: M6 (more formats) and M7 (hardening).
  - Proposed: opt-in chat history and stored sessions (template chat database, for example Lakebase) for users who opt in or deployments in approved secure environments, including whether the AOI is stored with the chat ([Plan 42](EXECUTION_PLAN_42.md) deferral).
  - Delivered: one AOI reference for the map screening and the chat (the map panel sends the chat's reference to the screening route; [ADR 0016](../docs/decisions/0016-out-of-band-aoi-screening-handoff.md), [42.6.1 evidence](evidence/42.6.1-trial.md)).
  - Delivered: resource-backed Site Assessment questions and scoring bands, a guided one-question-at-a-time interview, structured answer and confirmation records, and post-confirmation submission to the server's registry scoring rules ([Plan 51](EXECUTION_PLAN_51.md)). The interview is offered for site projects, not corridors.
  - Proposed: prefill Site Assessment facts from configured NASS/TIGERweb evidence and add an end-to-end multi-turn consistency evaluation ([guided LESA notes](RESEARCH_GUIDED_LESA_SITE_ASSESSMENT.md)).
  - Delivered: the system and FPPA prompts prohibit siting or alternative recommendations; compare only alternatives supplied by the user ([guided LESA notes](RESEARCH_GUIDED_LESA_SITE_ASSESSMENT.md), finding 12; [Plan 46](EXECUTION_PLAN_46.md)).
  - Delivered in Plan 61 (G81): draft-form policy requires an actual caller-supplied typed PDF and mapping record plus explicit input confirmation, and prohibits invented values or base64 pasted into chat. It does not provide the deferred G82 upload/download flow.
  - Proposed: a separate agent-app evaluation against `/invocations` (not MCP T2).
  - Proposed: per-user attribution (service principal auth does not identify the requesting user).
  - Proposed (G82): add a review-only draft-form flow that carries a user-supplied template and caller-attested project/LESA values through the MCP call, presents missing fields and the preliminary limitation, and returns the generated PDF as a downloadable artifact instead of exposing base64 JSON. Keep it separate from map-only screening and do not infer missing values or claim official completion.
- **Exit criteria:** DISC-01, POINT-01, and LESA-01 are answered in the chat UI with an fpac tool call in the trace, the server-provided `regulatory_notice` rendered, and a response within 180 s; map phases meet the M2 and M4 exit criteria in the map research, section 10.
- **Open decisions:** map research section 11 items 2 and 3: user-supplied basemap URLs in production and backend Tier 3 formats in the first release. Items 1 (owned template copy, ADR 0015) and 4 (session-only AOI, ADR 0016; opt-in history in the backlog) are decided; M3-M5 are delivered.
- **Source:** [Tracks research, 4.3](RESEARCH_EVAL_AGENT_WORKBENCH_TRACKS.md#43-track-a-agent-app); [map research, sections 10](RESEARCH_MAP_WIDGET_AGENT_APP.md#10-suggested-phasing-for-the-master-plan) and [11](RESEARCH_MAP_WIDGET_AGENT_APP.md#11-open-decisions-for-the-user).

### Track W: MCP Workbench

- **Goal:** A deterministic MCP protocol workbench for developers and admins to inspect discovery, call capabilities, and run fixed regression cases. It is not an authorization boundary and does no model-based evaluation.
- **Status:** A local Node.js workbench in `eval/fpac_soil_mcp_harness/` connects over stdio, SSE, or Streamable HTTP; it is not hosted.
- **Delivered:** Plan 36 (PR #30).
- **Backlog:**
  - Proposed: hosted Databricks App deployment (OAuth M2M, app port, bundled dataset) with an Agent tab that calls `/invocations`, after a security review.
  - Proposed: keyboard and ARIA accessibility (deferred by Plan 36).
  - Proposed: keyword-scoring parity with `eval/common/matching.py`.
  - Proposed (optional): a map tab; not a Phase 8 dependency.
  - Proposed: add a file-based draft-form test path (select or paste a caller-supplied template, inspect mappings and missing values, download the returned PDF) while retaining the workbench's developer/admin-only role.
- **Exit criteria:** `npm test` and the smoke test pass in CI; a hosted deployment, if approved, passes a security review of the command-override and auth model.
- **Open decisions:** relocate the folder if hosted; whether WKT/GeoJSON upload becomes explicitly planned code shared with the agent-app map.
- **Source:** [Tracks research, 4.4](RESEARCH_EVAL_AGENT_WORKBENCH_TRACKS.md#44-track-w-workbench).

### Planning Decisions (2026-10-24)

From [Plan 37](EXECUTION_PLAN_37.md#decision-log):

- D1: Phases 0-8 stay the server roadmap; tracks D, E, A, W run in parallel; each phase and track backlog item is one plan-wave.
- D2: The agent-app map is the Phase 8 client; Phase 8 keeps the server `map` envelope (map M3, before M4); the original demo client is superseded for now; a workbench map tab is optional.
- D3: Phase 4 is partially complete; Criterion 2 is the next server plan.
- D4: This plan links to plans and ADRs instead of restating counts, run IDs, or file lists.
- D5: The workbench is the "MCP Workbench" for developers and admins, stays in `eval/fpac_soil_mcp_harness/`, and is not an authorization boundary.
- D6: Track A commits structure only: M0, then M1 spikes, then M2-M7 scoped after M1; AOI integration is blocked until R6 passes.
- D7: No new or superseded ADRs in Plan 37; ADRs on the vendored frontend and AOI handoff are M0 and M1 exit items.
- D12: Track E backlog is T1 to model gateway and T2 against deployed `/mcp`; WKT/GeoJSON upload is an open Track W decision; SDA maintenance-page handling is recorded as delivered in Phase 7.

### Planning Decision (2026-11-12)

- D13: Track E T2 authentication uses dedicated Databricks service-principal M2M from a job/notebook run-as identity with only `CAN_USE` on `mcp-fpac-soil`. Unity Gateway registration and stateless Streamable HTTP remain separate deferred Track D decisions; deployed T2 smoke evidence is pending external provisioning and verification (Orchestration 49).

### Planning Decision (2026-11-13)

- D14: Defer Plan 49 live acceptance (49.2.1) and the T2 corpus to a post-hackathon USDA deployment. A live diagnostic showed the `mcp-fpac-soil` `/mcp` endpoint returns 401 for the Databricks notebook-runtime token regardless of app permission, so D13's run-as design does not authenticate as written. Resume requires a dedicated service principal with `CAN_USE` and an OAuth secret in a secret scope, an amendment of D13 for M2M with a stored secret, and the client fixes listed in [STATE_49](STATE_49.md).

### Planning Decision (2026-11-20)

- D15: Analysts may supply Site Assessment Criterion 2 points with a rationale; the server does not automatically derive Criterion 2 scores from CDL. CDL results remain preliminary land-cover context, and any future automated agricultural-adjacency method requires separate definition and validation.

---

## 4. Workstream Ownership

| Role | Responsibility |
|---|---|
| **Product Lead** | Scope alignment, hackathon requirements, deliverables. |
| **Domain Expert** | NRCS FPPA rules, form requirements, scoring criteria. |
| **Technical Lead** | MCP architecture, client design, spatial data pipeline. |
| **Evaluation Lead** | Gold-set test cases, benchmark suite, evaluation report. |
| **Security & Privacy Lead** | Data minimization, input validation, sandbox enforcement. |
| **Presentation Lead** | Demo script, slide deck, video recording. |
| **Track D: Deployment** | Owner: not yet assigned. |
| **Track E: Evaluation** | Owner: not yet assigned. |
| **Track A: Agent App** | Owner: not yet assigned. |
| **Track W: MCP Workbench** | Owner: not yet assigned. |

---

## 5. Definition of Done

The hackathon submission is complete when:

1. Server runs via stdio, sse, and http using standard project scripts.
2. MCP clients can execute point, parcel, corridor, and reporting workflows.
3. Geometry calculations match official soil data within 0.1% tolerance.
4. Draft AD-1006 and CPA-106 packages generate with full provenance through supported, versioned templates; the caller-mapped PDF population tool remains a preliminary review aid and does not by itself satisfy this package criterion.
5. All estimates carry clear non-official preliminary notices.
6. System rejects adversarial attempts to sign forms or bypass review gates.
7. Gold-set evaluation passes with 100% completion.
8. Submission repository includes code, docs, evaluation report, and demo assets.
9. Delivery-track work also meets the exit criteria of its track ([Delivery Tracks](#delivery-tracks)).

---

## References

- [Research: eval, agent app, and workbench tracks](RESEARCH_EVAL_AGENT_WORKBENCH_TRACKS.md)
- [Research: map widget for the agent chat app](RESEARCH_MAP_WIDGET_AGENT_APP.md)
- [Plan 37: fold delivery-track research into the master plan](EXECUTION_PLAN_37.md)

[^1]: GSA MCP Server and assistant Agent Government Hackathon guidelines (2026).
[^2]: 7 CFR Part 658 - Farmland Protection Policy Act regulations.
[^3]: USDA NRCS Soil Data Access API documentation.
[^4]: Form AD-1006 (Farmland Conversion Impact Rating) and Form NRCS-CPA-106 (Corridors).
