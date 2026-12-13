# rfc5646

Python language tags and locale reference data. The standalone library
validates and canonicalizes RFC 5646 tags and provides file-backed IANA,
ISO, UN M49, and CLDR lookups.

## Installation

```sh
python -m pip install rfc5646
```

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-Latn-US')
assert tag.is_valid
assert tag.components.script == 'Latn'
assert str(tag) == 'en-US'
```

See the [locale reference guide](https://github.com/asylumfunk/python-rfc5646/blob/main/src/rfc5646/README.markdown) for
snapshots, the corpus command, and reference refresh options.

## Repository development

- Run `make venv.install` to install development dependencies.
- Run `make test` for formatting, lint, and tests.
- Run `make test.python` for just the Python test suite.

## Licensing

Project code is licensed under AGPL-3.0-only.

Bundled datasets retain their own terms.
See the [data licensing audit](https://github.com/asylumfunk/python-rfc5646/blob/main/LICENSES/README.markdown)
for sources and notices.

`rfc5646-refresh` is for maintaining reference snapshots. Its default paths
point to the package's data directory. Use the per-dataset output options
shown by `rfc5646-refresh --help` to direct writes elsewhere. Use
`rfc5646-corpus --help` for the corpus export options.

## Releases

See the [release guide](https://github.com/asylumfunk/python-rfc5646/blob/main/.github/workflows/RELEASE.markdown) for local checks,
manual uploads, and tag-triggered publishing.
