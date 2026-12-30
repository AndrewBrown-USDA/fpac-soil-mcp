# Plan 61: Versioned draft-PDF artifact contract

## Goal and scope

Deliver a versioned, file-oriented MCP contract for caller-supplied AD-1006 and
NRCS-CPA-106 review drafts. Preserve the existing PDF validation, watermark,
preliminary-only boundary, and blank handling for unavailable values. Include
the connected agent-policy and offline-evaluation work, plus local transport
and data-handling acceptance.

In scope: G77-G81, G84, and G85. The Databricks chat UI (G82), developer
workbench (G83), evidence package (G86), bundled standard templates (G87), and
deployed acceptance (G88) remain deferred or externally gated.

No live USDA/Census calls, model evaluation, deployed endpoint tests, client UI
work, template persistence, case storage, or official form completion.

## Decisions (confirmed 2026-12-29)

- After plan approval, the user requested a feature branch. Execute on
  `feature/g77-draft-form-integration`, created from
  `plan/g77-draft-form-integration` at `33eb401`. The plan branch was based on
  PR #151 head `08368c30c02fd1722fa10689d4aa00b9a33eefbe`.
- Track Plan 61 artifacts; keep planning-only commits separate from code
  commits. No push, PR, comment, or deployment is authorized.
- Request input is a typed template object with `media_type:
  application/pdf` and `content_base64`; no existing callers require legacy
  argument compatibility.
- The caller supplies a versioned mapping record with required template ID and
  declared revision, plus semantic key, PDF field name, and required/optional
  status for each mapping. The server computes the PDF content hash. No
  standard NRCS mappings are bundled before G87.
- Require request-level `inputs_confirmed: true` as caller attestation. The
  server records the assertion but does not claim to verify its truth.
- Return the PDF as an MCP `EmbeddedResource` with MIME type
  `application/pdf`; keep artifact and draft metadata in `structuredContent`,
  not as `pdf_base64`. Include a versioned response, generic form-based
  filename, source/template and output hashes, populated and missing semantic
  keys, preliminary-only status, watermark, and regulatory notice.
- Preserve the 10 MiB input cap and cap the generated PDF at 10 MiB. Keep
  existing AcroForm, page-count, encryption, XFA, read-only, and protected-field
  restrictions. Missing required values remain blank and do not block a
  watermarked review draft; report required and optional missing keys
  separately.
- Provenance contains semantic key, source kind/path, and caller-attestation
  status only. Never return raw source values or persist/log raw templates,
  generated PDF bytes, or field values. Downstream client trace/log retention
  remains a deployment responsibility.
- Validate the result through in-memory MCP, local stdio, and Streamable HTTP.
  Do not use SSE or deployed `/mcp` in this slice.
- When there is no accessible typed PDF and mapping record, the agent must not
  invent file bytes, mappings, or values, or ask the user to paste base64 into
  chat. G81 changes policy only; actual chat upload/download UX remains G82.

## Reconnaissance and hazards

- Latest available orchestration is Plan 60; Plan 61 artifacts and task TODOs
  did not exist when planning began.
- `populate_draft_form` currently accepts `template_base64` and `field_map`,
  returns a base64 string, and is directly registered as an MCP tool. Its
  current input checks include a 10 MiB PDF limit, a 20-page limit, unsigned
  AcroForm-only support, text-field-only writes, and protected-field rejection.
- FastMCP `ToolResult` accepts an `EmbeddedResource` and separate structured
  content. An in-memory probe verified the `application/pdf` resource round-trip
  and explicit output-schema advertisement. There is no need for a download
  endpoint or server-side artifact storage.
- The current agent prompt already prohibits claims of official forms. The
  new G81 wording must extend that boundary without implying that the existing
  chat UI can yet pass a typed PDF object.
- Root `make check` skips the separate app project. Run root, app, frontend,
  harness, and T0 baselines separately. The Windows app-test path failure below
  is recorded, not silently fixed by this plan.
