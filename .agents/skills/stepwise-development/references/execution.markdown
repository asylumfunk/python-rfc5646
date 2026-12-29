# Incremental execution and progress

## Select one action

Resolve short requests such as `Continue.` or `Implement step 4.6.5.` against
the active issue. If several issues or steps fit, ask which one the user
means before writing anything. Use the agreed plan order, including nested
steps. Never sort IDs as numbers or assume the next ID by incrementing one.

| Request | Scope and stopping point |
|---|---|
| Begin | Start the first eligible pending step and stop for review. |
| Continue | Reconcile progress first. Resume interrupted work if safe, otherwise take one next eligible step. Surface unresolved failures or blockers before advancing. |
| Implement step 4.6.5 | Check that exact step's prerequisites. If the ID names a group, ask which child to execute. If already complete, report the evidence and stop. |
| Status | Report recorded progress, Git discrepancies and the next step without writing files. |
| Review | Compare the requested work with its acceptance criteria. Report findings without editing or advancing. |
| Verify | Run non-rewriting checks and report results. Leave implementation and step selection unchanged. |
| Revise step 3 | Correct only that step, repeat its checks and stop. Flag any downstream evidence that needs rechecking. |

A question about completed work authorizes an explanation. Wait for an
implementation or revision request before changing the work. A request for
the next step suffices to leave a review checkpoint if prerequisites hold.

## Check eligibility and protect the working tree

1. Match the issue and branch to the plan and progress record. Inspect Git
   history, staged and unstaged changes, and non-ignored untracked files.
   Identify existing edits before running commands that could rewrite files.
2. Confirm prerequisites from the plan and evidence. A verified prerequisite
   can be sufficient before commit unless the plan requires a commit. If the
   requested step depends on missing work, report the dependency and stop.
3. Preserve existing edits, index contents and local artifacts. Limit writes
   to the selected scope. If changes overlap and cannot be separated safely,
   ask how to reconcile them. Never reset, stash or discard work to obtain
   a clean baseline.
4. Record the start, execute the bounded change, compare checks with expected
   outcomes and inspect the resulting diff. If new scope emerges, describe
   it for review before expanding the plan.

## Record progress

Keep `progress.toml` in the local issue directory. Update only the relevant
fields, retain unrelated entries and validate the TOML after writing.
In read-only mode report proposed updates without persisting them.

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

This excerpt shows a successful verification-only checkpoint from #105.
The issue awaits review while the step itself is verified.

```toml
issue = 105
branch = 'style/ternary'
baseline_commit = 'c5fa7f1'
status = 'awaiting-review'
current_step = '4'
next_step = '5'

[attribution]
model = 'gpt-6.3-astra'
reasoning_effort = 'medium'
model_source = 'configuration'
reasoning_effort_source = 'configuration'

[steps.'3']
status = 'committed'
commit = '7b1c275'
commit_required = true

[steps.'4']
status = 'verified'
commit_required = false

[steps.'4'.verification]
profile = 'red'
log = 'verification/4.log'
expected_failures = 1
actual_failures = 1
passing_tests = 375
violations = 117
exemptions = 10

[steps.'4'.attribution]
model = 'gpt-6.3-astra'
reasoning_effort = 'medium'
model_source = 'configuration'
reasoning_effort_source = 'configuration'

[steps.'5']
status = 'pending'
```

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

For a red checkpoint, confirm the intended failures and unaffected checks.
Matching failure counts alone are insufficient. A successful red step can
remain `verified` with `commit_required = false` indefinitely. Never create
an empty commit to advance. After final review, mark the issue `verified`
when its acceptance criteria are met and omit `next_step`.

## Close the checkpoint

Save the log and draft under the exact step ID, including for verification-only
steps. Keep historical files intact on corrections. Report the step, outcome,
expected versus observed results, limitations, artifact paths and next eligible
step. Stop for review. Staging, committing and remote changes each require
authorization.
