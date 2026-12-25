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
assert tag.components.script == 'Latn'
assert tag.region.code == 'US'
assert tag.region.reference.code == 'US'
assert str(tag) == 'en-US'
```

See the [rfc5646 reference guide](https://github.com/asylumfunk/python-rfc5646/blob/main/src/rfc5646/README.markdown)
and the [published documentation](https://asylumfunk.github.io/python-rfc5646/)
for usage guides and an API reference.

## Development

- Development commands reuse the editable installation in `.venv` and install
  dependencies automatically when the requirements or `pyproject.toml` change.
- Run `make venv.install` to explicitly reinstall development dependencies.
- Run `make test` for formatting, lint, and tests.
    - Run `make test.python` for both Python test suites.
        - Run `make test.python.distribution` for the distribution tests.
        - Run `make test.python.automation` for the automation tests.
    - Run `make test.format` for just the syntax formatting.
    - Run `make test.format FORMAT_CHECK_ONLY=1` to check formatting without
      changing files, or `make test FORMAT_CHECK_ONLY=1` to run all checks
      in the same mode as CI.
    - Run `make test.lint` for just the syntax linting.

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
