# TODO

## Goal
Fix five agent map app UI issues from user feedback on branch `ui/agent-map-feedback1` (from `origin/main` 526c21c), without changing server values, legends or notice text.

Paths below are relative to `apps/agent-fpac-soil-openai-sdk/frontend/client/src/` unless noted.

## Tasks

### 1. Plan
- [x] Commit this TODO.md (`docs(planning): plan agent map UI feedback fixes`).

### 2. Export chat no longer overlaps the Ephemeral badge
- [x] `components/chat-header.tsx`: add an optional `actions` slot rendered inside the right-side `ml-auto` row, after the Ephemeral / Feedback disabled badges.
- [x] `components/chat.tsx`: pass `<ChatExportActions>` through that slot; remove the `absolute right-4 top-3` wrapper.
- [x] Check: `tests/chat-export/export.spec.ts` selectors (`Export chat`) still match; no layout overlap by reading the classes (both items are flex siblings in one row).

### 3. Map legend shows farmland classes once
- [x] `components/map/MapPanel.tsx`: render `CoreFarmlandLegend` only when the shown map block has no `farmland_classes` layer (before screening, or for results without that layer). Server legend values stay as returned.
- [x] `tests/map-legend/legend.spec.ts`: add an assertion that "Prime farmland" appears exactly once in the legend after a result with a farmland layer is shown; keep the existing before-screening checks.

### 4. Regulatory notice moves to the bottom; farmland figures are not labelled a machine estimate
- [x] Add a shared `RegulatoryNotice` component in `components/map/ScreeningResults.tsx`: a collapsed `<details>` with summary "Regulatory notice", text shown verbatim and unchanged, `text-xs`; the "Regulatory notice missing - treat this result as invalid." alert stays visible and unchanged.
- [x] `ScreeningResults.tsx`: order = summary strip, results table, regulatory notice (last). Remove the "Preliminary machine estimate" badge from the AOI summary strip; update the ordering comment.
- [x] `components/map/CorridorScreeningResults.tsx`: use `RegulatoryNotice` at the bottom (already last); keep the "Preliminary screening estimate" badge (corridor results include the composite relative rating).
- [x] `components/map/MapPanel.tsx` tool-result view (~L1141): move the notice below the server legend and use `RegulatoryNotice`.
- [x] Keep the map banner "Preliminary screening view. Not an official NRCS determination." and the status texts unchanged.
- [x] Update any Playwright spec or fixture that relies on the old order or the badge text (grep `Regulatory notice`, `Preliminary machine estimate`).
- [x] `docs/decisions/0017-server-map-result-contract.md`: add a dated amendment: the AOI farmland summary no longer carries a machine-estimate badge (class acres come straight from the SDA database); the server layer authority label in the legend and the `regulatory_notice` still render on every result; the notice sits at the bottom, collapsed.

### 5. Area and Corridor tools: show only the active set
- [x] `components/map/MapPanel.tsx`: render the "Corridor tools" group only when `mapMode === 'corridor'`, in the same slot as the "Area of interest" group (right after Mode), followed by Map view and Line measurement for both modes.
- [x] Toolbar row: `flex-wrap` stays for narrow screens; button groups use `flex-nowrap` so each set stays on one line when there is room.
- [x] Remove the now-redundant `mapMode !== 'corridor'` disable conditions on corridor buttons.
- [x] `tests/map-toolbar/toolbar.spec.ts` (~L255-270) and `tests/corridor-map/corridor-map.spec.ts`: change "primary line visible but disabled in Area mode" to "not present in Area mode"; assert Polygon is absent in Corridor mode.

### 6. Hide the label inputs
- [x] `components/map/MapPanel.tsx`: remove the Area label / Alternative label input from the toolbar. Keep the state: GeoJSON copy/download keep the default name, alternatives keep the "Alternative N" default.
- [x] Update specs that fill `Alternative label` (`corridor-map.spec.ts` L60, `toolbar.spec.ts` L287-291): drop the fill and expect the default label.

### 7. Records and gate
- [x] `docs/decisions/0015-vendored-agent-app-frontend.md`: list every changed file under `### Local changes`.
- [x] Gate (clean `/tmp` clone of the branch, Node 22): `make app-frontend-check` (biome lint read-only + build) with no new errors vs the baseline, and `make app-check` passes.
- [x] Run the touched Playwright suites (`test:chat-export`, `test:map-legend`, `test:map-toolbar`, `test:corridor-map`) if a browser is available on serverless; otherwise record that they were not run and list them for a local run.
- [x] Read back the full diff against `origin/main`: only the files listed above changed; notice text, server legend values and lockfiles unchanged.
- [x] One commit per section 2-7 (Conventional Commits, scope `agent-app`); ask before pushing.

