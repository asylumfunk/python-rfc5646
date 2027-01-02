# Local verification costs and agent context

[Phase J](https://github.com/asylumfunk/python-rfc5646/issues/137)
compares Phase A (`5b813ea`) with `89e12f2`. The local timings exclude
provisioning, agent sessions and human review. [Agent context](#agent-context)
is evaluated separately.

## Results

**Selecting two files and 28 tests saved 53.09 seconds per edit**
(97.9% of elapsed time) compared with a full check on J. This measures
the effect of selecting less work. Phase A's original 1.216 s edit
batch included a 29th test, a whitespace check and agent dispatch.
Neither comparison establishes the original 30–70% reduction for that
batch. Running the same module on both revisions showed no consistent
improvement. Full verification took 22.05 seconds
longer (68.8%). Almost all of that increase was in the expanded automation
suite. These timings cannot isolate the cost of any individual change.

Times in seconds show A / J except for the focus row, which shows full /
focused on J. Negative savings mean more time. An asterisk marks pairs
whose differences changed sign. A displayed MAD of 0.0% is rounded.

### Elapsed time

| Metric | First pair | Warm medians | Seconds saved ± MAD | % saved ± MAD |
| --- | ---: | ---: | ---: | ---: |
| format* | 0.077 / 0.198 | 0.079 / 0.085 | -0.003 ± 0.011 | -4.4 ± 14.3 |
| lint* | 0.098 / 0.100 | 0.095 / 0.084 | 0.008 ± 0.011 | 8.2 ± 11.5 |
| module* | 0.993 / 0.962 | 1.003 / 1.011 | 0.004 ± 0.016 | 0.4 ± 1.6 |
| distribution | 12.647 / 13.046 | 12.760 / 12.525 | 0.219 ± 0.055 | 1.7 ± 0.4 |
| automation | 18.989 / 41.656 | 18.886 / 40.997 | -22.052 ± 0.186 | -116.8 ± 2.5 |
| python | 31.730 / 54.152 | 31.838 / 53.804 | -21.966 ± 0.132 | -69.0 ± 0.2 |
| full | 31.904 / 54.418 | 32.108 / 54.118 | -22.045 ± 0.206 | -68.8 ± 0.6 |
| focus | 54.279 / 1.099 | 54.137 / 1.107 | 53.089 ± 0.074 | 97.9 ± 0.0 |

### User and system CPU combined

| Metric | First pair | Warm medians | Seconds saved ± MAD | % saved ± MAD |
| --- | ---: | ---: | ---: | ---: |
| format* | 0.189 / 0.328 | 0.181 / 0.192 | -0.006 ± 0.010 | -3.7 ± 5.6 |
| lint* | 0.192 / 0.208 | 0.194 / 0.183 | 0.008 ± 0.015 | 3.9 ± 7.6 |
| module* | 0.992 / 0.962 | 1.002 / 1.010 | 0.004 ± 0.016 | 0.4 ± 1.6 |
| distribution | 12.626 / 13.037 | 12.745 / 12.509 | 0.219 ± 0.048 | 1.7 ± 0.4 |
| automation | 20.121 / 44.825 | 20.031 / 44.124 | -24.030 ± 0.172 | -120.0 ± 2.2 |
| python | 32.820 / 57.285 | 32.972 / 56.981 | -24.009 ± 0.095 | -72.8 ± 0.0 |
| full | 33.231 / 57.750 | 33.465 / 57.493 | -24.070 ± 0.215 | -72.0 ± 0.6 |
| focus | 57.656 / 1.131 | 57.516 / 1.138 | 56.436 ± 0.074 | 98.0 ± 0.0 |

Phase A originally recorded warm elapsed medians of 1.022 s for the
module and 31.540 s for full verification. The comparisons above use
fresh pairs on the same host. The historical runs did not reset caches.

[Phase I](https://github.com/asylumfunk/python-rfc5646/issues/123)
measured individual changes separately. A warm checkout bytecode cache
saved 0.68 s (1.8%) on automation against an already populated user cache.
Reusing pristine Git fixtures saved 3.061 s in the pull request test class
across ten pairs. Those effects overlap with other changes here and cannot
be added together. Ruff caching and skipping repeated environment checks
were deferred.

## What ran

Ruff's format check covered 64 files in A and 72 in J. The distribution
suite retained all 308 IDs in order, including the same 28 private-use
tests. Automation grew from 97 to 152 tests. Prefixing A's discovery IDs
with `automation.tests.` matches 89 directly. Eight old IDs disappeared
and 63 appeared, a net increase of 55. The table traces the eight by
behavior. Method names omit `test_`.

| Phase A method | Where to look in J |
| --- | --- |
| `ambiguous_creation_failure` | Same method in `test_github.GitHubTests` |
| `open_pr_reuses_existing_pull_request` | Same method in `test_github.GitHubTests` |
| `empty_api_results_and_failures` | `GitHubTests.empty_lookup_creates_once` and `api_errors_stop_creation` |
| `integration_descriptions_on_reuse_and_recovery` | `GitHubTests.recovery_preserves_manual_description` and `PullRequestTests.reuses_integration_pr_and_preserves_manual_edits` |
| `push_branch_preserves_lease_and_atomic_tag` | `GitPushTests.push_without_lease`, `create_branch_from_prepared_commit` and `update_branch_and_tag_atomically` |
| `integration_rechecks_local_changes_before_checkout` | `PullRequestTests.integration_rechecks_local_changes_before_merge` on the selected branch |
| `git_predicate_distinguishes_command_errors` | `GitCommandTests.predicate_status` |
| `git_uses_ci_credentials_for_remote_operations` | `GitCommandTests.remote_credentials` |

The shared GitHub tests exercise the new lookup and creation paths.
They do not repeat every old integration-specific API assertion.
Identity matches and successful outcomes alone cannot establish identical
assertion coverage after refactoring.

All 106 timed commands passed without skips or unexpected outcomes.
Each full run executed 405 tests in A or 460 in J. The first pair for
each workload is excluded from the warm statistics.

In a disposable J checkout, insert a formatted `self.fail('fixture failure')`
in a selected test, run the focused command below and restore the test.
The selected failure returned Make status 2 and the rerun passed.
An invalid `TEST_TARGETS=rfc5646.tests.nonexistent` also returned 2.
Adding `fixture_value =  1` to `src/rfc5646/__init__.py` left the focused
run green but failed the full format check. Tracked diffs were unchanged
across each check. The summary was checked against a raw pair for each
row and metric. Injecting the failure status into a copy of a sample
left the summary unchanged because the whole pair was excluded.

## Repeat locally

Use Linux, two clean local clones of the same repository and matching
development dependencies. This run used a Ryzen Threadripper 1950X,
Python 3.12.9, Git 2.48.1, GNU Make 4.4.1 and Ruff 0.17.6. The dependency
files matched, so each clone received a copy of the provisioned environment
with its editable source path adjusted and install stamp refreshed.
For a fresh setup from the repository root, use an unused directory.

```sh
mkdir -p var/comparison
git clone --quiet . var/comparison/A
git clone --quiet . var/comparison/J
git -C var/comparison/A checkout --detach 5b813ea
git -C var/comparison/J checkout --detach 89e12f2
make -C var/comparison/A venv.install
make -C var/comparison/J venv.install
```

Unset inherited selectors and Python cache overrides. Before timing,
compare `TestCase.id()` from flattened unittest discovery in each clone.
Use `-s src/rfc5646/tests -t src` for distribution, `-s src/tests` for A
automation and `-s src/automation/tests -t src` for J automation. Check
the named module separately. Run each command below as a separate process
from each clone's root, pairing the same command across revisions.

```sh
make test.format FORMAT_CHECK_ONLY=1
make test.lint
PYTHONPATH=src .venv/bin/python -B -m unittest rfc5646.tests.test_subtag_private_use
make test.python.distribution
make test.python.automation
make test.python
make test FORMAT_CHECK_ONLY=1
```

For the final pair use J alone. Measure the public check-only target
directly to include its extra Make invocation. Keep the full check for
final verification.

```sh
make test.check
make test.check \
    TEST_FILES="src/rfc5646/subtag/private_use.py src/rfc5646/tests/test_subtag_private_use.py" \
    TEST_TARGETS=rfc5646.tests.test_subtag_private_use
```

Run one workload at a time. Record the first reference then candidate
as a warm-up pair. Reverse the order for the next pair and alternate
thereafter. Collect ten more pairs for format, lint and module, three
for each other row. Leave caches in place between commands. J's Make
recipes share that checkout's `var/pycache`. The direct module command
bypasses Make and suppresses bytecode writes. First observations can
benefit from earlier commands.

Redirect each command's output to a local log. Measure elapsed seconds
with `time.perf_counter()` and subtract before from after for user and
system CPU with `resource.getrusage(resource.RUSAGE_CHILDREN)`. Add the
two CPU deltas. Exclude discovery, log analysis and Git checks. Require
zero exit, expected suite counts, plain unittest `OK` for each suite and
a clean checkout. Keep failed attempts separate and reuse only complete
valid pairs with matching revisions, environment and commands.

For each metric subtract the candidate from the reference within each
pair. Divide each difference by its own reference for percentage savings.
Report medians and the median absolute deviation (MAD) from each median.
Independent time medians can differ from the median paired difference.
Treat changes that reverse sign across pairs as inconclusive.

## Agent context

**The repository contains 56.8% fewer bytes of guidance.** The amount
an agent actually reads depends on the task, repeated reads, tool output
and the instructions supplied by its client. The static reduction cannot
establish token or quota savings.

| Files counted once | A bytes | J bytes | Reduction |
| --- | ---: | ---: | ---: |
| `AGENTS.md` | 20,937 | 20,834 | 0.5% |
| All files under `.agents/skills/` | 36,614 | 4,008 | 89.1% |
| Combined | 57,551 | 24,842 | 56.8% |

### Guidance by task

For each task count all of `AGENTS.md` once and hold the issue text
constant at 821 bytes, the size of the Phase A fixture. These common
inputs total 21,758 bytes in A and 21,655 in J. The final section of
`AGENTS.md` covers step selection and approval in both revisions
(855 bytes in A, 534 in J). It is already included in the totals.

| Task | A skill bytes | J skill bytes | A total | J total | Reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| Draft reviewable steps | 8,873 | 1,476 | 30,631 | 23,131 | 24.5% |
| Implement a selected step through commit draft | 23,185 | 2,532 | 44,943 | 24,187 | 46.2% |
| Draft a commit for completed work | 11,968 | 2,532 | 33,726 | 24,187 | 28.3% |

Count each applicable file once. These are alternative tasks and overlap.
The implementation row assumes an ordinary intermediate step without
recovery or finalization. J puts the steps in the issue, so the constant
issue size deliberately excludes any growth from embedding the plan.

- A uses `stepwise-development/SKILL.md` in each row. Under that skill's
  `references/`, add `planning.markdown` for drafting steps,
  `execution.markdown`, `verification.markdown` and `commit-messages.markdown`
  for implementation, or just `commit-messages.markdown` for a draft.
- J uses `issue-drafting/SKILL.md` for drafting steps and
  `commit-drafting/SKILL.md` for each of the other tasks.
- Separately, the A fixture's plan occupied 1,666 bytes. Its progress
  records for continuation, editing and finalization occupied 424, 678
  and 1,356 bytes respectively. These were alternative states. J requires
  neither artifact. No savings are assigned to retired actions.

Reproduce the guidance counts from Git object sizes. Add the same 821
bytes to each task on each side. No agent sessions are needed.

```sh
for revision in 5b813ea 89e12f2; do
    git ls-tree -rl "$revision" -- AGENTS.md .agents/skills/
done
```

### Observed usage in Phase A

Each series covered nine independent sessions. Matched administrative
bytes include repeated reads of skill and issue material visible in
command output. Matching was partial. Input tokens include cached input.

| Phase A measure | Series 1 | Series 2 |
| --- | ---: | ---: |
| Matched skill bytes | 215,795 | 217,689 |
| Matched issue and artifact bytes | 28,946 | 29,183 |
| Total matched administrative bytes | 244,741 | 246,872 |
| Continuation tool actions | 4 | 5 |
| Input tokens | 1,669,501 | 1,749,740 |
| Cached input tokens | 1,463,013 | 1,528,500 |
| Uncached input tokens | 206,488 | 221,240 |
| Output tokens | 12,722 | 12,619 |

Skills accounted for about 88% of matched bytes. The 40–60% context
goal used 245,806.5 matched bytes per series as its baseline. Static
file counts use a different measure. The 30–50% continuation goal used
4.5 actions per continuation. Preparing progress files, resuming from a
checkpoint and recovering those files have no equivalent in J. Neither
goal can be scored from these data. Current session time, token counts
and tool actions are unavailable. No agent sessions were replayed.

## Outcomes for #114

[The original project](https://github.com/asylumfunk/python-rfc5646/issues/114)
tracked A–I before this evaluation. The skill changes in E–G were
superseded by [#134](https://github.com/asylumfunk/python-rfc5646/pull/134).

| Phase | Outcome |
| --- | --- |
| [A](https://github.com/asylumfunk/python-rfc5646/issues/115) | Retained the original local and agent measurements as historical evidence. |
| [B](https://github.com/asylumfunk/python-rfc5646/issues/116) | Retained independent Ruff and unittest selectors and check-only verification. Full discovery remains the default. |
| [C](https://github.com/asylumfunk/python-rfc5646/issues/117) | Moved checkout tools and tests into `src/automation/`. Use `automation.release` and `automation.pull_request` through Make. |
| [D](https://github.com/asylumfunk/python-rfc5646/issues/118) | Retained shared Git and GitHub operations, leased pushes and atomic tag publication. |
| [E](https://github.com/asylumfunk/python-rfc5646/issues/119) | Replaced the old skill and its references with issue and commit drafting skills. |
| [F](https://github.com/asylumfunk/python-rfc5646/issues/120) | Retired the skill's verification scopes and evidence reuse rules. Focused Make checks remain available. |
| [G](https://github.com/asylumfunk/python-rfc5646/issues/121) | Retired automatic continuation and progress reconciliation. The user selects the next step. |
| [H](https://github.com/asylumfunk/python-rfc5646/issues/122) | The context helper and progress and draft validation prototypes stayed on a separate branch. The current workflow has no dependency on them. |
| [I](https://github.com/asylumfunk/python-rfc5646/issues/123) | Retained per-checkout bytecode caching and isolated copies of pristine Git fixtures. Automation remains the largest cost. |

Phase I deferred Ruff caching because elapsed savings were small.
Skipping environment checks missed a dependency change. Sharing syntax
trees increased memory use and combining cache assertions did not improve
the full suite. Same-size edits within a timestamp second can still
produce stale bytecode. See the [development guide](../../README.markdown#development-checks)
for recovery and the full verification commands.

The package still has zero runtime dependencies. The requirements files,
`pyproject.toml` and virtual environment setup are unchanged. No mandatory
migration was introduced. The full checks and separate approvals remain
in place. The [test mapping](#what-ran) identifies the remaining limit
on coverage claims after the API refactor.
