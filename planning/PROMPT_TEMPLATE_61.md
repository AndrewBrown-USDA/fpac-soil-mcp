# Plan 61 scoped worker contract

Implement exactly one task from `EXECUTION_PLAN_61.md`. Read the task's
explicit file scope, dependency reports in `STATE_61.md`, root `AGENTS.md`, and
any applicable nested `AGENTS.md`. Follow the named anchors and existing
reference tests.

Before implementation, create `planning\tasks\{{task_id}}.todo.md` with a
one-sentence goal, at most 12 verifiable steps, constraints, acceptance
commands, and any unresolved questions. Stop for orchestrator approval.
Required execution trigger:
`APPROVED -- execute the plan as written.`

## Non-negotiable scope and safety

- Do not edit files outside the task's explicit scope. If hidden coupling
  requires another file, stop and report it for re-scoping.
- Do not claim that a caller's `inputs_confirmed` assertion is independently
  verified. Keep the tool preliminary and review-only.
- Never fill signature, certification, approval, determination, or official
  fields; do not fabricate missing values.
- Use only synthetic PDF fixtures. Do not fetch, bundle, or persist official
  templates, raw PDFs, field values, or evaluation artifacts.
- Do not add client UI, workbench, template registry, artifact store, download
  route, or deployed behavior in this plan.
- Do not make live network, model, Databricks, or deployed endpoint calls.
- Keep public MCP errors explicit; do not convert invalid input into a
  success-shaped draft result.
- If a test fails twice for the same reason, stop and report rather than
  thrash.

## Analysis

Inspect the named code and tests, project instructions, and the dependency
tasks' reports in `STATE_61.md`. Resolve unknowns from the repository. Anything
that still changes behavior or scope becomes a numbered question (maximum 5)
in the micro-TODO.

## Micro-planning

Write the task-scoped micro-TODO and report its full contents. Do not edit
implementation files or run state-changing implementation commands before
approval.

## Execution

After approval, execute the TODO strictly in order. Run only the task's
targeted tests and Ruff checks. Make a focused local Conventional Commit after
the task's acceptance checks pass; planning artifacts stay out of code commits.
This authorizes no push, PR, remote comment, deployment, or other outward-facing
action.

## Reporting

Append a report of at most 15 lines under the task heading in `STATE_61.md`:
status; changed files; code commit ID; exact test commands and results;
deviations (or “none”); and gotchas for dependent tasks. Do not mark the task
done until verification and its state report are recorded.