## Notes
- Decisions (the user, 2026-11-20, accepted my proposed defaults): new branch from origin/main; notice collapsed at the bottom, text unchanged; drop only the AOI badge; hide both label inputs; Export chat goes in the header row as a text button.
- ADR 0003 only requires the notice on every result; the notice-first order came from ADR 0017 / the earlier visual work, so ADR 0017 is the one amended.
- Out of scope, needs your approval: the server still tags the `farmland_classes` map layer as `authority="machine_estimate"` (`src/fpac_soil_mcp/domain/polygon_analyzer.py` L599), so the legend still says "Preliminary Machine Estimate. Source: ..." for farmland classes. Changing that is an MCP server change (`reference_data`?) and would touch server tests and ADR 0017.
- Wiring alternative labels to the tool call later needs `createCorridorInput`, the `geo.py` corridor request model and `screen_corridor` (`alternative_id`), plus tests.

---

# TODO: USDA Farmers Market API Connection

## Goal
Add an optional MCP connection to the USDA Local Food Portal Farmers Market API, modeled on the NASS QuickStats integration, initially supporting coordinate-and-radius searches with its API key stored outside the repository in a persistent Windows user environment variable.

## Tasks

### 1. Confirm API contract and configuration
- [x] Confirm the portal's request/response behavior and required `apikey`, `x`, `y`, and `radius` parameters against its published API documentation, without exposing a real API key.
- [x] Add optional `USDA_LOCAL_FOOD_API_KEY`, endpoint, and enablement settings; keep application startup valid when the key is absent and integration disabled.
- [x] Document local Windows user-environment setup; do not place a real key in `.env`, source, tests, logs, or this chat.