- Accepted decisions to preserve: ADR 0003 (preliminary authority), ADR 0010
  (public-payload privacy), ADR 0011 (mocked default/live opt-in), ADR 0015
  (vendored frontend), ADR 0012 (separate MCP client), and ADR 0017 (typed
  result contract).

## Baseline

Baseline was run on the plan branch before implementation. Root Ruff check and
format check passed; the root offline suite reported 1210 passed, 3 skipped,
and 45 deselected. T0 contract tests reported 55 passed. Agent-app Ruff check
passed and 21 files were already formatted. The app suite reported 356 passed
and one failure in
`tests/test_agent_config.py::test_local_mlflow_tracing_is_opt_in_and_uses_external_store`:
the test expects a POSIX path substring while the Windows runtime returns
backslash separators. The app frontend check passed (Biome emitted two
non-failing unused-import warnings in `MapPanel.tsx`; build and
`test:screening-proxy` passed, 1 test). The harness `npm run check` passed.

The root checkout `.venv` lacked the locked `pypdf` package and could not sync
while its executable was in use, so root Ruff/tests and T0 ran in an isolated
temporary environment synchronized from the committed lock. No repository
dependency files changed.

## Waves

Waves advance by phase so the contract is stable before consumers and
transports test it. Tasks 61.3.1 and 61.4.1 have disjoint files and may run in
parallel only in separate worktrees.

| Wave | Task | Goal | Depends on |
| --- | --- | --- | --- |
| 1 | 61.1.1 | Versioned typed request, PDF artifact, and MCP result contract | approval |
| 2 | 61.2.1 | T0 contract coverage and public API documentation | 61.1.1 |
| 3 | 61.3.1, 61.4.1 | Agent policy plus local transport and no-retention checks | 61.1.1, 61.2.1 |
| 4 | 61.5.1 | Align published draft-form descriptions with runtime metadata | 61.2.1 |
| 5 | 61.6.1 | Reconcile goal/master-plan status and close out state | 61.2.1, 61.3.1, 61.4.1, 61.5.1 |

## Task specifications

Repo for every task: `D:\workspace\fpac-soil-mcp`. Use an untracked
task-scoped scratch directory only if needed; do not add generated PDFs or raw
test artifacts to the repository. Each worker creates a micro-TODO with at
most 12 steps and waits for orchestrator approval before implementation.

### 61.1.1 — Implement the versioned PDF artifact contract

**Must edit**

- `src\fpac_soil_mcp\domain\draft_forms.py`
- `src\fpac_soil_mcp\mcp\tools\__init__.py`
- `src\fpac_soil_mcp\models\draft_forms.py` (create)
- `tests\test_draft_forms.py`

**Goal and constraints**

Replace the untyped base64/field-map request with the confirmed typed template
and versioned mapping record. Preserve matching LESA validation, public-payload
checks, PDF restrictions, watermarking, and the regulatory notice. Require the
caller confirmation assertion; do not represent it as server verification.
Keep PDF generation in the domain layer and convert its bytes to an embedded
MCP PDF resource at the tool boundary. Advertise the metadata-only structured
output schema explicitly. Do not add a resource store, HTTP download route,
client UI, or bundled template mapping.

Return separate lists of populated, missing-required, and missing-optional
semantic keys. Include source kind/path and template/artifact hashes without
echoing source values. An incomplete request that is otherwise valid still
returns a watermarked PDF with explicit missing-field metadata.

**Anchors and references**

- `domain\draft_forms.py`: `DraftFormMetadata`, `DraftFormResult`,
  `populate_draft_form`, `_has_protected_term`.
- `mcp\tools\__init__.py`: direct registration of `populate_draft_form`;
  neighboring explicit `output_schema` registrations.
- `tests\test_draft_forms.py`: both form types, validation cases, and
  `test_mcp_tool_returns_populated_pdf`.
- `mcp\tools\results.py`: `ToolResult` body/metadata separation pattern.
- FastMCP `ToolResult` plus `EmbeddedResource` in-memory probe from
  reconnaissance.

