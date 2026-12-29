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

**Stop for human review after one step.** Approval of a plan alone does
not authorize implementation of every step.

## Identify the requested action

For planning, replanning, preparation or step-by-step initialization, read
[Planning and preparation](references/planning.markdown).

Resolve the issue from the request or the active workflow. Ask which issue
to use if the context is ambiguous. Honor the current collaboration mode.
In read-only mode, describe pending writes and leave the files unchanged.

- **Plan or replan** — Propose ordered steps with prerequisites, acceptance
  criteria and checks. Preserve completed step IDs.
- **Prepare** — Save the agreed specification and plan and initialize progress
  and [issue attribution](references/commit-messages.markdown#initialize-issue-attribution).
  For "implement step-by-step", establish the workflow,
  prompt the user to begin the first pending step and stop.
- **Begin or continue** — On resumption or conflicting evidence, follow
  [Recovery and continuation](references/recovery.markdown). Resume an
  interrupted step first or execute one eligible pending step in plan order.
  For a numbered request, execute only the named step. Treat IDs such as
  `4.10` as strings. If a step groups separate review checkpoints, clarify
  which one to run.
- **Status, review or verify** — Report progress, findings or check results.
  Keep status read-only. Leave implementation changes for an explicit request.
- **Revise** — Correct and reverify the specified step without advancing.
- **Finalize** — Check the entire issue against its acceptance criteria,
  update documentation and changelogs, and run the full repository workflow.

## Execute one step

For step selection, revisions or progress updates, read
[Incremental execution and progress](references/execution.markdown).
For check selection, expected failures and evidence, read
[Verification procedures](references/verification.markdown).
For attribution changes, resets or commit drafts, read
[Commit messages](references/commit-messages.markdown).

1. Use the repository's local issue directory, `var/issues/<issue-number>/`.
   Read `progress.toml` and the relevant portions of `plan.markdown` and
   `issue.markdown`. Load only the supporting guidance and evidence needed
   for the current action.
2. Reconcile the recorded state with the branch, recent commits and working
   tree. Check prerequisites and preserve user changes. Resolve conflicting
   evidence before repeating work or overwriting artifacts.
3. Make only the agreed changes. Run the step's checks and review the diff.
   For a red checkpoint, verify the intended failure and stop before fixing
   it. Investigate unexpected failures and record unresolved blockers.
4. Save verification evidence in `verification/<step>.log`. For each completed
   step, save a commit draft in `commits/<step>.txt` using the effective
   attribution. Update `progress.toml` with the result and attribution snapshot.
   Verification-only work can complete without a Git commit.
5. Report the outcome, limitations, artifact paths and next eligible step.
   Wait for the user's next instruction. Obtain authorization before staging,
   committing, pushing, publishing, opening pull requests or modifying
   remote issues or pull requests.
