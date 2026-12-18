# Project Goals (`planning/GOALS.md`)

Last Updated: 2026-12-18
Source State: STATE_56.md through STATE_59.md; Team 032 hackathon judge feedback;
local submission evaluation summary dated 2026-11-23.

Scope: start with work that does not require the Databricks experiment. Plan 60
implements local tool reliability, prompt, documentation, and evidence work.
Historical scores are not current-server correctness guarantees. No functionality
expansion or official FPPA determination is authorized.

## Circled Goal (Active)

- **[G69]** Repository-verifiable reliability defects are reproduced and corrected
  with focused regressions before experiment-based evaluation.
  - Why now: truthful invalid-request and partial-failure contracts unblock
    trustworthy evaluation, evidence publication, and demonstrations.
  - Exit criteria: invalid geometry is a genuine MCP error before upstream work;
    all three productivity-index schemas expose and enforce `nccpi`, `csr2`,
    `cpi`, `storie`; controlled outages and partial failures preserve explicit
    status, useful evidence, provenance, null ratings, and preliminary notices.
  - Files: package `mcp/tools`, shared selector model, existing tool/contract tests.
  - Critical path: reproduce Point input; fix invalid-input boundary; constrain
    selectors; verify controlled total and partial failures; run offline gates.
  - First action: Plan 60's MCP regression for a Point passed to the polygon tool.

## Sequenced Goals (Dependency DAG)

- **[G70]** The future evaluation prompt matches its documented routing policy,
  while earlier prompt versions remain reproducible.
  - Depends on: G69
  - Exit criteria: v1-v3 unchanged; corrected v4 is default and passes offline
    policy/loading tests. No measured efficiency gain is claimed without a run.
- **[G73]** The 210-attempt submission evidence has repository-checkable provenance,
  exact eligible denominators, and an explicit verification level.
  - Depends on: G69, G70 for the completed local follow-up account
  - Publish the safe available summary now; independent trace reaggregation is
    deferred until the referenced export/notebook is available.
- **[G74]** A concise evidence-led demo and mission-impact measurement protocol
  show successful screening, an error/partial result, and evaluation limitations.
  - Depends on: G69, G73
  - Measured operational impact remains deferred until a comparable study runs.
- **[G57]** Plan 56's triage and completion evidence are reconciled with the
  current goal graph without reimplementing shipped map hardening.
  - Depends on: G69
  - Evidence: STATE_56.md records the triage and goals G58-G66 mostly met.
    Retain the corridor Edit caveat, waived corridor Undo, and external checks.
    Do not reopen those as part of judge-feedback tool work.

## Independent Backlog

- **[G75]** Root AGENTS.md's file map, workflows, and entry point match the
  existing layered package.
- **[G76]** Repeated soil-tool error construction and CDL extent checks use
  bounded shared helpers with unchanged response semantics.
  - Execute after G69 so refactoring does not hide reliability changes.

## Deferred

- **[G71]** Coordinate-bearing evaluation and app trace data have approved,
  tested protection and retention rules.
  - Trigger: user authorizes privacy implementation.
  - Document current TOOL/AGENT span exposure now; risk documentation is not
    implemented coordinate redaction. Raw traces/snapshots stay outside Git.
- **[G72]** Trace review and controlled agent cases classify historical
  correctness, screening-boundary, and required-status failures as server,
  upstream-data, agent, or evaluation defects.
  - Depends on: G69, G70; privacy review before trace sharing
  - Trigger: local tool work passes and relevant trace/export evidence and
    authorization for agent/scorer work are available.
  - Preserve original automated scores and separate adjudications.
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
