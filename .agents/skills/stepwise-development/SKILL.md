---
name: stepwise-development
description: >-
  Plan a GitHub issue in reviewable steps or work through an existing issue
  plan one step at a time. Use for requests like "Plan #110", "Implement
  step 4.3.1", or "Continue #110", including status, review, verification
  and revision of planned work. A passing issue reference or a request for
  a step-by-step explanation alone does not start this workflow.
---

# Stepwise development

## Workflow safeguards

- **Stop for human review after one authorized step.** Planning and preparation
  alone do not authorize execution. Wait for review before advancing.
- Honor the current collaboration mode. For read-only requests, report
  findings and proposed repairs without writing files or advancing progress.
- Keep local artifacts under `var/issues/<issue-number>/` and out of Git.
  Read only the relevant guidance, evidence and sections of `issue.markdown`,
  `plan.markdown` and `progress.toml`. Follow plan order and treat IDs as
  exact strings, including every dot.
- Before editing, reconcile prerequisites and progress with the branch,
  recent history, staged and unstaged changes and non-ignored untracked
  files. Preserve user edits, the index and historical evidence, including
  commits, logs, drafts and attribution. Resolve discrepancies before
  repeating work. Ask about unsafe overlaps. Never reset, stash or discard
  work to obtain a clean baseline.
- Obtain separate authorization for staging, committing and each remote
  action, including pushing, publishing, opening or merging pull requests
  and modifying or closing issues or pull requests.

## Identify the requested action

From the repository root, optionally collect local facts in one command.

```sh
PYTHONPATH=src .venv/bin/python -B -m automation.stepwise context 112
PYTHONPATH=src .venv/bin/python -B -m automation.stepwise context 112 --step 4.2
```

Omit `--step` to inspect the recorded next step, falling back to the current
step. An exact ID can also inspect historical or blocked work. Exit 1 flags
recovery reasons. Exit 0 conveys no approval. Check prose prerequisites and
compare the reported metadata with the plan. Inspect actual diffs even when
paths match the checkpoint.

On older revisions or incomplete reports, follow the manual
[continuity checks](references/execution.markdown#check-continuity).
Read the issue's progress, relevant plan section and shared checks, then
compare the branch, HEAD, staged, unstaged and non-ignored untracked work
with the last confirmed checkout. Use [recovery](references/recovery.markdown)
for discrepancies. Never repair or advance progress from the report alone.

Resolve short requests against the active issue. Ask if ambiguous. Read
only the sections needed for the selected action and step. Batch independent
reads and reuse unchanged context. Refresh stale evidence and resolve
prerequisites before dependent work. Consult external sources when requested
or required for correctness.

| Request | Guidance and stopping point |
|---|---|
| Plan or replan | [Planning](references/planning.markdown) through step identity. Propose the plan for review. |
| Prepare | [Local setup](references/planning.markdown#prepare-local-artifacts) and [attribution initialization](references/attribution.markdown#initialize-issue-attribution). Stop before execution. |
| Status | [Progress fields](references/execution.markdown#record-progress). Report progress, Git discrepancies and next step. |
| Review | Compare the requested diff and evidence with the step's acceptance criteria. Report findings and gaps. |
| Verify | [Verification](references/verification.markdown). Run non-rewriting checks and report results. |
| Begin, continue, implement or revise | [Check continuity](references/execution.markdown#check-continuity), then apply the planned [checks](references/verification.markdown). |
| Finalize or last checkpoint | [Completion](references/completion.markdown) and [final verification](references/verification.markdown#select-repository-commands). |

When leaving Plan Mode after planning an issue, “Implement the plan”
authorizes setup only. Treat “implement step-by-step” the same way.
Report readiness and wait for a separate step request. Status, review,
verification requests and questions are read-only.

After compaction, lost context or a new conversation, start with
[recovery](references/recovery.markdown#identify-the-issue-and-checkout).
Recovery preserves the requested action. For status, report discrepancies
without repairing records or resuming work.
Handle [attribution changes](references/attribution.markdown#apply-attribution-overrides-and-preserve-history)
without advancing.

## Execute one step

1. Limit changes to the agreed scope. Run the required checks and inspect
   the diff. For a red checkpoint, verify the intended failure and stop
   before the fix. Investigate unexpected results and record blockers.
2. Append [sanitized evidence](references/verification.markdown#record-evidence-and-handle-failures)
   to `verification/<step>.log`. Update and validate
   `progress.toml` using the
   [progress transitions](references/execution.markdown#apply-transitions)
   and [record the confirmed checkout](references/execution.markdown#record-the-checkout).
3. For every completed step, save a UTF-8 draft in `commits/<step>.txt`
   and record the effective attribution snapshot. Use the
   [draft procedure](references/commit-messages.markdown).
   Planned verification-only steps also require a log and draft.
   Set `commit_required = false` when no tracked change needs a commit.
   Never create an empty commit to advance.
4. Briefly report the step, expected and observed results, limitations,
   draft and log paths and next eligible step. Identify skips, retries and
   unavailable checks. Show the specific assertion for a red checkpoint.
   Expand diagnostics on mismatches or when needed to prove the outcome.
   Wait for the user's next instruction.
