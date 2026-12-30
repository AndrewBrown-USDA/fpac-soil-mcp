# Project Goals (`planning/GOALS.md`)

Last Updated: 2026-12-29
Source State: STATE_61.md; Plan 61 execution on the branch based on PR #151,
with prior authorization to build out review-only draft-form preparation.

Scope: extend caller-mapped, watermarked PDF preparation for AD-1006 and
NRCS-CPA-106 across the MCP tool, agent app, and developer workbench. Preserve
preliminary-only language and human review. Do not sign or certify forms, make
official determinations, invent unavailable values, or include clearance
letters, case archival, or annual reporting in this goal set. Use offline
fixtures until any live or deployed validation is specifically authorized.

## Delivered Goal (Plan 61)

- **[G77]** The draft-form MCP interface has a bounded, versioned contract for
  caller-supplied templates, explicit field mappings, caller-attested inputs, and
  downloadable watermarked PDF artifacts with filled/missing-value metadata.
  - Why now: this is the shared seam for the server, agent UI, workbench, and
    evaluation. Agreeing the file and result contract first prevents each
    client from separately encoding base64 handling, missing-value semantics,
    and draft-status behavior.
  - Exit criteria: met in Plan 61. Contract tests cover AD-1006 and
    NRCS-CPA-106 fixtures, invalid/unsupported templates, and missing values;
    the MCP result exposes an embedded PDF artifact and explicit draft
    metadata rather than requiring clients to parse an opaque base64 JSON string.
  - First action: completed in Plan 61 through in-memory MCP and local
    transports, using bounded PDF input/output without server-side persistence.

## Sequenced Goals (Dependency DAG)

- **[G78]** Versioned template mapping records preserve template identity,
  declared revision, semantic fields, and required/optional status without
  embedding mapping rules in each screening tool; standard NRCS template
  mappings are enabled only after G87.
  - Depends on: G77.
  - Status: Delivered for caller-supplied mappings in Plan 61; standard NRCS
    mappings remain gated by G87.
- **[G79]** Matching project metadata and preliminary screening/LESA values map
  deterministically to template fields; unavailable values stay blank and
  source values remain attributable.
  - Depends on: G77, G78.
  - Status: Delivered in Plan 61; unavailable values remain blank and
    provenance metadata excludes raw source values.
- **[G80]** Each draft result reports its template identity/revision when
  known, populated and missing semantic keys, input provenance, and explicit
  preliminary-only status.
  - Depends on: G77, G78, G79.
  - Status: Delivered in Plan 61.
- **[G81]** Agent instructions distinguish permissible review-draft
  preparation from prohibited official completion, require user-supplied or
  approved templates and confirmation of supplied values, and forbid
  fabrication of missing fields.
  - Depends on: G77, G80.
  - Status: Delivered as agent policy in Plan 61; the chat upload/download UI
    remains deferred under G82.
- **[G82]** The Databricks chat UI supports selecting or uploading a template,
  reviewing field mappings and missing inputs, and downloading the watermarked
  PDF without rendering its base64 payload as ordinary text.
  - Depends on: G77-G81, G84-G85.
  - Status: Deferred; the current chat UI cannot supply the typed PDF bytes or
    download the embedded artifact.
- **[G83]** The developer workbench has a file-oriented draft-form call path
  for loading templates, reviewing mapping/result metadata, and downloading
  the generated PDF.
  - Depends on: G77, G78, G80, G84.
  - Status: Deferred.
- **[G84]** Offline contract and prompt-policy checks cover both form types,
  complete/incomplete values, protected and unsupported fields, watermarking,
  artifact delivery, and draft-versus-official wording; model-based evaluation
  runs only in an authorized tier.
  - Depends on: G77-G81.
  - Status: Delivered through offline MCP contract and prompt-policy tests;
    no model-based evaluation was run.
- **[G85]** Local MCP transports have tested file-size and response behavior,
  and template/output logging, privacy, and retention rules are documented with
  explicit deployment acceptance criteria.
  - Depends on: G77.
  - Status: Delivered through local stdio/Streamable HTTP tests and README
    retention/deployment guidance; this does not establish G88.
- **[G86]** A traceable evidence package links the draft PDF to the matching
  screening/LESA results and their provenance without representing the draft
  as an official record.
  - Depends on: G79, G80.
  - Status: Deferred.

## Independent Backlog

No additional independent PDF workflow goal is identified; the selected
client, evaluation, and provenance work is sequenced above.

## Deferred

- **[G71]** Coordinate-bearing evaluation and app trace data have approved,
  tested protection and retention rules.
  - Trigger: user authorizes privacy implementation.
  - Document current TOOL/AGENT span exposure now; risk documentation is not
    implemented coordinate redaction. Raw traces/snapshots stay outside Git.
- **[G72]** Trace review and controlled agent cases classify historical
  correctness, screening-boundary, and required-status failures as server,
  upstream-data, agent, or evaluation defects.
  - Trigger: relevant complete trace/export evidence and authorization for
    agent/scorer work are available; privacy review precedes trace sharing.
  - Preserve original automated scores and separate adjudications.
- **[G73, trace verification]** The historical 210-attempt totals are
  independently regenerated from the referenced results notebook or safe
  export.
  - Trigger: incoming workspace snapshot contains the complete relevant export.
- **[G74, measured impact]** Comparable manual/MCP screening tasks quantify
  analyst effort and mission outcomes without conflating service/model timing.
  - Trigger: an authorized, matched measurement study.
- **[G59, corridor remainder]** Corridor Edit behavior is explicitly decided
  and tested; Plan 56 retained an inert-Edit guard rather than implementing
  editing.
  - Trigger: separate product decision; no automatic parity expansion.
- **[Plan 56 external checks]** Manual/deployed map and upstream checks verify
  shipped behavior in the intended environment.
  - Trigger: available services and authorized deployment access.
- Full document packages beyond caller-mapped PDF preparation, including
  clearance letters, case archival, annual CPA-2 reporting, and broader
  `.docx`/CSV exports.
  - Trigger: the PDF preparation workflow meets G77-G86 and domain-owner
    priorities authorize the additional workflow.

## Blocked / Pruned

- **[G87]** Bundled standard AD-1006 and NRCS-CPA-106 templates have approved
  revisions and field interpretations.
  - Status: Blocked / External Watch.
  - Reason: the repository does not establish which standard template editions
    are approved for bundling or provide domain-owner validation. Continue to
    support caller-supplied templates; do not label a bundled template
    authoritative until approval is recorded.
- **[G88]** The deployed `/mcp` service passes authorized template-size,
  response-size, and latency checks, and deployed file logging/retention
  matches the approved data-handling rules.
  - Status: Blocked / External Watch.
  - Reason: this requires an authorized deployment and environment-specific
    data-handling confirmation; local transport tests cannot establish it.
- **[G67]** Corridor edit/undo parity as a separate goal.
  - Status: Pruned
  - Reason: originally merged into G59/G62; later Plan 56 decisions kept Undo
    AOI-only and left corridor Edit separately unresolved.
- **[G68]** GOALS.md marks G50-G56 done.
  - Status: Pruned
  - Reason: completed by the earlier goals rewrite.
- **[Feature expansion in Plan 60]**
  - Status: Pruned from Plan 60 only; superseded for draft-PDF work by the
    explicit user authorization dated 2026-12-29.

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
