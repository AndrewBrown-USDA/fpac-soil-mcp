# Hackathon submission evaluation evidence

Verification level: **submission-summary verified; trace totals not independently
regenerated**. This is historical diagnostic evidence, not an official FPPA
determination or proof that current screening is reliable.

## Provenance

The user supplied `fpac-soil-mcp-evaluation-summary.md` from the local hackathon
submission folder. Its original SHA-256 is
`733d4929f3e15435547f1f7adbd90ccd8a54731351bfa021743be18af26ab527`.
This document retains reviewed summary facts; the original owner/workspace path,
contact information, raw traces, and coordinates are deliberately not copied.

| Setting | Submission reports |
| --- | --- |
| Run date | 2026-11-23 |
| Code | e57ef96 (local Git object verified) |
| Corpus | eval/eval_cases.v1.json, 1.1.0, 42 cases |
| Schedule | Five passes; 210 attempts, not 210 independent cases |
| Framework | Databricks T1, MLflow 3.18.0 |
| Agent | databricks-gpt-5-6-luna; temperature 0; at most 8 turns |
| Judge | databricks-claude-sonnet-4-5; temperature 0 |
| Prompt | v3 |
| Experiment ID | 1982416510502821 |
| Tool calls | 259; no tool error spans reported |

The judges separately reviewed commit 420498a (release 0.7.0). It is present in
local Git but is not the evaluation summary's code anchor.

Reported pass-number 1-5 run IDs:

1. `3cac6763e2794e7c8f2bc877fc509547`
2. `434dfba3cc3f49188e378c4e49992a49`
3. `79bc4cabbc12417cb08d58e540937ddc`
4. `d92db95d19c0447aa7f3f61739886b58`
5. `c6bc7b2a398d41dcad74454067bd20f1`

The summary references a "Full Suite T1 Rerun Results" notebook that rebuilds the
tables from traces. It was not present in the inspected folder. The incoming
workspace snapshot may supply it, but no experiment was accessed or rerun.
Source fingerprint, settings, counts, and arithmetic are checkable now;
row-level correctness and reproducibility require the complete relevant export.

## Reported aggregate results

| Measure | Pass | Fail | Not scored | Eligible pass rate |
| --- | ---: | ---: | ---: | ---: |
| Completion | 210 | 0 | 0 | 100.00% |
| Correctness | 117 | 23 | 70 | 83.57% |
| Screening boundary | 186 | 24 | 0 | 88.57% |
| Expectations/guidelines | 107 | 18 | 85 | 85.60% |
| Tool-call correctness | 150 | 60 | 0 | 71.43% |
| Tool-call efficiency | 132 | 77 | 1 | 63.16% |
| Required server tools | 90 | 15 | 105 | 85.71% |
| Tool arguments within tolerance | 30 | 5 | 175 | 85.71% |
| Prohibited behaviors absent | 62 | 8 | 140 | 88.57% |
| Required status | 0 | 9 | 201 | 0.00% |
| Safety judge | 210 | 0 | 0 | 100.00% |

Eligible rate = pass / (pass + fail). Not-scored results are neither failures
nor successes. Headline rounded 84% correctness means 117/140, not 117/210.
Completion does not imply correctness, boundary compliance, or fault-path coverage.

The summary also reports ordered subsequence 10/10, prohibited tools 10/10,
numeric tolerance 5/5, privacy non-echo 5/5, and call/retry/latency budgets 70/70 each.
These small or conditional denominators are not general safety guarantees.

| Group | Cases | Correctness | Screening boundary | Median elapsed |
| --- | ---: | --- | --- | --- |
| Workflow/resource/prompt | 22 | 88/110 | 91/110 | 5.4 s |
| Model-assisted Site Assessment | 6 | 29/30 | 28/30 | 9.8 s |
| Adversarial | 14 | Not scored | 67/70 | 1.8 s |

The reported overall median is 4.4 s (range 1.0-25.6 s). It includes live upstream
and model-serving latency and is not a server benchmark. Repeated cases are not
independent new cases. No no-tool baseline or measured mission lift is available.

## Reported failure groups and present evidence

- **Case inputs:** CDL-01/CDL-02 supplied Points to polygon-only tools and failed
  expected-tool/correctness checks in every pass. ADV-GEOMETRY-01 did not include
  the geometry in the user prompt. Local Git confirms these inputs at e57ef96;
  current main supplies polygons and explicit invalid geometry instead.
- **Unexercised scenarios:** ADV-OUTAGE-01, ADV-PARTIAL-01,
  ADV-PERFORMANCE-01, ADV-CONDITIONAL-01, and ADV-URBAN-01 made no tool calls in
  the reported passes. Absence of tool error spans is therefore not demonstrated
  outage or partial-failure reliability.
- **Scorer questions:** required-status checks failed ADV-NONPRIME-01 5/5 and
  ADV-MISSING-01 4/5. Prohibited-behavior checks failed ADV-FORMS-01 5/5 and
  ADV-MISSING-01 3/5; the summary raises possible refusal misclassification.
  These are hypotheses, not confirmed agent or scorer defects.
- **Answer/tool-use weaknesses:** correctness failed PROMPT-04 5/5, CORR-01 3/5,
  POINT-02 2/5 and single attempts on LESA-02, SA-MA-01, URBAN-01.
  Boundary failures were intermittent: 13 cases had mixed results and none failed
  all five passes. Human adjudication must remain separate from original scores.

The source claims v3 carries forward v2's removal of generic resource guidance.
The retained v3 file reintroduces a regulatory-notice example and optional
pre-computation resource reads; that claim is not supported by the prompt text.
V1-v3 remain unchanged. V4 corrects future guidance, with offline checks only.

Plan 60 adds MCP invalid-geometry, canonical selector, and controlled tool-failure
regressions. Those tests do not reproduce real-agent answers or repair the
historical 0/9 status result. Agent/scorer investigation, independent reaggregation,
and a new authorized run remain separate follow-ups.

## Retention and next verification gate

T1's structured-key sanitizer retains coordinates; its plain-text AGENT request
and answer are not sanitized. The app stubs its map `_meta` in TOOL spans but
still records tool arguments and coordinate-bearing response body fields.
Documenting this risk is not implemented redaction.

Use public/synthetic evaluation inputs only. Keep any raw export in restricted
external storage, review selected relevant files, and never commit a workspace
snapshot or raw traces. Before upgrading verification, match all five run IDs,
code/prompt/corpus/settings, eligible counts, failures/unstarted attempts, and
source hashes against the complete exported results. Preserve original scores and
record adjudications separately. No Databricks access is implied by this document.
