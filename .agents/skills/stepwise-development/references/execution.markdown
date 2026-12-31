# Incremental execution and progress

## Select one action

Follow plan order. Never sort IDs numerically or infer the next ID by
incrementing one. A request for the next step authorizes one eligible step.

- **Begin or continue** — Resume interrupted work first. Resolve blockers
  or unexpected failures before selecting the first eligible pending step.
- **Implement a named step** — Check that exact ID. Ask which child to run
  for a group. If complete, report its evidence and stop.
- **Revise** — Correct only the requested step, repeat its checks and flag
  downstream evidence that needs rechecking.

## Check eligibility and protect the working tree

1. Confirm prerequisites from the plan and evidence. A verified prerequisite
   can suffice before commit unless the plan requires a commit. Report any
   missing dependency and stop.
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
