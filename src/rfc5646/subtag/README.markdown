# BCP 47 language tags

Use `LanguageTag` to parse a tag string or build a tag from its components.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-Latn')
assert tag.is_valid
assert str(tag) == 'en'

tag = LanguageTag(language='sr', script='Latn', region='RS')
assert str(tag) == 'sr-Latn-RS'
```

Pass variants and private-use subtags as ordered sequences and extensions as
ordered `(singleton, payload)` pairs, such as `('u', 'ca-gregory')`.
`is_valid` checks syntax, registration, and extlang and variant prefixes.
Rendering raises `ValueError` for invalid tags and canonicalizes valid tags by
default. Set `canonicalize=False` to retain the supplied subtags with
conventional casing. Extensions `t` and `u` are checked against their grammars and bundled
CLDR keyword registrations.

## Region subtags

`LanguageTag.components` contains the language and script. The read-only
`LanguageTag.region` returns the original region, or `None` for grandfathered
tags and tags without a region. Registered codes share records with `REGIONS`.
Unknown codes and malformed `region=` arguments retain their spelling for inspection.

```python
tag = LanguageTag('en-bu')
assert tag.region.code == 'BU'
assert tag.region.reference.code == 'BU'
assert str(tag.region) == 'MM'
assert str(tag) == 'en-MM'

candidate = LanguageTag(language='en', region='020').region
assert candidate.is_well_formed
assert not candidate.is_valid
assert candidate.reference.code == '020'
```

Andorra has the UN M49 code `020`. Use `AD` in a language tag such as
`ca-AD`. The [Region API](../../../docs/api/subtag-region.markdown)
explains how to check registration, follow preferred values and look up
the original geographic record.

## Variant subtags

The variant record and collection types live in `rfc5646.subtag.variant`.
They are also available from `rfc5646.subtag.iana`.
Variant registration and preferred values always use the bundled IANA registry.

`LanguageTag.variants` is a read-only mapping of lowercase codes to
`VariantSubtag` records. It preserves input order and supports case-insensitive
lookup. Use `variants.is_well_formed` to check syntax and uniqueness, and
`variants.is_valid` to also check IANA registration and prefixes.
`str(variants)` renders the canonical variant sequence.

```python
tag = LanguageTag('sl-ROZAJ-biske')
assert list(tag.variants) == ['rozaj', 'biske']
assert tag.variants['ROZAJ'].code == 'rozaj'
assert str(tag.variants) == 'rozaj-biske'
```

## Registry lookups

Use `IanaSubtagRegistry()` without arguments. All seven collections use the
same bundled snapshot, loaded on first access. To inspect a separate file,
`read_registry_snapshot(path)` returns its date and raw records independently.

`rfc5646.subtag.iana` exposes `LANGUAGES`, `EXTLANGS`, `SCRIPTS`,
`REGIONS`, `VARIANTS`, `GRANDFATHERED`, and `REDUNDANT` as read-only,
case-insensitive mappings.
Private-use ranges are available as individual entries in the language, script,
and region collections.

`rfc5646.subtag.region` defines `RegionSubtag` and owns the lazy `REGIONS`
collection. `iana.REGIONS` and every `IanaSubtagRegistry().regions` share
that collection.

```python
from rfc5646.subtag import iana
from rfc5646.subtag import region

assert iana.REGIONS is region.REGIONS
united_states: region.RegionSubtag = region.REGIONS['us']
assert united_states.reference.code == 'US'
```

Language, script, and region records link to their reference entries through
`.language`, `.iso_script`, and `.reference`, respectively. See the
[language](../language/README.markdown), [script](../script/README.markdown),
and [geography](../geography/README.markdown) guides for related lookups.
[IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry)

## Observed language tags

From the repository root, extract tags from saved UTF-8 HTML with:

```sh
make refresh.corpus CORPUS_ARGS='var/page.html var/observations.csv --source https://www.wikipedia.org/ --capture-date 2026-12-08'
```

Pass the input path, output CSV path, original URL, and capture date.
Use `--format cldr` for CLDR's `availableLocales.json` or `--format firefox`
for Firefox's `all-locales`. CLDR uses the `full` list. Exports retain
observed values, including legacy source identifiers such as Firefox's
`ja-JP-mac`. The validation results are diagnostic.
[CLDR locale list](https://raw.githubusercontent.com/unicode-org/cldr-json/main/cldr-json/cldr-core/availableLocales.json) ·
[Firefox locale list](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/browser/locales/all-locales)

The HTTP Archive markup and hreflang analyses provide queries for larger
samples. Preserve original values when adapting those queries. The HTML
command also accepts individual UTF-8 captures extracted from Common Crawl.
[HTTP Archive markup analysis](https://almanac.httparchive.org/en/2024/markup#document-language) ·
[HTTP Archive hreflang analysis](https://almanac.httparchive.org/en/2024/seo#hreflang-implementation)
