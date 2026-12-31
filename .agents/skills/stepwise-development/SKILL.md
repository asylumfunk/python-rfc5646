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

For planning, replanning, preparation or step-by-step initialization, read
[Planning and preparation](references/planning.markdown).

Resolve the issue from the request or the active workflow. Ask which issue
to use if the context is ambiguous.

- **Plan or replan** — Propose ordered steps with prerequisites, acceptance
  criteria and checks. Preserve completed step IDs.
- **Prepare** — Save the agreed specification and plan and initialize progress
  and [issue attribution](references/commit-messages.markdown#initialize-issue-attribution).
  For "implement step-by-step", establish the workflow,
  prompt the user to begin the first pending step and stop.
- **Begin or continue** — On resumption or conflicting evidence, follow
  [Recovery and continuation](references/recovery.markdown). Resume an
  interrupted step first or execute one eligible pending step in plan order.
  For a numbered request, execute only the named step. If an ID names a
  group, ask which checkpoint to run.
- **Status, review or verify** — Report progress, findings or check results.
  Keep these requests read-only and use non-rewriting checks.
- **Revise** — Correct and reverify the specified step without advancing.
- **Finalize** — For a finalization request or the last planned checkpoint,
  follow [Finalize an issue](references/completion.markdown).

## Execute one step

For step selection, revisions or progress updates, read
[Incremental execution and progress](references/execution.markdown).
For check selection, expected failures and evidence, read
[Verification procedures](references/verification.markdown).
For attribution changes, resets or commit drafts, read
[Commit messages](references/commit-messages.markdown).

1. Limit changes to the agreed scope. Run the required checks and inspect
   the diff. For a red checkpoint, verify the intended failure and stop
   before the fix. Investigate unexpected results and record blockers.
2. Append evidence to `verification/<step>.log`. Update and validate
   `progress.toml` using the
   [progress transitions](references/execution.markdown#apply-transitions).
3. For every completed step, save a UTF-8 draft in `commits/<step>.txt`
   and record the effective attribution snapshot. Follow the
   [draft rules](references/commit-messages.markdown#choose-the-draft-path)
   for corrections. Planned verification-only steps also require a log
   and draft.
   Set `commit_required = false` when no tracked change needs a commit.
   Never create an empty commit to advance.
4. Report the step, expected and observed results, limitations, log and draft
   paths and next eligible step. Wait for the user's next instruction.
