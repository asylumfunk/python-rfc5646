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

## Optional Django integration

Install `rfc5646[django]`, add `rfc5646.django` to `INSTALLED_APPS`,
and apply migrations. Consumer models can reference
`rfc5646.django.models.LanguageTag`. The adapter stores the complete
tag in conventional case and indexes its explicit language, script,
and region. Use normal model saves to change tags. Bulk and queryset
writes are rejected because they bypass validation and projection.

## Repository development

Run `make venv.install` to install development dependencies and the
Django extra. Run `make test` for formatting, lint, standalone tests,
and Django tests. Run `make test.standalone` to exercise the library
without configuring Django.

For the local Django admin, run `make data.migrate`, then `make run`.
The new app defaults to `var/rfc5646.sqlite3` and supports a
`DJANGO_DATABASE_PATH` override. Existing media tracker databases do
not need to be migrated or rebuilt for this release.
