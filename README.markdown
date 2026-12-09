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

See the [locale reference guide](src/rfc5646/README.markdown) for
snapshots, the corpus command, and reference refresh options.

## Repository development

Run `make venv.install` to install development dependencies. Run
`make test` for formatting, lint, and tests. Run `make test.standalone`
for just the Python test suite.
