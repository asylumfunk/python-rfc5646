# Finalize an issue

Use this checklist for a finalization request or the plan's final checkpoint.
A status or review request alone does not authorize finalization edits.

## Account for the whole change

1. Compare the agreed issue and revised plan with the progress record. Check
   that prerequisites are satisfied, including verification-only work and
   the reasons for any skipped steps. Surface unfinished implementation
   before proceeding. Do not silently complete other steps.
2. Confirm the baseline and branch. If history has changed, follow
   [Recovery and continuation](recovery.markdown) before trusting the range.
   Inspect the complete change from the confirmed baseline through the
   working tree, including staged edits and relevant untracked additions.
   Separate unrelated user work and keep local issue artifacts out of Git.
3. Match each acceptance criterion to concrete evidence in the diff, tests
   or verification logs. Check compatibility, unintended behavior changes
   and scope. Record any gap and its impact.
4. Synchronize affected documentation and examples with the resulting
   behavior. Follow the repository's rules for changelog selection, release
   headings and links. Describe the delivered changes once, including any
   compatibility implications. Leave release operations for explicit requests.

## Verify the final tree

Use the [final verification profile](verification.markdown). Run the full
repository workflow after the last edits, including formatting, linting and
all configured suites. Run any additional checks required by the plan.
Inspect formatter changes, check formatting without rewriting and review
the final diff for whitespace errors and accidental edits. If a correction
changes the verified result, repeat the affected checks before reporting.

For every earlier red checkpoint, identify the original failing assertion
and confirm it now passes for the intended reason. Check that the tests
still run, exemptions remain valid and no suppression masks the failure.
Distinguish pre-existing failures from regressions. Record commands, results,
skips, environment workarounds and limits on what the evidence establishes.

If a required check fails unexpectedly or cannot run, use the applicable
[progress transition](execution.markdown#apply-transitions). Report the
unmet criterion and what remains necessary. Leave the issue open for work.

## Record the review checkpoint

- Save the final evidence in `verification/<step>.log`. Preserve earlier
  evidence, including expected failures.
- Prepare the [final commit draft](commit-messages.markdown) for the changes
  in this step. If verification produced no tracked change, record
  `commit_required = false` and save a verification-only draft.
- Update `progress.toml` with the final step's verification result, evidence
  path and effective attribution. Mark the successful step `verified`, set
  the issue to `awaiting-review` and omit `next_step` when no work remains.
  Validate the TOML. After final review, mark the issue `verified` if all
  acceptance criteria are satisfied. Record a commit only after Git confirms it.
- Report the delivered outcome, check results, remaining limitations and
  paths to the draft and evidence. State what remains uncommitted or awaits
  review. Stop at this checkpoint.

Local completion grants no permission to stage, commit, push, publish,
open or merge a pull request, or edit or close a remote issue. Perform
only the operations the user has authorized.
