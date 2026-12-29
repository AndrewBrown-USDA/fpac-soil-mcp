# Plan 60 scoped worker contract

Implement exactly one task from EXECUTION_PLAN_60.md. Read its explicit file scope,
STATE_60.md dependency reports, root AGENTS.md, named anchors and reference tests.

Before implementation, create `planning\tasks\{{task_id}}.todo.md` with a one-sentence
goal, at most 12 verifiable steps, constraints, acceptance commands, and questions.
Stop for orchestrator approval. Required trigger:
`APPROVED -- execute the plan as written.`

Do not edit outside the task's file list. Discovered work waits for re-scoping.
Use existing test suites, synthetic upstream fakes, and no live/model/experiment
calls. Preserve notices, typed errors/partial evidence, null ratings, and `_meta`.
Canonical public selectors are lowercase only. Agent/scorer and privacy code are
deferred. Never publish raw traces, private paths/contact information, or secrets.

Run only the task's targeted tests and Ruff on changed Python files. One retry on
the same cause, then stop/report. Orchestrator owns serial full-suite gates.
Follow the git-workflow-standards skill for branch/staging/local-versus-remote
boundaries: verified focused Conventional Commits, planning-only commits separate,
no push, PR, remote comment, or deployment.

Append a <=15-line report to STATE_60.md: status, changed files, commit IDs,
exact test commands/counts, deviations and gotchas. Never mark historical agent
scores improved based on local tests.
