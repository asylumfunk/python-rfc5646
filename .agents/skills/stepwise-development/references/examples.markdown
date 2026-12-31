# Stepwise development examples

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
