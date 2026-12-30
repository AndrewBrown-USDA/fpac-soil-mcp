# STATE_61: Versioned draft-PDF artifact contract

Branch: `feature/g77-draft-form-integration`, created from
`plan/g77-draft-form-integration` at `33eb401`.
Plan status: waves 1-5 complete; G77-G81, G84, and G85 locally delivered;
G82, G83, and G86 deferred; G87 and G88 remain externally gated.
Planning files are tracked. No remote actions are authorized.
Closeout complete; this file and `EXECUTION_PLAN_61.md` record the final state.

## Baseline

- Root Ruff check: passed.
- Root Ruff format: passed, 853 files already formatted.
- Root offline suite: 1210 passed, 3 skipped, 45 deselected.
- T0 MCP contract suite: 55 passed.
- Root command sequence used an isolated environment synchronized with
  `uv sync --frozen --dev --python 3.11`, then `uv run --frozen ruff check .`,
  `uv run --frozen ruff format --check .`, and
  `uv run --frozen pytest -m "not live_network and not agent_eval" -q`.
  `UV_PROJECT_ENVIRONMENT` pointed to a temporary directory outside the repo.
- T0 command: `uv run --frozen pytest eval\contract -q`.
- Agent-app Ruff: passed; format check: 21 files already formatted.
- Agent-app lint commands, from `apps\agent-fpac-soil-openai-sdk`:
  `uv run --frozen ruff check agent_server\agent.py agent_server\aoi_context.py agent_server\config.py agent_server\geo.py agent_server\history.py tests`
  and `uv run --frozen ruff format --check agent_server\agent.py agent_server\aoi_context.py agent_server\config.py agent_server\geo.py agent_server\history.py tests`.
- Agent-app tests: 356 passed, 1 failed. The failure is
  `test_local_mlflow_tracing_is_opt_in_and_uses_external_store` in
  `tests/test_agent_config.py`; it expects a POSIX path substring while the
  Windows runtime returns backslash separators.
- Agent-app test command: `uv run --frozen --python 3.11 pytest tests -q`.
- Agent-app frontend, from `apps\agent-fpac-soil-openai-sdk\frontend`:
  `npm ci --silent`, `npx biome lint --skip=nursery/useSortedClasses --skip=style/useTemplate .`,
  `npm run build`, and `npm run test:screening-proxy` completed successfully;
  2 non-failing unused-import warnings in `MapPanel.tsx`; proxy test 1 passed.
- Harness command: `npm run check`; passed.
- In-memory FastMCP probe: explicit output schema plus
  `application/pdf` `EmbeddedResource` and separate structured metadata
  round-tripped successfully.
- Root checkout `.venv` lacked locked `pypdf`; root checks used a temporary
  locked environment. No dependency manifest or lockfile changed.
- No live, deployed, model, database, or external-artifact tests were run.

## Regression finding and resolution

- The first full root offline run after wave 3 failed:
  `uv run --frozen pytest -m "not live_network and not agent_eval" -q` —
  1 failed, 1227 passed, 3 skipped, 45 deselected.
- Failure: `tests\test_server.py::TestServerInitialization::test_runtime_tool_metadata_matches_published_metadata`;
  the `populate_draft_form` runtime description differs from `server.json`
  and `manifest.yaml`. Task 61.5.1 aligned both published descriptions with
  runtime commit `c300194`; its two targeted metadata tests passed.
- The full root offline rerun passed: 1228 passed, 3 skipped, 45 deselected.
  Root Ruff check and format check also passed.

## Final validation and closeout

- `uv run --frozen ruff check .` — passed.
- `uv run --frozen ruff format --check .` — passed; 864 files already
  formatted.
- `uv run --frozen pytest -m "not live_network and not agent_eval" -q` —
  1228 passed, 3 skipped, 45 deselected.
- `uv run --frozen pytest eval\contract -q` — 63 passed.
- From `apps\agent-fpac-soil-openai-sdk`, using Python 3.11:
  `uv run --frozen pytest tests\test_draft_form_policy.py -q` — 4 passed.
- From `apps\agent-fpac-soil-openai-sdk`, using Python 3.11:
  `uv run --frozen pytest tests -q` — 360 passed, 1 failed. The sole failure
  remains the recorded Windows path-separator baseline in
  `test_local_mlflow_tracing_is_opt_in_and_uses_external_store`; baseline was
  356 passed and the same 1 failed. The four added policy tests pass; no
  incidental change was made to the baseline assertion.
- No live network, model, deployed, database, or external-artifact checks were
  run. Local transport tests do not establish G88. The generated root/app
  validation environments were isolated from the repository `.venv`.

## Wave board

| Task | Status | Code commit |
| --- | --- | --- |
| 61.1.1 | done | `e904e73` |
| 61.2.1 | done | `2cddce3` |
| 61.3.1 | done | `b7ad5df` |
| 61.4.1 | done | `8dd1024` |
| 61.5.1 | done | `c300194` |
| 61.6.1 | done | planning-only closeout |

## Worker worktrees

| Task | Worktree path | Branch | Created (local) | Lifecycle |
| --- | --- | --- | --- | --- |
| 61.3.1 | `D:\workspace\copilot-worktrees\fpac-soil-mcp\g77-61.3.1` | `feature/g77-draft-form-integration-61.3.1-worker` | 2026-12-29 16:31:40 -08:00 | integrated; retained |
| 61.4.1 | `D:\workspace\copilot-worktrees\fpac-soil-mcp\g77-61.4.1` | `feature/g77-draft-form-integration-61.4.1-worker` | 2026-12-29 16:31:40 -08:00 | integrated; retained |

