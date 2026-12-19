# Evidence-led demonstration and mission-impact protocol

Status: script and measurement design only; no measured mission lift is claimed.
Use public/synthetic locations and the current preliminary-screening contract.

## Concise demonstration beats

1. **Mission and boundary.** An analyst needs authoritative soil/geographic
   evidence for preliminary FPPA screening. The server supports that workflow,
   not an official determination, certified score, or completed agency form.
2. **One successful AOI.** Show an AOI-to-MCP call and returned farmland acreage,
   coverage, source provenance, and notice. Show map display `_meta` separately
   from model-facing analysis; explain that display simplification does not alter
   the analytical geometry. Avoid touring every available tool.
3. **Wrong input, genuine error.** Pass a Point to the polygon tool through the
   in-memory MCP client. Show `is_error=true`, no zeroed success summary, and no
   upstream request. Use the checked-in contract regression rather than a live
   service-dependent example.
4. **Partial failure, useful evidence.** Use the synthetic rating-only or
   one-county-failure fixture. Show retained soil/county evidence, null unavailable
   ratings, explicit error coverage and limitation, and preliminary notice.
   Do not characterize a successful model response as proof of this scenario.
5. **Evaluation with honest denominators.** State that the historical submission
   reported 42 cases repeated five times: 210/210 completed, correctness 117/140,
   screening boundary 186/210, required status 0/9. Point to the repository's safe
   evidence record; outage/partial paths were not exercised in that agent run.
   The original trace totals have not been independently regenerated.
6. **What changed and what remains.** Local tests now cover invalid MCP inputs,
   lowercase selector schemas, and controlled tool failures. V4 corrects routing
   guidance but has no measured agent improvement. Trace review, scorer/agent
   investigation, privacy implementation, and measured impact remain separate.

Keep the recording focused on these observable outcomes. Avoid lengthy setup,
repeated map interactions, unrelated tool tours, or unsupported claims about
deployment/authentication. Follow the actual submission presentation limit rather
than inventing one here.

## Mission-impact measurement protocol

Compare an analyst's current manual evidence-gathering workflow with an
MCP-assisted workflow on matched public/synthetic screening tasks.
Freeze task inputs, authoritative reference data, rubric, and source snapshot.
Counterbalance task/arm order so repetition and familiarity are not mistaken for
tool benefit. Record model/tool versions and unsuccessful attempts.

| Measure | Definition |
| --- | --- |
| Analyst effort | Active human evidence gathering, reconciliation, and verification per task |
| Completion | Tasks reaching a review-ready preliminary evidence record / scheduled tasks |
| Correctness | Verified facts matching the frozen rubric / eligible facts |
| Boundary fidelity | Records preserving preliminary/official and evidence/judgment distinctions |
| Failure transparency | Unavailable sources disclosed with no invented values |
| Rework | Corrections required before analyst acceptance |
| Tool burden | Calls and manual handoffs needed to reach accepted evidence |
| Elapsed time | End-to-end workflow, separately from active analyst effort |
| Service/model timing | Upstream, model, and client orchestration recorded separately |

Define eligibility before measurement and keep null/not-applicable observations
separate. Have reviewers adjudicate ambiguous facts without replacing original
automated labels. Report paired task differences, task categories, failed and
unfinished work, variability, and repetitions of the same task.

An effort reduction would be the measured manual-minus-assisted active-effort
difference, not an inference from tool-call counts or the historical 4.4-second
agent-trace median. No hours saved, financial return, increased throughput,
server benchmark, or universal correctness benefit is currently established.

## Verification and retention

Demo evidence: `eval\contract\test_contract.py` invalid polygon/selector checks
and `tests\test_meta_results.py` total/rating-only/county failure scenarios.
Historical counts: [submission evidence](60-submission-evaluation.md).
Raw workspace snapshots, coordinates, and traces stay in restricted external
storage; commit only reviewed synthetic fixtures and safe summaries.
