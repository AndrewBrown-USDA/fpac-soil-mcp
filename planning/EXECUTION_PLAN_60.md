# Plan 60: Judge-feedback reliability and evidence

## Goal and scope

Implement locally executable Team 032 judge-feedback follow-ups before any
Databricks experiment work. Preserve preliminary-only notices, source provenance,
useful partial evidence, and map display in `_meta`.

User constraints: "start with things that do not require databricks experiment";
"Accept only canonical lowercase values"; "Document risks only; defer code
changes" for coordinate privacy; "Only tool-layer reliability tests; defer
agent/scorer work". Incoming snapshot is an optional evidence upgrade.

In scope: G69, G70, safe summary publication for G73, demo/measurement protocol
for G74, G75, G76, and G57 completion reconciliation.
Out of scope: privacy code, agent/scorer fixes or diagnostics, model calls,
experiment access, official determinations, new tools, frontend changes,
deployment, pushes/PRs, and independent 210-row verification without an export.

## Decisions (2026-12-18)

- D1: all ten feedback candidates remain in the graph; G69 replaces G57.
- D2: preserve completed Plan 56 work and explicit corridor scope caveats.
- D3: invalid requests are MCP errors; upstream partial results remain typed.
- D4: public selector enum is exactly `nccpi`, `csr2`, `cpi`, `storie`.
- D5: preserve prompt v1-v3; add corrected default v4.
- D6: publish sanitized historical summary with honest verification limitations.
- D7: document trace-coordinate risk; defer redaction and agent/scorer work.
- D8: track planning artifacts, separate planning commits; sequential execution
  on `fix/judge-feedback-reliability1`; focused local implementation commits only.

## Reconnaissance and hazards

Baseline main b0d9fed: 1182 offline pytest passed, 45 deselected; Ruff check and
format check clean (835 files). Targeted reliability: 214 passed; evaluation
contracts: 166 passed. Existing asyncio/Shapely/SQLAlchemy deprecations are baseline.

Point -> polygon MCP repro: `is_error=False`, `coverage_status=error`, acres 0.
Domain validation already detects it; do not confuse upstream `error` with invalid
input. All three selector schemas are plain strings; existing internal enum is
uppercase. Plan 58 already tests outages and rating failure. Plan 59 preserves
typed map schemas and model/display separation.

Current CDL/invalid-geometry corpus inputs differ from the old submission
summary; do not redo already-corrected fixtures or rewrite historical scores.
Summary source: D:\MCP_Hackathon_2026\fpac-soil-mcp-evaluation-summary.md.
It references a not-yet-available full-results notebook. Retain only safe summary
facts, not the private workspace owner path/contact or coordinate-bearing traces.

ADRs 0003, 0008, 0011, 0017, 0019 remain accepted; no supersession.
Root Makefile assumes Bash; use equivalent Python/uv commands on Windows.
Root checks skip the separate app; app code is outside this plan.

## Waves (serial even when dependencies allow concurrency)

| Task | Goal | Depends on |
| --- | --- | --- |
| 60.1.1 | Baseline and tracked goals/plan | approval |
| 60.2.1 | Invalid requests are MCP errors | 60.1.1 |
| 60.3.1 | Lowercase selector schemas | 60.2.1 |
| 60.4.1 | Controlled tool-level failures | 60.3.1 |
| 60.5.1 | Shared tool helpers | 60.4.1 |
| 60.6.1 | Corrected default prompt v4 | 60.3.1 |
| 60.7.1 | Safe evidence and privacy limitations | 60.4.1, 60.6.1 |
| 60.8.1 | Current root onboarding map | 60.5.1 |
| 60.9.1 | Demo and mission measurement protocol | 60.7.1 |
| 60.10.1 | Final gates and state | all |

## Task specs

Repo for every task: D:\workspace\fpac-soil-mcp. Scratch is session-only; no
repository scratch files. A task may edit only its listed files; stop/re-scope if
hidden coupling requires more. Approved micro-plans have at most 12 steps.

### 60.1.1
Edit GOALS.md; create this plan, PROMPT_TEMPLATE_60.md, STATE_60.md, and scoped
`planning\tasks\60.*.todo.md`. Recheck IDs/number, record full baseline, reconcile
G57-G66, and review coverage/dependencies. Acceptance: all candidates have a
clear state, existing completion/caveats preserved, clean planning-only diff.

