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
| 60.3.1 | pending | |
| 60.4.1 | pending | |
| 60.5.1 | pending | |
| 60.6.1 | pending | |
| 60.7.1 | pending | |
| 60.8.1 | pending | |
| 60.9.1 | pending | |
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