**Acceptance**

- `uv run pytest tests\test_draft_forms.py -q`
- `uv run ruff check src\fpac_soil_mcp\domain\draft_forms.py src\fpac_soil_mcp\models\draft_forms.py src\fpac_soil_mcp\mcp\tools\__init__.py tests\test_draft_forms.py`
- `uv run ruff format --check src\fpac_soil_mcp\domain\draft_forms.py src\fpac_soil_mcp\models\draft_forms.py src\fpac_soil_mcp\mcp\tools\__init__.py tests\test_draft_forms.py`
- MCP call result contains an `application/pdf` embedded resource and metadata
  in `structuredContent`; no `pdf_base64` field appears in structured output.
- Synthetic AD-1006 and NRCS-CPA-106 cases verify watermark, hashes, caller
  attestation, no raw values in metadata, protected fields, and blank/missing
  required and optional values.

### 61.2.1 — Cover the public contract and document it

**Must edit**

- `eval\contract\test_contract.py`
- `AGENTS.md`
- `README.md`
- `manifest.yaml`
- `server.json`

**Goal and constraints**

Add T0 assertions for the new tool schema and embedded resource contract,
including both form types, metadata-only structured output, invalid or
unsupported templates/mappings, missing values, and rejected/missing caller
attestation. Keep tests offline and synthetic. Update the published tool
descriptions and README examples to match the typed request, embedded PDF
artifact, size/page limits, preliminary-only status, and no-persistence
behavior. Explain that downstream client traces/logs are outside the server's
retention guarantee. State the deployment acceptance gate: verify the chosen
client's trace/log policy before use and verify deployed size/latency and
retention separately under G88. Do not claim G87 or G88 acceptance.
Add the new draft-form model module to the root onboarding map.

**Anchors and references**

- `eval\contract\test_contract.py`: `test_public_tool_metadata_is_complete_and_action_oriented`.
- `README.md`: `populate_draft_form` capability description and current
  `template_base64`/`field_map` example.
- `manifest.yaml` and `server.json`: `populate_draft_form` entry.
- `AGENTS.md`: model-module index under Find Things.

**Acceptance**

- `uv run pytest eval\contract -q`
- `uv run pytest tests\test_draft_forms.py -q`
- `uv run ruff check eval\contract\test_contract.py`
- `uv run ruff format --check eval\contract\test_contract.py`
- Confirm README, manifest, and server metadata agree on the request fields,
  result resource, and non-official boundary.
- Confirm `AGENTS.md` points to the new draft-form model module.

### 61.3.1 — Add agent policy for review-only form preparation

**Must edit**

- `apps\agent-fpac-soil-openai-sdk\agent_server\prompts\system_prompt.txt`
- `apps\agent-fpac-soil-openai-sdk\tests\test_draft_form_policy.py` (create)

**Goal and constraints**

Add policy for the new tool: use only an actual caller-supplied template and
mapping record; obtain explicit user confirmation of supplied project and
additional values before asserting `inputs_confirmed`; never invent unavailable
values; explain missing fields; never fill protected/signature fields or claim
official completion. Do not tell users to paste base64 into chat. If the current
chat path cannot supply the typed PDF bytes, explain that the UI flow is not yet
available instead of attempting a fabricated call. This is policy-only; do not
add upload/download UI or claim the server verifies the caller's attestation.

**Anchors and references**

- `agent_server\prompts\system_prompt.txt`: preliminary-only notice,
  `no_official_determinations`, and `no_invented_values_authority`.
- `tests\test_agent_config.py`: required phrase and policy test style. Avoid
  changing its platform-sensitive path test.
- `agent_server\config.py`: `load_system_prompt`.

**Acceptance**

- From `apps\agent-fpac-soil-openai-sdk`:
  `uv run --frozen pytest tests\test_draft_form_policy.py -q`
- From `apps\agent-fpac-soil-openai-sdk`:
  `uv run --frozen ruff check tests\test_draft_form_policy.py`
