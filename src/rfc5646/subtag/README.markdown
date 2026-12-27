# BCP 47 language tags

Use `LanguageTag` to parse a tag string or build a tag from its components.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-Latn')
assert tag.is_valid
assert tag.language.code == 'en'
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
Changing `tag.canonicalize` affects the entire tag when you call `str(tag)`.
It leaves cached objects and their own preferences intact.

```python
tag = LanguageTag('en-t-de-Latn-DE', canonicalize=False)
source = tag.extensions.t.source
assert str(tag) == 'en-t-de-latn-de'
assert str(source) == 'de-DE'

source.canonicalize = False
tag.canonicalize = True
assert str(tag) == 'en-t-de-de'
assert str(source) == 'de-Latn-DE'
```

## Primary language subtags

`tag.language` returns the original shared IANA record for a registered
language. Unregistered candidates retain their spelling. An explicit
`language=` argument stays a single candidate even when malformed.
Private-use-only tags, unparseable complete tags and grandfathered tags
starting with `i-` have no primary language. Other grandfathered tags
expose their first language and render according to the whole registration.

```python
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.language import LanguageSubtag

tag = LanguageTag('IW-Hebr-IL')
assert tag.language.code == 'iw'
assert str(tag.language) == 'he'
assert str(tag) == 'he-IL'

candidate = LanguageSubtag('eng')
assert candidate.is_well_formed and not candidate.is_valid
assert candidate.reference.code == 'eng'
```

## Extended language subtags

When a tag includes an extended language subtag, `LanguageTag.is_valid`
checks its registration and requires the primary language to match its
registered prefix. For example,
`zh-cmn` passes this check and `en-cmn` fails it. Canonical rendering
replaces `zh-cmn` with `cmn`, while `tag.language` still identifies `zh`.

**Future work.** [RFC 5646 §3.1.8](https://www.rfc-editor.org/rfc/rfc5646.html#section-3.1.8)
recommends prefix matching. The validity criteria in
[§2.2.9](https://www.rfc-editor.org/rfc/rfc5646.html#section-2.2.9)
do not list it as a requirement. When designing the extended language
API, reconsider whether a mismatch should invalidate the tag or appear
as a separate diagnostic.

## Script subtags

Use [`LanguageTag.script`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.script)
to inspect the original script even when rendering omits it. See the
[Script subtag API](https://asylumfunk.github.io/python-rfc5646/api/subtag-script/)
for validation, canonical rendering and ISO 15924 lookups.

**Future work.** Canonical rendering currently retains a language's
`Suppress-Script` value if omitting it would break a variant prefix
match. Reconsider whether that recommendation alone warrants keeping
the script in light of
[RFC 5646 §3.1.9](https://www.rfc-editor.org/rfc/rfc5646.html#section-3.1.9).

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
`str(variants)` renders the canonical variant sequence. Grandfathered tags
such as `art-lojban` have an empty variant collection even when constructed
with `language='art'` and `variants=('lojban',)`.

```python
tag = LanguageTag('sl-ROZAJ-biske')
assert list(tag.variants) == ['rozaj', 'biske']
assert tag.variants['ROZAJ'].code == 'rozaj'
assert str(tag.variants) == 'rozaj-biske'
```

**Future work.** Consider separating the prefix recommendations in
[RFC 5646 §3.1.8](https://www.rfc-editor.org/rfc/rfc5646.html#section-3.1.8)
from the validity checks in
[§2.2.9](https://www.rfc-editor.org/rfc/rfc5646.html#section-2.2.9).
A read-only `VariantCollection.matches_prefixes` predicate could report
whether each variant with registered prefixes matches at least one of
them in the preceding subtags.

## Private use

Use private-use codes when the parties exchanging a tag have agreed on
their meaning. Each code contains one to eight ASCII letters or digits.
The first `x` introduces private use and must be followed by at least one
code. Everything after it belongs to the sequence, including another `x`.

[`LanguageTag.private_use`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.private_use)
returns a read-only sequence. Inspect each entry's `code` for the original
spelling. Both rendering modes lowercase the sequence and retain its order
and duplicates.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-US-x-US-x-US')
assert tag.region.code == 'US'
assert [entry.code for entry in tag.private_use] == ['US', 'x', 'US']
assert str(tag.private_use) == 'x-us-x-us'
assert str(tag) == 'en-US-x-us-x-us'
```

When constructing a tag from components, supply one code per item and
omit the introducing singleton. A private-use-only tag needs no language
or registry lookup. An empty collection is valid on its own, but a bare
singleton makes a tag invalid.

```python
from rfc5646.subtag.iana import LanguageTag

local = LanguageTag(private_use=('Lab7', 'Draft'))
assert local.is_valid and local.language is None
assert str(local) == 'x-lab7-draft'
assert not LanguageTag('en').private_use
assert not LanguageTag('en-x').is_valid
assert not LanguageTag(private_use=('Lab7-Draft',)).is_valid
```

In `qaa-Qaba-QM`, the language, script and region occupy registered
private-use ranges. Only codes after the singleton appear in
`tag.private_use`. See the [Private use API](https://asylumfunk.github.io/python-rfc5646/api/subtag-private-use/)
and [RFC 5646 §4.6](https://www.rfc-editor.org/rfc/rfc5646#section-4.6).

## Registry lookups

Use `IanaSubtagRegistry()` without arguments. All seven collections use the
same bundled snapshot, loaded on first access. To inspect a separate file,
`read_registry_snapshot(path)` returns its date and raw records independently.

`rfc5646.subtag.iana` exposes `LANGUAGES`, `EXTLANGS`, `SCRIPTS`,
`REGIONS`, `VARIANTS`, `GRANDFATHERED`, and `REDUNDANT` as read-only,
case-insensitive mappings.
Private-use ranges are available as individual entries in the language, script,
and region collections.

Use `tag.language` to inspect the original IANA record. Its `.reference`
property looks up the exact ISO 639 identifier on demand and raises
`ValueError` if no matching record exists. See the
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
