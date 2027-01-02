# Local verification costs

[Phase J.1](https://github.com/asylumfunk/python-rfc5646/issues/137)
compares Phase A (`5b813ea`) with `89e12f2`. These are local process
measurements. They exclude provisioning, agent sessions and human review.

## Results

**Selecting two files and 28 tests saved 53.09 seconds per edit**
(97.9% of elapsed time). This exceeds the 30–70% localized feedback
goal by checking less work. Running the same module on both revisions
showed no consistent improvement. Full verification took 22.05 seconds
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
