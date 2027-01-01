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
   Inspect the complete change from `baseline_commit` through the working
   tree, including staged edits and relevant untracked additions. The
   incremental checkpoint never shortens this range.
3. Match each acceptance criterion to concrete evidence in the diff, tests
   or verification logs. Check compatibility, unintended behavior changes
   and scope. Record any gap and its impact.
4. Synchronize affected documentation and examples with the resulting
   behavior. Follow the repository's rules for changelog selection, release
   headings and links. Describe the delivered changes once, including any
   compatibility implications. Leave release operations for explicit requests.

## Verify the final tree

Use the [final verification profile](verification.markdown). After the last
edits, run a fresh `make test` without selectors, including formatting, lint
and all configured suites. Inspect formatter edits and recheck affected
behavior. Run unfiltered `make test.format FORMAT_CHECK_ONLY=1` to confirm
idempotence. Run additional checks required by the plan and review the final
diff for whitespace errors and accidental edits. Repeat final verification
after any further corrections.

For every earlier red checkpoint, identify the original failing assertion
and confirm it now passes for the intended reason. Check that the tests
still run, exemptions remain valid and no suppression masks the failure.
Distinguish pre-existing failures from regressions. Record commands, results,
skips, environment workarounds and limits on what the evidence establishes.

If a required check fails unexpectedly or cannot run, use the applicable
[progress transition](execution.markdown#apply-transitions). Report the
unmet criterion and what remains necessary. Leave the issue open for work.

## Record the review checkpoint

Follow the [checkpoint procedure](../SKILL.md#execute-one-step). When
no work remains, omit `next_step` and leave the issue `awaiting-review`
until final review confirms all acceptance criteria. Report any outstanding
changes or decisions.
