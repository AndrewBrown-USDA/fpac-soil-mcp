# STATE_60: Judge-feedback reliability and evidence

Branch: `fix/judge-feedback-reliability1`, from main b0d9fed.
Plan approved 2026-12-18. Sequential local execution; no remote actions.
Resume: this file and EXECUTION_PLAN_60.md. Raw submission/snapshot stays outside Git.

## Baseline

- Root offline pytest: 1182 passed, 45 deselected.
- Ruff check: clean; format check: 835 files already formatted.
- Targeted tool reliability: 214 passed, 3 deselected.
- Evaluation contracts/dry-run: 166 passed.
- Existing pytest-asyncio, Shapely, SQLAlchemy warnings.
- Invalid Point MCP repro: is_error false, coverage_status error, zero acres.
- Three productivity_index schemas are unconstrained strings.

## Wave board

| Task | Status | Code commit |
| --- | --- | --- |
| 60.1.1 | done | planning-only |
| 60.2.1 | done | 38dd112 |
| 60.3.1 | done | b2fe95b |
| 60.4.1 | done | 7ecadaa |
| 60.5.1 | done | 66c5f69 |
| 60.6.1 | done | 0987520 |
| 60.7.1 | done | 33edcec (docs) |
| 60.8.1 | done | c9f20d9 |
| 60.9.1 | done | planning-only |
| 60.10.1 | pending | |

## Task reports

### 60.1.1
- GOALS reconciles completed Plan 56 and preserves corridor/external caveats.
- Plan 60 contract maps all feedback candidates without agent/scorer/privacy code.
- Baseline recorded using existing local environment; no dependencies installed.
- Coverage and scope/dependency review: all accepted decisions mapped; waves serial.
- Documentation only; no code changes or live/model calls.

### 60.2.1
- Commit 38dd112: registration-boundary validation for polygon and soil/CDL geometry.
- Direct domain diagnostic models and valid upstream partial results unchanged.
- Added Point/empty polygon/malformed JSON MCP regressions: 12 fail before fix.
- Targeted contract/tools/meta/soil-map/map-tools/CDL gate: 146 passed.
- Ruff check/format on changed Python files clean.
- Added existing soil polygon map test to scope because it asserted the old contract.
- Final scope review f32283d adds nonblank vintage/nonempty nonnegative CDL class
  schema guards; CDL/contracts 68 passed. Direct diagnostic models unchanged.

### 60.3.1
- Commit b2fe95b: shared lowercase Literal, all three public signatures/guards.
- Internal enum and domain routing unchanged; uppercase/aliases intentionally rejected.
- Server/tools/contracts: 162 passed; additional direct-call rejection: 3 passed.
- Ruff check/format clean; README/QUICKSTART document compatibility change.

### 60.4.1
- Commit 7ecadaa strengthens assembled MCP total-outage and partial-failure checks.
- Added polygon rating-only and corridor one-county failure; successful evidence kept.
- No agent/scorer, live services, or privacy code.
- Broad targeted gate: 251 passed; new test initially used wrong reconciliation key.
- Corrected fixture/key; all 9 meta scenarios pass; Ruff clean.

### 60.5.1
- Commit 66c5f69: shared soil error-response constructor and inclusive CDL extent check.
- Distinct error codes/sources/logging and missing-extent messages preserved.
- Added service-boundary histogram regression.
- Tools/CDL/contracts: 149 passed; Ruff check/format clean.

### 60.6.1
- Commit 0987520: preserved v1-v3; corrected v4 now default.
- Policy/resource/guided routing checks run without optional MLflow.
- Existing prompt/runner/dry-run/policy suite: 29 passed; Ruff clean.
- Git diff against b0d9fed confirms historical prompt files unchanged.
- No model calls or measured v4 improvements.

### 60.7.1
- Commit 33edcec adds published historical counts and coordinate-exposure limitations.
- Safe evidence file retains source hash, five run IDs, groups/settings, not raw traces.
- Checked SHA-256, all 11 metric totals/rates, five source run IDs, documentation links.
- Local Git diff confirms historical Point/omitted-geometry inputs versus current fixes.
- Trace reaggregation, agent/scorer work and privacy implementation remain deferred.

### 60.8.1
- Commit c9f20d9 updates root paths/workflows/entry point.
- Verified 39 package path references and pyproject console entry point.
- No app code or dependencies changed.

### 60.9.1
- Script has six concise mission/success/error/partial/evaluation/limitation beats.
- Matched manual/MCP protocol defines effort, completion, facts, boundaries, and rework.
- No measured savings, mission lift, new scores, or server-performance claims.
