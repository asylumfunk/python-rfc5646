# Stepwise development examples

## Review checkpoints

In a private-use rendering exercise, a draft lists adding each test,
running the module and inspecting the result as separate steps. Group
each test edit with its verification. Keep the mixed-case control separate
from the regression so the reviewer can confirm it passes before red.

Define **Module** once as
`make test.python TEST_TARGETS=rfc5646.tests.test_subtag_private_use`
(unit, component). For **Edit checks**, set `files` to the paths for the
current step and run these commands from the repository root.

- Steps 2 and 3 change only the tests. Use
  `files=src/rfc5646/tests/test_subtag_private_use.py`.
- Step 4 checks the implementation and its tests together. Use
  `files="src/rfc5646/subtag/private_use.py src/rfc5646/tests/test_subtag_private_use.py"`.

```sh
make test.format FORMAT_CHECK_ONLY=1 TEST_FILES="$files"
make test.lint TEST_FILES="$files"
git diff --check
```

Each row requires separate authorization. Stop for review at the result
in the last column before advancing. Counts belong to this exercise.

| Step | Work and checks | Result for review |
|---|---|---|
| 1 | Run Module with the seeded defect intact. | All 28 original tests pass. |
| 2 | Add the mixed-case control. Run Module and Edit checks. | `Lab7` renders as `lab7`. All 29 tests and edit checks pass. |
| 3 | Add the uppercase regression. Run Module and Edit checks. | Only the new test fails, showing `ABCDEF12` instead of `abcdef12`. The other 29 tests and edit checks pass. Leave the defect intact. |
| 4 | Remove only the faulty early return. Repeat the failing test, Module and Edit checks. | The same assertion passes, all 30 tests pass and edit checks pass. Original spelling and validation are preserved. |
| 5 | Review the diff, documentation, release notes and earlier failure. Run `make test` and `make test.format FORMAT_CHECK_ONLY=1` without selectors, then `git diff --check`. | Both suites and all checks pass. Only the two tests differ from the original revision. |

## Verification scopes

For a focused check, verify that an empty private-use collection omits
the singleton:

```sh
make test.python TEST_TARGETS=rfc5646.tests.test_subtag_private_use.PrivateUseCollectionTests.test_empty_collection_omits_singleton
```

For a component edit, check both changed paths and the whole module:

```sh
make test.check \
    TEST_FILES="src/rfc5646/subtag/private_use.py src/rfc5646/tests/test_subtag_private_use.py" \
    TEST_TARGETS=rfc5646.tests.test_subtag_private_use
```

For integration coverage, include the consumer tests when a change also
affects whole-tag replacement:

```sh
make test.python TEST_TARGETS="rfc5646.tests.test_subtag_private_use rfc5646.tests.test_subtag_whole_tag"
```

## Step identity

- **#100** — With `4.6.4` complete, insert `4.6.5` for Unicode locale extension
  coverage before `4.7`. Keep the transformed-source checks and their commit
  attached to `4.6.4`. Treat `4.6` as a group.
- **#105** — Step `4` verifies the style check detects 117 prohibited
  expressions, excludes 10 permitted ones and leaves unrelated tests passing.
  Stop with that evidence. Step `5` owns the refactor and the zero-violation
  check.

## Progress record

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

## Planned checks

This excerpt keeps the agreed order and quotes each ID so TOML treats
`4.10` as one key. The second step specifies only its prerequisite.

```toml
next_step = '4.2'

[steps.'4.2']
status = 'pending'
profile = 'unit'
scope = 'component'
files = [
    'src/rfc5646/subtag/variant.py',
    'src/rfc5646/tests/test_subtag_variant.py',
]
tests = [
    'rfc5646.tests.test_subtag_variant',
]

[steps.'4.10']
status = 'pending'
depends_on = [
    '4.2',
]
```

If `next_step` points to `4.10` while `4.2` is unfinished, check the plan
and prerequisite evidence before proceeding. A missing `depends_on`
entry cannot waive a prerequisite in the plan.

## Red and green

At step 4, the new ternary check failed at 117 locations. An independent
syntax-tree scan matched every reported location and excluded 10 expressions
inside comprehensions or generators. The other 278 distribution tests and
97 automation tests passed independently. This satisfied the red checkpoint.

After step 5, the same check reported zero violations and the 10 exempt
expressions were unchanged. All 376 tests passed during final verification.
Use the current issue's measurements when applying this procedure elsewhere.

## Commit drafts

### Single-line prompt

```text
test(style): detect ternaries outside comprehensions and generators

- Report each prohibited expression with its source location.
- Keep nested comprehensions and generator expressions exempt.

Co-authored-by: Codex <noreply@openai.com>
Model:  gpt-6.3-astra:medium
Prompt: Implement #105, step 3.
```

### Multiline prompt

```text
docs(region): consolidate region documentation

Keep the introduction short and link to the published API reference
for detailed lookup and rendering examples.

Co-authored-by: Codex <noreply@openai.com>
Model:  gpt-6.3-astra:medium
Prompt: Refactor the region documentation.
  >
  > Keep the introduction short.
  > Link to the API reference.
```