## Task reports

Append one report per task after its targeted verification; keep each report
within 15 lines.

### 61.1.1 — Versioned draft-PDF artifact contract
- Changed: `src\fpac_soil_mcp\domain\draft_forms.py`, `src\fpac_soil_mcp\models\draft_forms.py`, `src\fpac_soil_mcp\mcp\tools\__init__.py`, `tests\test_draft_forms.py`.
- Code commit: `e904e73`.
- Test: `uv run --frozen pytest tests\test_draft_forms.py -q --tb=short` — 18 passed.
- Lint: `uv run --frozen ruff check src\fpac_soil_mcp\domain\draft_forms.py src\fpac_soil_mcp\models\draft_forms.py src\fpac_soil_mcp\mcp\tools\__init__.py tests\test_draft_forms.py` — all checks passed.
- Format: `uv run --frozen ruff format --check src\fpac_soil_mcp\domain\draft_forms.py src\fpac_soil_mcp\models\draft_forms.py src\fpac_soil_mcp\mcp\tools\__init__.py tests\test_draft_forms.py` — 4 files already formatted.
- Commands used `UV_PROJECT_ENVIRONMENT=.venv-plan61`; environment synchronized with `uv sync --frozen --dev --python 3.11` and removed after validation.
- Deviations: none. Gotcha: default `.venv` could not replace its `pydantic_core` file (Windows access denied); pytest emitted the configured-loop-scope deprecation warning.

### 61.2.1 — Cover the public contract and document it
- Changed: `eval\contract\test_contract.py`, `AGENTS.md`, `README.md`, `manifest.yaml`, `server.json`.
- Code commit: `2cddce3`.
- T0: `uv run --frozen pytest eval\contract -q` — 63 passed.
- Regression: `uv run --frozen pytest tests\test_draft_forms.py -q` — 18 passed.
- Lint: `uv run --frozen ruff check eval\contract\test_contract.py` — passed.
- Format: `uv run --frozen ruff format --check eval\contract\test_contract.py` — 1 file formatted.
- Deviations: none. Gotcha: initial default `.venv` operation hit Windows `pydantic_core` access denied; the acceptance commands passed independently.

### 61.3.1 — Add agent policy for review-only form preparation
- Changed: `apps\agent-fpac-soil-openai-sdk\agent_server\prompts\system_prompt.txt`, `apps\agent-fpac-soil-openai-sdk\tests\test_draft_form_policy.py`.
- Code commit: `b7ad5df`.
- Test: `uv run --frozen pytest tests\test_draft_form_policy.py -q` — 4 passed.
- Lint: `uv run --frozen ruff check tests\test_draft_form_policy.py` — all checks passed.
- Format: `uv run --frozen ruff format --check tests\test_draft_form_policy.py` — 1 file already formatted.
- Commands ran from the app directory with `UV_PYTHON=3.11`; no implementation deviations.
- Warnings: pytest reported unknown config option `asyncio_mode`, and uv warned that inherited `VIRTUAL_ENV` points to the root checkout. Without `UV_PYTHON=3.11`, uv selected Python 3.15 and PyYAML failed to build because MSVC is unavailable.

### 61.4.1 — Verify local transport and retention behavior
- Changed: `tests\test_draft_form_transports.py`.
- Code commit: `8dd1024`.
- Test: `uv run --frozen pytest tests\test_draft_form_transports.py -q` — 6 passed.
- Lint: `uv run --frozen ruff check tests\test_draft_form_transports.py` — passed.
- Format: `uv run --frozen ruff format --check tests\test_draft_form_transports.py` — 1 file formatted.
- Deviations: none. Tests used local synthetic PDFs only; results do not establish G88.

### 61.5.1 — Align published draft-form descriptions with runtime metadata
- Changed: `manifest.yaml`, `server.json` (only the `populate_draft_form` descriptions).
- Code commit: `c300194`.
- Targeted tests: `uv run --frozen pytest tests\test_server.py::TestServerInitialization::test_runtime_tool_metadata_matches_published_metadata tests\test_server.py::TestServerInitialization::test_published_tool_metadata_matches_manifest -q` — 2 passed.
- Root offline suite: `uv run --frozen pytest -m "not live_network and not agent_eval" -q` — 1228 passed, 3 skipped, 45 deselected.
- JSON/YAML parsing and `git diff --check` passed; published descriptions match runtime metadata.
- Deviations: none. Initial default `.venv` attempt failed with Windows access denied replacing `pydantic_core`; synchronized and used isolated `.venv-plan61`, then removed it after validation.

### 61.6.1 — Reconcile plan state and goals
- Changed: `planning\GOALS.md`, `planning\MASTER_PLAN.md`, `planning\STATE_61.md`, and this closeout checklist.
- Code commit: none; planning-only closeout.
- Final root lint, format, offline suite, and T0 results are recorded above; the app suite retains only its known Windows path-separator baseline failure.
- Updated goal statuses to distinguish local delivery from deferred UI/workbench/evidence work and external standard-template/deployment gates.
- No scope deviations; no remote actions or live/deployed checks.