### 2. Implement Farmers Market client and response model
- [x] Add a typed client using the shared retrying HTTP helper and the fixed USDA Farmers Market endpoint.
- [x] Validate coordinate ranges and radius limits (positive and no greater than the API's 100-mile maximum) before making requests.
- [x] Parse the returned JSON listing array into a validated response with explicit success, unavailable, and error states plus source and retrieval provenance.
- [x] Return a structured unavailable result when disabled or when the API key is not configured; never log the API key or include it in error messages.

### 3. Expose the initial MCP search
- [x] Add and register a Farmers Market search tool taking longitude, latitude, and radius, following existing MCP tool conventions.
- [x] Describe results as directory listings and contextual farm-support information, not as proof of service availability, active farming, or an official FPPA/LESA determination.
- [x] Update tool metadata and user documentation for the new capability and its optional credential.

### 4. Test and validate
- [x] Add mocked tests for request parameters, valid results, empty results, invalid coordinates/radius, missing key, disabled integration, malformed data, and upstream failures.
- [x] Verify the API key is not returned in response payloads, logs, or error text.
- [x] Run focused tests and the repository offline validation target (1,134 passed, 3 skipped); Ruff lint/format were attempted but Windows denied launching Ruff with `WinError 5`.

## Notes
- User selected coordinate-radius search as the first supported lookup mode; other documented search modes are out of scope for this plan.
- User selected a persistent Windows user environment variable for the credential. The variable is configured in the Windows user environment; this VS Code process predates that change, so restart VS Code or open a fresh process to inherit it. Never send or log its value.
- The portal documents `https://www.usdalocalfoodportal.com/api/farmersmarket/`, requires a location query, and accepts `x`/`y`/`radius` with radius in miles capped at 100. Confirm exact response behavior before implementation.
- Preserve existing TODO history and keep all tests offline/mocked by default.
- Initial live requests returned HTTP 403 because the portal filters the default HTTP client User-Agent. A transparent `Mozilla/5.0 (compatible; FPAC-Soil-MCP/0.7.0)` User-Agent succeeded. The live response is an object containing a `data` listing array (the portal docs describe a bare array), so the client accepts both formats. The public tool then returned 30 listings for `x=-84`, `y=42`, `radius=30` on 2026-12-10. No key or listing contents were printed.

## Discovered Tasks
- [x] Require each Farmers Market listing to have a non-empty `listing_name` so HTTP 200 error-shaped records cannot produce a successful search response; cover the live `data` envelope and blank names with regression tests.
- [x] Run focused tests and diff checks, then commit and push the fix to PR #135.

---

# TODO: Farmers Market Review Resolution

## Goal
Prevent Farmers Market API credentials from appearing in HTTPX request logs and remove the duplicated no-retry test setup without changing search behavior.

## Tasks

### 1. Approve and record the plan
- [x] Obtain explicit approval of this plan before implementation or state-changing validation.
- [x] Commit this tracked planning update separately with a `docs(planning):` message.

### 2. Protect credential-bearing request logs
- [x] Add failing mocked regressions capturing HTTPX INFO logs for successful and error responses with a synthetic API key.
- [x] Cover URL-encoded synthetic credentials and retried HTTP errors; assert logs and serialized tool responses do not disclose the credential.
- [x] Apply the smallest log-redaction change at the shared HTTP/client boundary needed to protect Farmers Market requests, including supplied HTTPX clients, without temporarily changing global logger levels.
- [x] Preserve request parameters, retry behavior, structured outcomes, provenance, useful diagnostic logging, and unrelated HTTP request behavior.
- [x] Verify the new regressions and existing Farmers Market, shared HTTP, configuration, and server/contract tests; run Ruff lint and format checks on changed Python files and `git diff --check`.
- [x] Review the exact staged changes and make one focused local implementation commit for the credential fix and its tests.
- [x] Record verified results and completion in a separate `docs(planning):` commit.

### 3. Deduplicate file-local retry test setup
- [x] Replace the repeated no-retry monkeypatch wrappers in `tests/test_farmers_market_client.py` with one file-local pytest fixture that delegates to the real retry helper with retries disabled.
- [x] Use the fixture only in tests that require retries disabled; retain real retry coverage for the credential regression.
- [x] Run the Farmers Market test file, Ruff lint/format checks for that file, and `git diff --check`; review staged changes and make a focused local test-refactoring commit.
- [x] Record completion separately with a `docs(planning):` commit.

### 4. Validate and archive
- [x] Run repository lint, format checks, and the complete mocked/offline suite using the existing Makefile targets or their PowerShell-compatible equivalents.
- [x] Review the final change against the pre-fix HEAD, confirm only approved work changed, and record actual results or blockers without claiming unrun checks passed.
- [x] Mark all tasks complete and commit final planning progress separately.
- [x] Archive the entire completed root TODO, preserving its existing history, to the next available `planning/TODO_20261214-N.md` and commit the move separately with `docs(planning):`.
- [x] Report local commit identifiers, validation results, archive path, and remaining worktree changes.

## Notes
- Planning artifacts are tracked, as selected by the user; planning-only changes stay separate from implementation commits.
- Use the existing `D:\workspace\fpac-soil-mcp` worktree on `feature/usda-farmers-market-api`; leave all other worktrees alone.
- The starting working tree is clean. Pre-fix HEAD is `4d319d2188d1f92b41cdc0b97f67d8295caee79e`.
- Local `main` and the existing `origin/main` reference both resolve to `3da3509be8345539143a55b0dbf7deb4917f7cf3` and are already ancestors of this branch; no merge or dependency update is planned.
- The principal issue is the unresolved Copilot review on PR #135: HTTPX INFO logging can include the query-string API key even when application warning/error messages are sanitized.
- Use synthetic credentials and mocked transports only. Do not read, print, transmit, or rotate real credentials; do not make a credential-bearing live request.
- Keep public MCP contracts, enablement settings, directory limitations, and supported search behavior unchanged. Do not expand this into a general logging redesign.
- Approval authorizes focused local commits only, not fetch, pull, push, PR comments, review-thread resolution, or any other remote action.
- If validation reveals additional required work or an implementation constraint expands this scope, stop, add a Discovered Tasks entry, and request approval.
- Credential fix: `7b59a58`; six synthetic-key regressions failed before the fix. Afterward the focused suite passed (90 passed, 3 deselected), and changed-file Ruff lint/format checks and `git diff --check` passed. Ruff runs successfully through `.venv\Scripts\python.exe -m ruff`; a nested-context lint finding was fixed.
- Retry fixture: `81ee7a1`; uses `functools.partial` in one file-local fixture instead of duplicate wrappers. All 24 Farmers Market tests, Ruff lint/format checks, and `git diff --check` passed.

## Discovered Tasks
- [x] Resolve two repository-wide Ruff `ISC004` findings in the Farmers Market response limitation strings by adding parentheses without changing the text; verify lint and formatting and commit separately.
- [x] With user approval, update `eval/databricks/test_databricks_agent.py` to account for the new Farmers Market tool: the tool inventory now contains 15 entries, but the existing contract still expects 14. Assert the new tool is included, preserve the two resource/prompt helper entries, run the focused Databricks agent tests, and commit separately.
- [x] Rerun the repository-wide validation after the approved follow-ups, record results, and finish the planned archive.

### Validation history
- First full offline run: 1,181 passed, 1 failed, 45 deselected. The sole failure is the stale 14-tool assertion in `test_agent_calls_tool_then_answers_with_c4_trace`.
- Repository Ruff: two `ISC004` findings in `src/fpac_soil_mcp/models/integration.py:252-255`; format check passes for all 834 files. Changed-file lint and formatting already pass.
- User approved both follow-ups. Ruff string fix committed as `3e5d2f9`; the affected file passes lint/format checks and all 24 Farmers Market tests pass.
- Databricks contract fix: `dc1666f`; all 15 focused Databricks agent tests and the affected file's Ruff lint/format checks pass.
- Final validation: `.venv\Scripts\python.exe -m ruff check .` passes; `.venv\Scripts\python.exe -m ruff format --check .` passes for 834 files; `.venv\Scripts\python.exe -m pytest -m "not live_network and not agent_eval" -q --disable-warnings` passes (1,182 passed, 45 deselected, 278 existing deprecation warnings). `git diff --check` passes.
- Final implementation review confirms only the credential log filter, focused test changes, response-string parentheses, and the approved Databricks contract update changed since pre-fix HEAD.
- Archive: `planning/TODO_20261214-1.md`. No real credentials were accessed or transmitted, no dependency updates were needed, and no remote action was performed.
