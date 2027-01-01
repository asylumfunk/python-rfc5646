# Incremental execution and progress

## Check continuity

For a known issue in the same conversation, use the
[context report](../SKILL.md#identify-the-requested-action) to check the
selected step and checkout together. Reuse confirmed observations and
batch only the missing or stale reads. If the report flags recovery
(exit 1), follow the [recovery procedure](recovery.markdown) before
selecting work. Never repair records or advance progress from a report alone.

On older revisions, when a report is incomplete or when a targeted batch
already supplies the facts, apply the same checks manually. Read the issue's
`progress.toml`, relevant plan section and shared checks. Get the revision
with `git rev-parse HEAD` and the branch and paths with
`git --no-optional-locks status --short --branch --untracked-files=all`.

1. Match the request, issue and exact step ID. Compare the current and next
   pointers, statuses and prerequisites with the written plan order.
   Check prose requirements separately, including any required commits or
   reviews. A recorded status or an existing log alone cannot prove approval.
2. Compare the branch, HEAD and working tree with the
   [confirmed checkout](#record-the-checkout). If the branch matches and
   HEAD changed, require `git merge-base --is-ancestor <revision> HEAD`
   to succeed before inspecting `git log --oneline <revision>..HEAD` and
   relevant patches. Check individual commits even when the net diff is empty.
   Switch to recovery on failure or incomplete history.
3. Inspect relevant `git diff --cached`, `git diff` and non-ignored
   untracked files against the recorded work. The same path and status
   can hide new edits. Account for both committed and remaining changes
   before deciding what still needs work.
4. [Select one action](#select-one-action) and check its eligibility.

At any mismatch, switch to the relevant [recovery procedure](recovery.markdown)
before proceeding. This includes ambiguous identity, interrupted work,
missing or malformed records, missing evidence, unexpected commits, branch
changes and conflicting edits. Stop if uncertainty remains.

## Select one action

Follow plan order. Never sort IDs numerically or infer the next ID by
incrementing one. A request for the next step authorizes one eligible step.

- **Begin or continue** — Resume interrupted work first. Resolve blockers
  or unexpected failures before selecting the first eligible pending step.
- **Implement a named step** — Check that exact ID. Ask which child to run
  for a group. If complete, report its evidence and stop. If an earlier
  step was interrupted, report what remains and stop before executing
  either step.
- **Revise** — Correct only the requested step, repeat its checks and flag
  downstream evidence that needs rechecking.

## Check eligibility and protect the working tree

1. Compare `next_step` and any [execution metadata](#optional-execution-metadata)
   with the agreed plan. Resolve discrepancies through recovery before
   editing. Check prerequisite evidence. A verified step can suffice
   unless the plan requires a commit. Report any missing dependency
   and stop.
2. Check whether [existing evidence applies](verification.markdown#reuse-evidence)
   to the planned checks. Flag affected results when revising a step.
3. Record the start before editing. If new scope emerges, describe it for
   review before expanding the plan.

## Record progress

Update only the relevant fields and retain unrelated entries.

- `issue`, `branch` and `baseline_commit` identify the issue and starting
  checkout. Confirm later commits through Git before recording their IDs.
- Root `status` describes the workflow. `current_step` identifies active or
  last reviewed work. `next_step` is a candidate for the next request, never
  permission to execute it. Omit an unavailable pointer, including when
  blocked or when no work remains. Before starting, set only the next pointer.
- Quote step IDs in table names. Each executable step has its own `status`.
  Use `reason` for a blocker, unexpected failure or explicit skip.
  `commit_required` records whether the step has tracked changes to commit.
  A draft does not establish a commit.
- Record the verification profile, relative log path and relevant expected
  and observed results under the step. Keep issue defaults in `[attribution]`
  and snapshot the effective values and sources under each completed step.

[Example progress record](examples.markdown#progress-record)

## Record the checkout

At preparation and each authorized checkpoint, record the confirmed
checkout in a root `[checkpoint]` table in `progress.toml`. Set `revision`
to the full output of `git rev-parse HEAD`. In `working_tree`, record
`'clean'` or summarize relevant staged, unstaged and untracked paths and
changes. Reference the step log for details. Keep sensitive content out.

Update the checkpoint only after accounting for the changes. Preserve the
previous evidence in the log and leave `baseline_commit` fixed for final
review. A clean tree or matching commit proves neither verification nor
approval. For older records without a checkpoint, use the last confirmed
checkout from available evidence or [recover it](recovery.markdown#identify-the-issue-and-checkout).

## Optional execution metadata

Each step table can describe planned work. Read older records in place
and use the agreed plan for missing fields. No backfill is required.

- `profile` and `scope` name the planned [checks](verification.markdown#choose-the-evidence)
  and their [coverage](verification.markdown#choose-the-scope).
- `depends_on` lists exact prerequisite step IDs as strings.
- `files` lists affected repository-relative paths.
- `tests` lists unittest selectors accepted by `TEST_TARGETS`.

Use these fields as starting points. Follow plan order and expand selectors
when changed inputs or additional consumers require broader coverage.
On an authorized update, correct only stale fields. Preserve unrelated
entries, status, drafts, attribution and evidence. Record actual checks
and outcomes separately in the step's `verification` table.

[Example with dotted step IDs](examples.markdown#planned-checks)

## Apply transitions

| Event | Step status | Issue status and action |
|---|---|---|
| Prepare a new plan | `pending` | `pending`. Identify the first eligible step. |
| Start or resume an authorized step | `in-progress` | `in-progress`. Set the current ID and clear the next pointer during execution. |
| Missing prerequisite or unsafe overlap | `blocked` | `blocked`. Record the reason and what would unblock work. Resume the same step once resolved and authorized. |
| Unexpected check result | `verification-failed` | `verification-failed`. Record evidence, investigate and recheck within scope. Stop if unresolved. |
| Acceptance criteria met | `verified` | `awaiting-review`. Save evidence, attribution and draft. Identify the next eligible step and stop. |
| Git confirms a verified change was committed | `committed` | Record the commit without automatically advancing the workflow. |
| User explicitly omits a step | `skipped` | Record why, recheck dependencies and pause for review. |
| User requests a correction | `in-progress` | Reopen the named step. Preserve prior commits, drafts, attribution and evidence. Return to review after verification. |

A successful red step can remain `verified` with `commit_required = false`
indefinitely. After final review, mark the issue `verified` when its
acceptance criteria are met and omit `next_step`.

[Close the checkpoint](../SKILL.md#execute-one-step) after verification.