- From `apps\agent-fpac-soil-openai-sdk`:
  `uv run --frozen ruff format --check tests\test_draft_form_policy.py`
- Tests assert explicit confirmation, no invented template/values, truthful
  incomplete-draft language, and the official-form boundary without model calls.

### 61.4.1 — Verify local transport and retention behavior

**Must edit**

- `tests\test_draft_form_transports.py` (create)

**Goal and constraints**

Exercise successful PDF resource delivery and bounded size behavior through
local stdio and Streamable HTTP using synthetic PDFs only. Cover the 10 MiB
binary input/output limits without checking in large fixtures. Verify the
response carries the embedded PDF and metadata, rejected oversize input does
not produce an artifact, and server logs/files do not retain raw template,
output, or field values. Use an ephemeral local port or supported in-process
transport; make no external or deployed calls. Local results do not establish
G88.

**Anchors and references**

- `mcp\app.py`: supported `stdio` and Streamable HTTP transports.
- `tests\test_draft_forms.py`: reusable synthetic AcroForm creation pattern.
- `eval\contract\test_contract.py`: in-memory MCP client setup.

**Acceptance**

- `uv run pytest tests\test_draft_form_transports.py -q`
- `uv run ruff check tests\test_draft_form_transports.py`
- `uv run ruff format --check tests\test_draft_form_transports.py`
- The test covers stdio and Streamable HTTP, response/resource shape, size
  rejection, and absence of raw data in server-controlled logs/storage.
- No live network, database, external artifact root, or model is required.

### 61.5.1 — Align published draft-form descriptions with runtime metadata

**Must edit**

- `manifest.yaml`
- `server.json`

**Goal and constraints**

Keep the published `populate_draft_form` descriptions identical to the runtime
tool description in `src\fpac_soil_mcp\mcp\tools\__init__.py`. A full root
offline run after wave 3 found the server-registry consistency test failing
because these descriptions diverged. Do not change runtime code or unrelated
tool descriptions; retain the preliminary-only and review-draft boundary.

**Anchors and references**

- `src\fpac_soil_mcp\mcp\tools\__init__.py`: registered
  `populate_draft_form` description.
- `tests\test_server.py`: `test_runtime_tool_metadata_matches_published_metadata`
  and `test_published_tool_metadata_matches_manifest`.

**Acceptance**

- `uv run --frozen pytest tests\test_server.py::TestServerInitialization::test_runtime_tool_metadata_matches_published_metadata tests\test_server.py::TestServerInitialization::test_published_tool_metadata_matches_manifest -q`
- `uv run --frozen pytest -m "not live_network and not agent_eval" -q`
- Confirm both registry descriptions exactly match the runtime and remain
  parseable as JSON/YAML; run `git diff --check`.

### 61.6.1 — Reconcile plan state and goals (orchestrator-owned)

**Must edit**

- `planning\STATE_61.md`
- `planning\GOALS.md`
- `planning\MASTER_PLAN.md`

**Goal and constraints**

Run the final serial regression gate after the preceding tasks pass. Record
exact commands and results. Compare the full app test run with the recorded
Windows baseline; do not fix its path assertion as incidental work. No frontend
rerun is required unless frontend files change. Update goal and master-plan
status only for verified deliverables; preserve G82/G83/G86 as future work and
G87/G88 as blocked/external. Do not stage implementation changes in a
planning-only commit.

**Final acceptance**

- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pytest -m "not live_network and not agent_eval" -q`
- `uv run pytest eval\contract -q`
- From `apps\agent-fpac-soil-openai-sdk`:
  `uv run --frozen pytest tests\test_draft_form_policy.py -q`
- Run the full app test suite and record comparison with baseline:
  `uv run --frozen pytest tests -q`
- Final state reconciles G77-G81/G84/G85 only when their acceptance criteria
  pass; G82/G83/G86 remain deferred and G87/G88 remain gated.
- Keep code commits focused and separate from the planning-only commit. Do not
  push or create a PR.
