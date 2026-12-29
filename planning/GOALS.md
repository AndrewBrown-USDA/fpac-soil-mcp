# Project Goals (`planning/GOALS.md`)

Last Updated: 2026-12-18
Source State: STATE_56.md through STATE_60.md; Team 032 hackathon judge feedback;
local submission evaluation summary dated 2026-11-23.

Scope: start with work that does not require the Databricks experiment. Plan 60
completed local tool reliability, prompt, documentation, and evidence work.
Historical scores are not current-server correctness guarantees. No functionality
expansion or official FPPA determination is authorized.

## Circled Goal (Next, Gated)

- **[G72]** Trace review and controlled agent cases classify historical
  correctness, screening-boundary, and required-status failures as server,
  upstream-data, agent, or evaluation defects.
  - Status: deferred; not authorized or implemented by Plan 60.
  - Why next: local tool contracts are now verified; historical agent/scorer
    failures remain unattributed and their scores remain unchanged.
  - Depends on: completed G69 and G70; privacy review before trace sharing.
  - Trigger: relevant complete trace/export evidence and authorization for
    agent/scorer work are available.
  - First action after the trigger: inspect only the relevant exported results
    and match run/code/prompt/corpus provenance before adjudicating failures.
  - Preserve original automated scores and separate adjudications.

## Sequenced Goals (Dependency DAG)

- G69 -> G70 -> G73 available-summary publication -> G74 demo/protocol is complete.
- G69 -> G57 completion reconciliation is complete.
- G72 -> G73 independent trace verification remains gated by exported evidence.
- G74 measured impact remains gated by an authorized study, not by an assumed
  improvement in agent scores. See Deferred for the remaining exit criteria.

## Independent Backlog

No uncompleted locally executable Plan 60 work remains. G75 and G76 are complete.

## Deferred

- **[G71]** Coordinate-bearing evaluation and app trace data have approved,
  tested protection and retention rules.
  - Trigger: user authorizes privacy implementation.
  - Document current TOOL/AGENT span exposure now; risk documentation is not
    implemented coordinate redaction. Raw traces/snapshots stay outside Git.
- G72 is the next gated focus above; local tool tests do not satisfy its
  historical agent/scorer exit criteria.
- **[G73, trace verification]** The historical 210-attempt totals are independently
  regenerated from the referenced results notebook or safe export.
  - Trigger: incoming workspace snapshot contains the complete relevant export.
    A submitted summary alone does not meet this exit criterion.
- **[G74, measured impact]** Comparable manual/MCP screening tasks quantify
  analyst effort and mission outcomes without conflating service/model timing.
  - Trigger: an authorized, matched measurement study.
- **[G59, corridor remainder]** Corridor Edit behavior is explicitly decided and
  tested; Plan 56 retained an inert-Edit guard rather than implementing editing.
  - Trigger: separate product decision; no automatic parity expansion.
- **[Plan 56 external checks]** Manual/deployed map and upstream checks verify
  shipped behavior in the intended environment.
  - Trigger: available services and authorized deployment access.

## Blocked / Pruned

- **[G67]** Corridor edit/undo parity as a separate goal.
  - Status: Pruned
  - Reason: originally merged into G59/G62; later Plan 56 decisions kept Undo
    AOI-only and left corridor Edit separately unresolved.
- **[G68]** GOALS.md marks G50-G56 done.
  - Status: Pruned
  - Reason: completed by the earlier goals rewrite.
- **[New tools / feature expansion]**
  - Status: Pruned from Plan 60
  - Reason: judges prioritize reliability before expanding functionality.

## Completed

- **[G69]** Invalid polygon requests are genuine MCP errors before upstream work;
  all three public selector schemas enforce `nccpi`, `csr2`, `cpi`, `storie`.
  Controlled total, rating-only, and county-partial failures preserve truthful
  typed evidence, provenance, null ratings, notices, and map `_meta` separation.
  Evidence: STATE_60.md; integrated offline suite 1234 passed, Ruff clean.
- **[G70]** V1-v3 are unchanged; corrected v4 is default and passes offline
  loading/policy checks. No measured agent benefit is claimed.
- **[G73, available-summary publication]** Safe historical evidence contains the
  source hash, five run IDs, settings, exact denominators, and verification level.
  Evidence: `evidence/60-submission-evaluation.md`; trace reaggregation is deferred.
- **[G74, demo/protocol]** Six evidence-led demo beats and a matched manual/MCP
  measurement protocol cover success, errors, partial evidence, and limitations.
  Evidence: `evidence/60-demo-and-impact.md`; no recording or measured lift claimed.
- **[G75]** Root AGENTS.md matches current package paths and console entry point.
  Evidence: STATE_60.md, 39 package path references checked.
- **[G76]** Shared soil error-response and inclusive CDL extent helpers preserve
  existing response semantics. Evidence: STATE_60.md and focused regressions.
- **[G57]** Plan 56 completion is reconciled without reimplementing shipped map
  hardening. Corridor Edit remains unresolved, corridor Undo waived, and external
  checks deferred as recorded below and in STATE_56.md.
- **[G50]-[G56]** Plan 55 corridor attachment, toolbar, geometry I/O,
  measurement preview, labels, and collapsed output. Evidence: STATE_55.md.
- **[G58]** Offline AOI/corridor browser and stream-retry fixtures. Depends on:
  G57; evidence: STATE_56.md, 23 AOI-state cases and chat-geometry tests.
- **[G59, AOI]** Drag, midpoint insertion, and vertex deletion update attached
  geometry. Depends on: G58; evidence: Plan 56 Edit regression. Corridor remainder
  is deferred, not silently marked complete.
- **[G60]** Chat-scoped AOI/corridor state and disabled no-chat geometry input.
  Depends on: G58; new-chat behavior was checked by code reading, not a fixture.
- **[G61]** Late results are dropped and popup outline requests abort.
  Depends on: G58; evidence: Plan 56 negative checks.
- **[G62, approved scope]** AOI Undo/Clear restores context; corridor Detach
  clears the corridor. Depends on: G59-G61; corridor Undo was explicitly waived.
- **[G63]** ADR 0016 requires the MCP regulatory notice; fallback language is
  not a substitute. Depends on: G57.
- **[G64]** Missing notices and failed screening summaries are handled.
  Depends on: G63.
- **[G65]** Geometry context survives browser disconnect and stream retry.
  Depends on: G58.
- **[G66]** ADR descriptions match shipped Plan 56 paths.
  Depends on: G59-G62, G64-G65; evidence: STATE_56.md path sweep.
