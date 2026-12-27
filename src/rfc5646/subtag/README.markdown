# BCP 47 language tags

Use `LanguageTag` to parse a tag string or build a tag from its components.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-Latn')
assert tag.is_valid
assert str(tag.script) == 'Latn'
assert str(tag) == 'en'

tag = LanguageTag(language='sr', script='Latn', region='RS')
assert str(tag) == 'sr-Latn-RS'
```

Pass variants and private-use subtags as ordered sequences and extensions as
ordered `(singleton, payload)` pairs, such as `('u', 'ca-gregory')`.
`is_valid` checks syntax, registration, and extlang and variant prefixes.
Rendering raises `ValueError` for invalid tags and canonicalizes valid tags by
default. Set `canonicalize=False` to retain the supplied subtags with
conventional casing. Extensions `t` and `u` are checked against their grammars
and bundled CLDR keyword registrations.

Each tag, extension and transformed source has its own `canonicalize`
preference for `str()`. Nested objects default to canonical rendering.
Use `render(canonicalize=...)` to choose a mode for one call. The mode
applies to the entire result without changing any object's preference or
replacing cached objects.

```python
tag = LanguageTag('en-t-de-Latn-DE', canonicalize=False)
source = tag.extensions.t.source
assert str(tag) == 'en-t-de-latn-de'
assert str(source) == 'de-DE'

source.canonicalize = False
assert tag.render(canonicalize=True) == 'en-t-de-de'
assert str(source) == 'de-Latn-DE'
assert str(tag) == 'en-t-de-latn-de'
```

## Script subtags

Use [`LanguageTag.script`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.script)
to inspect the original script even when rendering omits it. See the
[Script subtag API](https://asylumfunk.github.io/python-rfc5646/api/subtag-script/)
for validation, canonical rendering and ISO 15924 lookups.

## Region subtags

Use [`LanguageTag.region`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.region)
to access the tag's original region. See the
[Region API](https://asylumfunk.github.io/python-rfc5646/api/subtag-region/)
for validation, canonical rendering and geographic lookups.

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

Language records link to their ISO entries through `.language`. See the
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