### 60.2.1
Scope: package `mcp\tools\spatial_analysis_tools.py`, `soil_lookup_tools.py`,
`cdl_tools.py`, `results.py`, `__init__.py`; tests `test_tools.py`,
`test_meta_results.py`, `test_soil_polygons_map.py`, `test_cdl_tools.py`,
`eval\contract\test_contract.py`.
Anchors: analyze_farmland_by_polygon, meta_tool, geometry error handlers.
Reference: spatial.geometry parsing and current schema-error contract tests.
Add a failing Point MCP regression, reject invalid input before upstream calls,
preserve direct-domain diagnostics and valid partial responses.
Acceptance: is_error true on invalid requests; notice in substantive responses;
successful typed/map results unchanged. Target tests: tools, meta_results, CDL,
contract, and existing map tests if shared result wrapping changes.

### 60.3.1
Scope: models\lesa.py, mcp\tools\spatial_analysis_tools.py, lesa_tools.py;
tests\test_tools.py, test_server.py; eval\contract\test_contract.py;
README.md/QUICKSTART.md and manifest/server metadata only if needed.
Anchors: ProductivityIndexType and three productivity_index signatures.
Reference: existing Literal buffer_units input. Publish shared lowercase selector
type, reject noncanonical public direct calls, keep internal normalization/routing.
Acceptance: exact four-value enum in all three schemas, valid defaults unchanged,
uppercase/aliases/unsupported values rejected before clients. Target: tools,
server, contract tests.

### 60.4.1
Scope: tests\test_meta_results.py, test_tools.py, test_polygon_analysis.py,
test_corridor_analysis.py, test_sda_client.py; eval\contract\test_contract.py.
Owning tool/domain/client code only after a focused failure and explicit re-scope.
Anchors/reference: _failing_sda, _sda, _tiger, _nass and Plan 58 failure tests.
Add only missing assembled-tool assertions for total failure, rating-only failure,
and one failed corridor county with successful evidence retained.
Acceptance: error not unmapped/unrated; null unavailable ratings; explicit source
limitations and notice; no model/live calls. Target: named changed files.

### 60.5.1
Scope: mcp\tools\soil_lookup_tools.py, cdl_tools.py; tests\test_tools.py,
test_cdl_tools.py. Can create one mcp\tools helper if unavoidable.
Anchors: FarmlandClassificationResponse error branches and full_extent comparisons.
Consolidate within the appropriate subsystem, not across incompatible vocabularies.
Acceptance: unchanged response fields/statuses/notices and inclusive extent edges.
Target: tools and CDL tests; add only relevant edge coverage.

### 60.6.1
Scope: new eval\databricks\prompts\system_prompt_v4.txt; agent.py default;
README.md; test_databricks_agent.py, test_databricks_runner.py,
test_databricks_dry_run.py as needed. No agent/scorer runtime changes.
Anchors: DEFAULT_PROMPT_VERSION, available_prompt_versions, v2/v3 routing.
Carry policy/state-index guidance without redundant regulatory-resource pre-reading.
Acceptance: default v4, old versions unchanged, policy/load/runner tests green.
Target: existing Databricks prompt/runner/dry-run tests and tests\eval.

### 60.7.1
Scope: docs\evaluation.md, eval\databricks\README.md;
new planning\evidence\60-submission-evaluation.md.
Publish source hash, version/commit/models/run IDs, exact denominators and failure
groups. Separate historical defects from current fixture state and summary
verification from raw reaggregation. Document TOOL/AGENT coordinate exposure.
Acceptance: arithmetic/provenance checks, safe retained fields, links resolve;
no raw snapshot/trace/contact/secret and no claim of implemented redaction.

### 60.8.1
Scope: root AGENTS.md. Anchors: Find Things, tool/resource/client workflows,
console entry point. Reference: actual package tree and pyproject.toml.
Acceptance: every package path exists, entry point matches; policies preserved.
Validation: path check and documentation diff.

### 60.9.1
Create planning\evidence\60-demo-and-impact.md. Scope: successful screening,
controlled error/partial example, preliminary boundary, evaluation limits,
matched manual/MCP effort/completion/accuracy measurement protocol.
Acceptance: concise beats and observable study measures, no invented savings,
benefits, measured performance or new correctness claims.

### 60.10.1
Scope: STATE_60.md, GOALS.md, scoped task reports. Reopen owning tasks for any
regression rather than widening this task. Run full offline pytest, Ruff check
and format check serially; check schemas, original symptom, old prompt hashes,
safe staged evidence. Record commits/completion and unresolved external goals.

## Gates and escalation

Run `.venv\Scripts\python.exe -m pytest <selectors> -q` for targeted checks.
Full gate: same command without selectors (default excludes live/agent tests),
then `-m ruff check .` and `-m ruff format --check .`.
Use existing dependencies; restore only when a chosen command proves missing.
No server ports or shared services required.

One retry on the same failing cause; then investigate/re-scope, never silently
widen scope. If workers are later requested, approve micro-plans before code;
use harness model defaults, one at a time. No implementation workers are needed
for this serial execution. Local commits after focused verification; planning
commits separate. Remote actions need explicit user instruction.
