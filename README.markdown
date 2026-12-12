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

## Release preparation

- Build from a clean checkout of the release commit.
- Run `make test`, then build and check the wheel and source
  distribution.

```sh
.venv/bin/python -m build --outdir var/release
.venv/bin/python -m twine check --strict var/release/*.whl var/release/*.tar.gz
```

- Use an empty output directory for each candidate.
- Test each archive in a fresh virtual environment outside the checkout.
- Upload the checked artifacts to TestPyPI with Twine and verify
  installation before publishing them to PyPI.
- Use a separate API token for each index and keep the tokens outside
  the repository.

`rfc5646-refresh` is for maintaining reference snapshots. Its default paths
point to the package's data directory. Use the per-dataset output options
shown by `rfc5646-refresh --help` to direct writes elsewhere. Use
`rfc5646-corpus --help` for the corpus export options.
