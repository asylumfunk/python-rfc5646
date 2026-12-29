# Planning and preparation

Use the issue directory defined in the skill entry point. Read only the
existing artifacts needed to establish the issue, decisions and current step.

## Choose the stopping point

| Request | Deliverable and stopping point |
|---|---|
| Plan | Present a numbered proposal for review. Leave files unchanged unless saving was requested. |
| Replan | Reconcile new requirements with completed work. Present changes to the remaining steps for agreement. |
| Prepare | Save the agreed specification and plan, initialize or reconcile progress, and report the artifact paths. |
| Implement step-by-step | Establish the agreed plan and local artifacts, ask the user to begin the first pending step, then wait. |

If no plan has been agreed, propose one before preparing artifacts. In
read-only mode, identify pending writes. Planning and preparation never
authorize implementation or publication.

## Establish the requirements

1. Identify the repository and issue number. Read repository guidance and
   retrieve the issue and relevant discussion when available. Compare them
   with any local specification and subsequent user decisions. If access
   fails, identify the missing evidence and use available material where
   sufficient.
2. Inspect the affected interfaces, callers, tests, dependencies and relevant
   project checks. Identify current behavior, compatibility promises and
   boundaries on changes. Distinguish observed behavior from requested changes.
3. Resolve material conflicts or choices with the user. Record assumptions
   and decisions so another conversation can reproduce the plan. Keep the
   issue's original requirements distinguishable from later clarifications.

## Specification template

Use `issue.markdown` to capture what success means. Preserve the published
body and source when available. Reuse equivalent sections already present
and append only missing context.

```markdown
# #<number> — <title>

## Source and decisions
<Reference the issue, relevant discussion, agreed clarifications and evidence gaps.>

## Objective and scope
<Describe who benefits, the requested outcome and exclusions.>

## Compatibility
<List contracts to preserve and explicitly approved behavior changes.>

## Acceptance criteria
- [ ] <Observable outcome, including relevant boundary or failure cases.>
```

## Plan template

Use `plan.markdown` to describe how to meet the requirements. Repeat the
step block for each independently reviewable unit. Map every acceptance
criterion to at least one check. Label groups separately from executable steps.

```markdown
# #<number> — <title>

## Approach
<Strategy, rationale, dependencies and assumptions.>

## Implementation sequence

### <id>. <Action and objective>

- Scope — <Changes included and work deferred to later steps.>
- Prerequisites — <Required decisions, earlier steps or baseline evidence.>
- Verification — <Specific checks or commands and the criteria they cover.>
- Expected outcome — <Observable result, including any intended failures.>
- Stop — <Evidence to report and where to pause for review.>
```

For test-first work, separate a passing baseline, demonstration of the
intended failure and implementation of the fix. Identify which unrelated
checks must stay green. Reserve a final checkpoint for acceptance review,
documentation, changelogs and the complete repository workflow.

## Preserve step identity

Follow the written order. Store IDs as strings so `4.1` and `4.10` remain
distinct. When scope changes, insert an unused ID, update prerequisites and
explain the change. Preserve completed IDs, decisions, evidence and commit
references. Keep superseded work visible in the history of the plan.

- **#100** — With `4.6.4` complete, insert `4.6.5` for Unicode locale extension
  coverage before `4.7`. Keep the transformed-source checks and their commit
  attached to `4.6.4`. Treat `4.6` as a group.
- **#105** — Step `4` verifies the style check detects 117 prohibited
  expressions, excludes 10 permitted ones and leaves unrelated tests passing.
  Stop with that evidence. Step `5` owns the refactor and the zero-violation
  check.

## Prepare local artifacts

Confirm the issue directory is ignored. Save the agreed documents and ensure
`commits/` and `verification/` exist. Initialize `progress.toml` with the issue,
branch, baseline revision, ordered step IDs, first pending step and attribution
from Codex configuration or explicit overrides. Ask only for unresolved
required values. For existing work, reconcile with Git and retain recorded
progress, historical attribution and drafts. Leave legacy artifacts in place.

For a new plan, set the issue and each executable step to `pending`. Set
`next_step` to the first eligible ID and omit `current_step` until work starts.
Follow the [progress transitions](execution.markdown#apply-transitions)
when resuming existing plans.

Before reporting readiness, parse the TOML, check that the next step exists
in the plan and verify that no issue artifacts are tracked. Report unresolved
prerequisites and the next review checkpoint.
