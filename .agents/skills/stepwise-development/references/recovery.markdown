# Recover and continue an issue

Use this procedure when resuming after an interruption, context compaction
or a new conversation, and whenever the plan, progress and checkout disagree.
Apply the [workflow safeguards](../SKILL.md#workflow-safeguards) during recovery.

## Identify the issue and checkout

1. Use the requested issue number. For a short request such as `Continue.`,
   compare the active conversation, branch and candidate progress records.
   If multiple issues remain plausible, ask which one to resume. A directory's
   modification time alone cannot establish the active issue.
2. Read the relevant parts of `issue.markdown`, `plan.markdown` and
   `progress.toml` in the local issue directory. Check the issue number,
   branch, baseline revision, recorded step IDs and prerequisites. Follow
   the agreed plan order even if the saved next pointer differs.
3. Inspect `git status --short --branch --untracked-files=all`,
   `git diff --cached` and `git diff` for relevant paths. Identify staged,
   unstaged and untracked work before deciding what remains. Respect ignored
   paths. A clean working tree alone cannot establish completion.
4. If the branch differs, check for a rename or shared history. If the
   intended checkout remains uncertain, ask before switching branches or
   changing the recorded branch. Leave an ongoing merge or rebase intact.

## Match commits to steps

If the checkpoint revision is missing or no longer an ancestor, history
is incomplete, or the branch changed, suspend incremental comparison.
Recover the last reliable point from the issue baseline, logs and available
history. Keep the old checkpoint intact until the discrepancy is resolved.

Use Git to establish what was committed. Inspect candidate changes with
`git log` and `git show`, comparing paths, actual changes and acceptance
criteria. Treat subjects, prompt trailers and saved drafts as search hints.
A manual commit can cover several steps, or only part of one.

- Check whether a recorded commit is on the current history with
  `git merge-base --is-ancestor <commit> HEAD`. Distinguish a negative
  result from an unavailable object or incomplete history. Check whether
  later changes reverted or superseded the work.
- After an amendment or rebase, compare the old and current changes.
  When both ranges are available, `git range-diff` can help identify
  replacements. Inspect the resulting files and tests before accepting a
  match. Preserve the old revision in the recovery evidence when updating
  a confirmed commit reference. Recheck any changed behavior.
- If the evidence is inconclusive, identify the unresolved step and ask
  before repeating work or replacing a reference. Never rewrite history
  to make it agree with the progress record.

For a partial commit, compare its hunks with the outstanding edits and
the step criteria. Preserve completed work and resume only confirmed gaps.
If a revert removed verified behavior, flag the affected evidence for
review. Stop on uncertain ownership, even when the path was already dirty.

## Recover the checkpoint

Before relying on prior results, [check evidence against the current inputs
and requirements](verification.markdown#reuse-evidence). Preserve outdated
results as history and identify checks that need a new run.

| Evidence | Decision |
|---|---|
| Interrupted step with partial edits | Separate completed work from remaining criteria. Resume only the unfinished portion when safe. Preserve edits of uncertain ownership and ask about overlaps. |
| Draft exists without a matching commit | Inspect the checkout and verification evidence. Retain a verified result when supported. Leave the commit unconfirmed. |
| Verified step with no tracked changes | Keep the recorded review decision, log and outcome, including expected failures. No empty commit is needed. |
| Manual commit matches the step | Record the confirmed revision on an authorized update. Independently check whether the verification evidence still applies. |
| Missing, malformed or stale progress | Reconstruct supported fields from the agreed plan, Git and relevant logs. Preserve the original record before replacing damaged data. Leave unknown decisions unresolved. |
| Missing specification or plan | Consult available issue discussion and prior artifacts. Confirm any unresolved scope, step IDs or ordering before continuing. |
| Revised plan | Retain completed IDs and historical evidence. Recalculate eligibility from the revised prerequisites. Flag checks invalidated by changed inputs. |

Read legacy artifacts in place where permitted. Never migrate them without
an explicit request. Keep historical attribution, pending overrides and
review decisions when repairing progress. Git alone cannot recover all of
these fields. Avoid inferring approval or a successful check from a commit.

## Resume one step

For an authorized continuation, reconcile only confirmed discrepancies and
validate the updated TOML. Report material repairs and remaining uncertainty.
If there is a blocker or unexpected failure, address it within the current
scope or stop with the reason. Never bypass an interrupted step by selecting
a later pending one.

With the checkout reconciled, [select one action](execution.markdown#select-one-action)
within the original request. If no work remains, report the final state.
