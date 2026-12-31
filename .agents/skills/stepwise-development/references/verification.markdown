# Verify one development step

Read the step's acceptance criteria and planned checks. A profile explains
why a check runs. Its scope describes how much it covers. Combine profiles
when needed. See the
[action rules](../SKILL.md#identify-the-requested-action).

## Choose the evidence

| Profile | Checks and evidence |
|---|---|
| `documentation` | Review the diff, including new files. Check whitespace, links and examples. Validate changed skill metadata or build affected API documentation as applicable. |
| `formatting` | After the last edit, confirm the formatter would change nothing and run the linter separately. |
| `unit` | Run the affected tests, including boundary and failure cases, plus relevant static checks. |
| `integration` | Exercise the affected components together and check their shared contracts. Record which suites ran. |
| `red` | Identify the intended failure and verify unaffected checks still pass. Stop before the fix. |
| `green` | Repeat the failing checks on the changed code. Confirm the intended behavior and run relevant regression tests. |
| `final` | Run the complete repository workflow, review the full diff against the acceptance criteria and account for every earlier failure. |

## Choose the scope

Choose the smallest scope that covers the affected behavior, its consumers
and the acceptance criteria. Plan each check separately. For example, a
`green` step can repeat a focused regression and run component checks.

| Scope | Default use | Coverage |
|---|---|---|
| `focused` | Reproduce or iterate | Selected methods or classes |
| `component` | Complete a localized change | Affected modules |
| `integration` | Change a shared contract | Related components and consumers |
| `distribution` | Change widely shared library behavior | `make test.python.distribution` |
| `automation` | Change tooling | `make test.python.automation` |
| `full` | Finalize or run CI | Unfiltered `make test` |

Trace shared dependencies before narrowing coverage. Expand the planned
checks if other consumers surface, acceptance criteria change or results
are unexpected. Explain the change in the evidence. If the affected set
is uncertain, run the relevant suites in full. Keep required unaffected
checks and use full scope for CI and finalization.

For example, check that an empty private-use collection omits the singleton:

```sh
make test.python TEST_TARGETS=rfc5646.tests.test_subtag_private_use.PrivateUseCollectionTests.test_empty_collection_omits_singleton
```

For a component edit, check both changed paths and the whole module:

```sh
make test.check \
    TEST_FILES="src/rfc5646/subtag/private_use.py src/rfc5646/tests/test_subtag_private_use.py" \
    TEST_TARGETS=rfc5646.tests.test_subtag_private_use
```

If a change also affects whole-tag replacement, include its consumer tests:

```sh
make test.python TEST_TARGETS="rfc5646.tests.test_subtag_private_use rfc5646.tests.test_subtag_whole_tag"
```

## Reuse evidence

Reuse a successful run for a planned check only when the evidence
establishes all three conditions.

- Relevant inputs match, including working tree edits, tests, data and
  shared dependencies.
- The environment and check behavior match, including interpreter, tools,
  configuration and options.
- The run covered the same acceptance criteria and every required case
  with the expected outcome. A broader run qualifies when its output
  confirms that coverage, including any required isolation or ordering.

Investigate missing cases, skips and incomplete runs. If equivalence is
uncertain, run the check. After corrections or formatter edits, rerun
affected checks. Always perform required fresh runs, including CI and
final verification.

Label reused evidence in the current log. Cite the original log and
specific attempt, identify the covered checks and explain the match.
Report new runs separately. Never assign a fresh pass to a command that
did not run.

## Establish and compare results

1. **Baseline.** Record the revision, relevant local edits, commands and
   measurements before changing behavior. Identify pre-existing failures.
2. **Red.** Save the failing test IDs, assertions and expected and observed
   values. Verify the intended behavior caused each failure. Reject an
   unexpected pass or a matching failure count with the wrong assertion.
   Investigate unrelated errors, skips and suites that never ran. Run
   unaffected checks separately when necessary.
3. **Green.** Rerun the recorded red cases on the corrected code. Compare
   the same assertions and values with the red log. Confirm the fix explains
   the pass and no exclusions or suppressions hid failures. Check unaffected
   behavior against the baseline.

[Red and green example](examples.markdown#red-and-green)

## Select repository commands

Use the project's documented targets from the repository root. In this
repository, distinguish checks from commands that can modify source files.

- `git diff --check` checks unstaged tracked changes. Include staged changes
  with `git diff --cached --check` and inspect untracked additions separately.
- `make test.format` rewrites Python files. Use it only when formatting is
  in scope and existing edits are protected.
- `make test.format FORMAT_CHECK_ONLY=1` checks formatter compliance without
  rewriting source. Run it after the final Python edit, even if lint passed.
- `make test.lint` runs Ruff's lint checks independently.
- `make test.python` runs distribution tests followed by automation tests.
  If the first suite fails, run `make test.python.automation` separately
  when that evidence is needed.
- Use `make test.python TEST_TARGETS="..."` for specific files, dotted
  modules, classes or methods. Use repository-relative file paths for
  automation tests. Before accepting evidence, compare the verbose test
  names and count with the expected selection. Account for repeated tests
  from overlapping selectors and check skips. Reject zero tests or missing
  names even if the command succeeds. Both suite-specific targets always
  run full discovery.
- `make test.check` runs formatting checks, lint and Python tests without
  rewriting source, equivalent to `make test FORMAT_CHECK_ONLY=1`. Use
  `TEST_FILES` for Ruff paths and `TEST_TARGETS` for unittest selectors.
  Each omitted selector retains full coverage for its checks.
- Run `make test` without selectors at finalization. Review any formatter
  changes and verify the resulting diff before reporting success.

## Record evidence and handle failures

For read-only requests, inspect results in memory and report without
writing logs, drafts or progress.

Record relevant inputs and environment details alongside each run. Capture
each command's own exit status before filtering output. In a batch, keep
each result separate. A successful filter or later command cannot establish
that an earlier check passed.

Remove credentials and sensitive data before displaying or saving anything.
Append the command, expected and observed results, exit status and complete
sanitized output from both streams to the [step log](../SKILL.md#execute-one-step).
Preserve every attempt. Summarize from that evidence, checking test counts,
skips and assertions before reporting success.

Record the profile, relative log path and relevant measurements in the
step's verification table in `progress.toml`. Use the optional `scope` field
for a single scope. For mixed scopes, identify each in the log alongside
its command. Existing records without scope remain valid.

Explain retries, overrides, skips and unavailable checks, including their
effect on confidence. Never count an unexecuted check as passing.

Investigate unexpected results within scope. Record `verification-failed`
for unresolved discrepancies or `blocked` for missing prerequisites.
Include the reason and what remains to be checked.
