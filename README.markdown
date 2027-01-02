# rfc5646

Full Python support for
[RFC 5646](https://www.rfc-editor.org/info/rfc5646/)
language/locale identification and parsing

## Features

- Validates and canonicalizes RFC 5646 language/locale tags
- Supports Unicode locale (`u`) and transformed content (`t`) extensions
- Provides full-listing support for language/locale tags and codes
  within:
    - IANA Subtag Registry
    - Countries/Regions
        - ISO 3166-1
        - ISO 3166-2
        - ISO 3166-3
        - UN M49
    - Languages
        - ISO 639-1
        - ISO 639-2
        - ISO 639-3
        - ISO 639-5
    - Scripts
        - ISO 15924
        - Unicode CLDR

## Installation

```sh
python -m pip install rfc5646
```

## Use

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-Latn-US')
assert tag.is_valid
assert tag.language.code == 'en'
assert tag.script.code == 'Latn'
assert tag.region.code == 'US'
assert str(tag) == 'en-US'
```

See the [rfc5646 reference guide](https://github.com/asylumfunk/python-rfc5646/blob/main/src/rfc5646/README.markdown)
and the [published documentation](https://asylumfunk.github.io/python-rfc5646/)
for usage guides and an API reference.

## Development

- Development commands reuse the editable installation in `.venv` and install
  dependencies automatically when the requirements or `pyproject.toml` change.
- Run `make venv.install` to explicitly reinstall development dependencies.

### Working through an issue

When working with an agent, use the
[issue-drafting skill](.agents/skills/issue-drafting/SKILL.md) to put
reviewable steps, acceptance criteria and checks in the issue. Choose
one step by its ID. The agent implements and verifies that step, uses
the [commit-drafting skill](.agents/skills/commit-drafting/SKILL.md)
to save a message in `var/issues/<number>/commits/<step>.txt` and stops
for review. Authorize staging, committing and remote changes separately.
Select the next step explicitly. No separate plan, progress file or
workflow migration is required.

### Development checks

Make sets `PYTHONPYCACHEPREFIX` to the absolute path of `var/pycache/`
in this checkout, overriding the shell setting for its recipes. Python
tests can populate the cache. Commands using `-B`, including documentation
and release commands, can read cached bytecode but do not write it.
If a same-size edit within one second appears to be missing from a test
run, clear `var/pycache/` and rerun the tests.

`make test` formats source, runs lint, then runs the distribution and
automation suites in order. `make test.check` runs the same checks without
rewriting source, equivalent to `make test FORMAT_CHECK_ONLY=1` in CI.
Both commands stop at the first failed stage.

| Make target | Checks | Optional selectors |
|---|---|---|
| `test`, `test.check` | Formatting, lint and Python tests | `TEST_FILES`, `TEST_TARGETS` |
| `test.format` | Format files or check with `FORMAT_CHECK_ONLY=1` | `TEST_FILES` |
| `test.lint` | Ruff lint | `TEST_FILES` |
| `test.python` | Both suites or selected tests | `TEST_TARGETS` |
| `test.python.distribution` | Full distribution suite | None |
| `test.python.automation` | Full automation suite | None |

The selectors work independently. Omit `TEST_FILES` to check all of
`src/` with Ruff. Omit `TEST_TARGETS` to run both Python suites.
To narrow both checks in one command, combine the selectors.

```sh
make test.check \
    TEST_FILES="src/rfc5646/subtag/variant.py src/rfc5646/tests/test_subtag_variant.py" \
    TEST_TARGETS=rfc5646.tests.test_subtag_variant
```

Use focused checks for feedback while editing. For final verification,
unset both selectors and run `make test` from the repository root.
Review any formatting changes. Run `make test.format FORMAT_CHECK_ONLY=1`
to confirm formatting without further edits and `make docs.build` to
check documentation. See the [verification report](.github/workflows/verification.markdown)
for timings and the limits of focused checks.

### Select files for Ruff

`test.format` and `test.lint` check all of `src/` when `TEST_FILES` is
omitted or blank. Pass one file or directory, or a whitespace-separated
list of paths. Relative paths start at the repository root. Absolute paths
also work. Each path is literal, including `@list`, `-` and glob characters.
Paths containing whitespace are unsupported.

`make test.lint` reports violations without applying fixes, even when
Ruff's `fix` or `fix-only` setting is enabled.

Single-quote the assignment to keep the shell from expanding special
characters, as in `make test.lint 'TEST_FILES=src/$first.py'`. The selection
leaves Python test discovery unchanged.

```sh
make test.format TEST_FILES=src/rfc5646/subtag/variant.py
make test.lint TEST_FILES=src/rfc5646/subtag/
make test.format FORMAT_CHECK_ONLY=1 \
    TEST_FILES="src/rfc5646/subtag/variant.py src/rfc5646/tests/test_subtag_variant.py"
```

### Select Python tests

Pass `TEST_TARGETS` to `make test.python` to run one verbose unittest
invocation. Use an importable Python file, dotted module, class or method.
Make passes each selector literally to unittest. Single-quote a
whitespace-separated list to combine selectors from either suite.
Individual selectors cannot contain whitespace. Directory discovery is
available through the suite targets.
For automation tests, use a path relative to the repository root or a
dotted name starting with `automation.tests`.

```sh
make test.python TEST_TARGETS=src/automation/tests/test_workflows.py
make test.python TEST_TARGETS=automation.tests.test_workflows
make test.python TEST_TARGETS=rfc5646.tests.test_subtag_variant
make test.python TEST_TARGETS=rfc5646.tests.test_subtag_variant.VariantSubtagTests
make test.python TEST_TARGETS=rfc5646.tests.test_subtag_variant.VariantSubtagTests.test_renders_variant_preferred_value
make test.python TEST_TARGETS="src/rfc5646/tests/test_subtag_variant.py src/automation/tests/test_workflows.py"
```

Check the reported names and count. Overlapping selectors can run the
same test more than once. An importable module can contain zero tests,
and the exit status for an empty run varies by Python version.

Omit `TEST_TARGETS` or leave it empty to discover both suites in order.
`test.python.distribution` and `test.python.automation` always discover
their entire suite. `TEST_FILES` affects only Ruff.

## Updates

- Run `make refresh` to update packaged data.
    - Run `refresh.data` for just the reference snapshots.
        - or `make refresh.data DATA_ARGS=--help` to see options.

`make refresh.data` is run automatically monthly;
any changes create a pull request.


## Releases

See the [changelog](https://github.com/asylumfunk/python-rfc5646/blob/main/CHANGELOG.markdown)
for changes in each release.

See the [release guide](https://github.com/asylumfunk/python-rfc5646/blob/main/.github/workflows/README.markdown)
for local checks, manual uploads, and tag-triggered publishing.

## Licensing

Project code is licensed under AGPL-3.0-only.

Bundled datasets retain their own terms.
See the [data licensing audit](https://github.com/asylumfunk/python-rfc5646/blob/main/LICENSES/README.markdown)
for sources and notices.
