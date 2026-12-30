# Verify one development step

Read the step's acceptance criteria before choosing checks. Use the smallest
profile that covers the change and satisfies repository requirements. Combine
profiles when needed. For a verification-only request, use non-rewriting
checks and leave the implementation and step selection unchanged.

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

## Establish and compare results

1. **Baseline.** Record the revision, relevant local edits, commands and
   measurements before changing behavior. Reuse earlier evidence only if
   the inputs and scope still match. Identify pre-existing failures.
2. **Red.** Compare the failing test names, assertions and observed values
   with the expected failure. Check for unrelated errors, skipped tests and
   suites that never ran. Run unaffected checks separately when necessary.
   An unexpected pass also needs investigation. A verified red checkpoint
   requires evidence that the intended behavior caused the failure.
3. **Green.** Repeat the same measurement after each planned change. Compare
   results with the baseline, including cases that must remain unchanged.
   Check that the tests still run and that exclusions or suppressions have
   not hidden failures. Recheck after any corrections.

Respect the review boundary between planned steps. A successful red checkpoint
does not authorize starting the green step.

### Example from #105

At step 4, the new ternary check failed at 117 locations. An independent
syntax-tree scan matched every reported location and excluded 10 expressions
inside comprehensions or generators. The other 278 distribution tests and
97 automation tests passed independently. This satisfied the red checkpoint.

After step 5, the same check reported zero violations and the 10 exempt
expressions were unchanged. All 376 tests passed during final verification.
Use the current issue's measurements when applying this procedure elsewhere.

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

Save commands, exit statuses, expected and observed outcomes, and relevant
diagnostics in the issue's `verification/<step>.log`. Keep prior evidence
when rerunning checks. Capture the command's exit status before filtering
output. Exclude credentials and sensitive data. Read summaries first and
inspect detailed output only as needed.

Record the profile, relative log path and relevant measurements in the
step's verification table in `progress.toml`. For read-only requests,
report findings without writing artifacts.

Investigate unexpected failures within scope. If unresolved, record
`verification-failed` and the discrepancy. If a prerequisite prevents
verification, record `blocked` and explain what is missing. Report skipped
or unavailable checks, environment overrides, retries and their effect on
confidence. Never count an unexecuted check as passing.
