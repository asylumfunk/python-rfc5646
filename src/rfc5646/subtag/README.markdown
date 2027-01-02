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

## Whole tags

Use [`LanguageTag.whole_tag`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.whole_tag)
to inspect the IANA registration for the complete input. This read-only
property returns the same record across changes to `canonicalize`. At most
one of `is_grandfathered` and `is_redundant` can be true. Both are false
when `whole_tag` is `None`, including for ordinary tags such as `en-US`.

```python
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.whole_tag import get_whole_tag

tag = LanguageTag(language='bs', script='Latn')
assert tag.is_redundant
assert tag.whole_tag is get_whole_tag('BS-latn')
assert str(tag) == 'bs'
assert tag.script.code == 'Latn'
tag.canonicalize = False
assert str(tag) == 'bs-Latn'
```

Redundant tags retain their individual components. Script suppression
alone tells you nothing about registration. For example, `en-Latn` renders
as `en` and has no whole-tag record.

### Grandfathered tags

`LanguageTag` recognizes a grandfathered tag only as a complete identifier.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('art-lojban')
assert tag.is_grandfathered and tag.is_valid
assert tag.whole_tag.is_regular
assert tag.language is None and not tag.variants
assert str(tag) == 'jbo'

assembled = LanguageTag(language='art', variants=('lojban',))
assert not assembled.is_valid
assert assembled.whole_tag is None
```

Even a regular grandfathered tag has no separate primary language,
extended language, script or region. Its variants, extensions and
private use are empty. Supplying
components separately asks the library to validate each in its declared
role. Here, `lojban` is unregistered as a variant. A transformed extension
also excludes grandfathered tags as source languages.

### Checking and rendering candidates

Construct a candidate to preserve its spelling and check `is_well_formed`
without loading the registry. Use `is_valid` to check registration and
`get_whole_tag` for authoritative metadata. The [whole tags API](https://asylumfunk.github.io/python-rfc5646/api/subtag-whole-tag/)
describes both registration types.

Rendering follows preferred values for the complete identifier before
replacing individual subtags. A matching prefix never triggers a whole-tag
replacement. Invalid candidates, invalid replacements and replacement
cycles raise `ValueError`.

```python
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.whole_tag import GrandfatheredTag
from rfc5646.subtag.whole_tag import RedundantTag

candidate = RedundantTag('en-US')
assert candidate.is_well_formed and not candidate.is_valid
assert LanguageTag('en-US').is_valid
assert str(GrandfatheredTag('en-GB-oed')) == 'en-GB-oxendict'
assert str(RedundantTag('bs-Latn')) == 'bs'
assert str(LanguageTag('bs-Latn', canonicalize=False)) == 'bs-Latn'
assert str(LanguageTag('sgn-US-x-extra')) == 'sgn-US-x-extra'
```

## Primary language subtags

Use [`LanguageTag.language`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.language)
to inspect the original primary language. The
[primary language API](https://asylumfunk.github.io/python-rfc5646/api/subtag-language/)
describes the records, their scope and their ISO 639 references.

### Original and canonical language codes

When `tag.language` is present, use `.code` for the original identifier
and `str(tag.language)` for its canonical spelling.

| Expression | Result for `LanguageTag('IW-Hebr-IL')` |
| --- | --- |
| `tag.language.code` | `'iw'`, the original identifier in registry casing |
| `tag.language.reference.code` | `'iw'`, the retired ISO 639-1 identifier |
| `str(tag.language)` | `'he'`, the preferred primary language |
| `str(tag)` | `'he-IL'`, with the default script omitted |

Registered codes share an immutable record
across input casing, constructors and registry instances. Keep the input
string separately if you need its exact capitalization.

```python
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.language import LANGUAGES

tag = LanguageTag('IW-Hebr-IL')
code = tag.language.code if tag.language is not None else None
assert code == 'iw'
assert tag.language is LANGUAGES['Iw'] is LanguageTag(language='iw').language
assert str(tag) == 'he-IL'
tag.canonicalize = False
assert str(tag) == 'iw-Hebr-IL'
assert str(tag.language) == 'he'
```

### Invalid tags and absent languages

Check `tag.is_valid` before rendering the whole tag. A recognizable primary
language remains available when another component fails validation. An
unregistered candidate retains its input spelling. An explicit `language=`
argument stays a single candidate even if it contains a hyphen.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-rozaj')
assert not tag.is_valid and tag.language.is_valid
assert LanguageTag('EnG-US').language.code == 'EnG'
assert LanguageTag(language='en-US').language.code == 'en-US'
assert LanguageTag('en--US').language is None
assert LanguageTag('x-en').language is None
assert LanguageTag('und').language.is_special
assert LanguageTag('qaa').language.is_private_use
```

Unparseable complete tags, private-use-only tags and grandfathered tags
have no separate primary language. Pass a grandfathered tag directly to
`LanguageTag`. For example, `LanguageTag('art-lojban')` renders as `jbo`
and exposes its original registration through `whole_tag`. Redundant
registrations retain their ordinary components.

### Checking a language code

A primary language has two through eight ASCII letters. Four letters are
reserved for future use. Five- through eight-letter codes can be registered
independently of ISO 639. Check syntax, IANA registration and an exact ISO
assignment separately. For example, ISO 639 lists `eng` for English, while
IANA uses `en` as the primary language.

```python
from rfc5646.subtag.language import LANGUAGES
from rfc5646.subtag.language import LanguageSubtag

candidate = LanguageSubtag('eng')
assert candidate.is_well_formed and not candidate.is_valid
assert candidate.reference.code == 'eng'

cantonese = LANGUAGES['yue']
assert cantonese.is_individual
assert cantonese.macrolanguage_subtag is LANGUAGES['zh']
assert LANGUAGES['zh'].is_macrolanguage
```

## Extended language subtags

Use [`LanguageTag.extlang`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.extlang)
to inspect the original extended language. In `zh-cmn`, the primary language
is Chinese (`zh`) and the extended language is Mandarin Chinese (`cmn`).
Rendering can shorten the tag to `cmn`. Both read-only properties keep
their original records.

```python
from rfc5646.subtag.extlang import EXTLANGS
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.language import LANGUAGES

tag = LanguageTag(language='ZH', extlang='CmN')
assert tag.is_valid and str(tag) == 'cmn'
assert tag.language is LANGUAGES['zh']
assert tag.extlang is EXTLANGS['cmn']
assert tag.extlang.language_subtag is LANGUAGES['cmn']
tag.canonicalize = False
assert str(tag) == 'zh-cmn'
assert str(tag.extlang) == 'cmn'
```

An [extended language](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.2)
has three ASCII letters and immediately follows a two- or three-letter
primary language. The second and third extended language positions in
the grammar are permanently reserved. A complete tag such as `zh-cmn-yue`
is invalid and exposes no single extended language. An explicit
`extlang='cmn-yue'` stays one malformed candidate for inspection.

Complete grandfathered tags such as `zh-min` have no separate extended
language. With explicit `language='zh', extlang='min'`, the library checks
the components separately and rejects the pair because `min` requires
`ms`. Redundant tags such as `zh-cmn` retain their components.

### Strict prefix validation

[RFC 5646 §3.1.8](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.8)
recommends matching a registered prefix. The formal validity criteria in
[§2.2.9](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9) omit that
check. **The library requires a prefix match** for extended languages and
for variants with registered prefixes. A mismatch makes `LanguageTag.is_valid`
false and `str(tag)` raises `ValueError` in either rendering mode.

Each extended language registration has exactly one prefix. Check the
individual subtag and its compatibility with the primary language separately.

```python
from rfc5646.subtag.extlang import ExtlangSubtag
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-cmn')
assert tag.language.is_valid and tag.extlang.is_valid
assert tag.extlang.matches_prefix('ZH')
assert not tag.extlang.matches_prefix(tag.language.code)
assert not tag.is_valid

candidate = ExtlangSubtag('aAa')
assert candidate.is_well_formed and not candidate.is_valid
assert candidate.language_subtag.code == 'aaa'
assert LanguageTag('zh-aAa').extlang.code == 'aAa'
```

### Registrations and references

Each registered extended language has a primary registration with the
same identifier. The reverse need not hold, as `aaa` illustrates. Use
`EXTLANGS[code]` for shared registration metadata. Direct construction
preserves the supplied spelling and leaves metadata at its defaults.

| Property | Meaning for `EXTLANGS['ase']` (American Sign Language) |
| --- | --- |
| `prefix` | The required primary language record for `sgn` |
| `language_subtag` | The primary language registration for `ase` |
| `macrolanguage_subtag` | `None` because the extended language record has no IANA macrolanguage |
| `reference` | The ISO 639 record for `ase` |

The prefix controls placement. The IANA
[Macrolanguage field](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.10)
and ISO 639-3 membership describe separate relationships. The library
never infers one from the other. Only `reference` loads ISO 639 data.
It looks up the exact original identifier, including retirements and
the supplemental assignment for `asw`. A malformed identifier or a
missing exact reference raises `ValueError`.

### Canonical rendering

After validating the original tag, the library applies any whole-tag
preferred value first. Otherwise it promotes the extended language,
dropping the original primary language. The extended language's identical
`Preferred-Value` points to the primary registration. Further replacements
follow that registration's preferred values. Deprecated codes remain valid.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('ar-ajp')
assert tag.extlang.preferred_value == 'ajp'
assert tag.extlang.language_subtag.preferred_value == 'apc'
assert tag.extlang.reference.code == 'ajp'
assert str(tag) == 'apc'

transformed = LanguageTag('en-t-ar-ajp')
assert transformed.extlang is None
assert transformed.extensions.t.source.extlang is tag.extlang
assert str(transformed) == 'en-t-apc'
```

The resulting tag must still satisfy variant prefixes. For example,
`zh-cmn-Latn-pinyin` is valid as supplied, but `cmn-Latn-pinyin` loses
the required `zh`. Canonical rendering raises `ValueError`. Use
`canonicalize=False` to render the original form. A transformed source
must also have a valid canonical form, so this example fails validation
inside a `t` extension.

See the [extended language subtag API](https://asylumfunk.github.io/python-rfc5646/api/subtag-extlang/)
for candidate checks, registration fields and rendering errors.

## Script subtags

Use [`LanguageTag.script`](https://asylumfunk.github.io/python-rfc5646/api/subtag/#rfc5646.subtag.iana.LanguageTag.script)
to inspect the original script even when rendering omits it. See the
[Script subtag API](https://asylumfunk.github.io/python-rfc5646/api/subtag-script/)
for validation, canonical rendering and ISO 15924 lookups.

Canonical rendering checks
[`Suppress-Script`](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.9)
on the final primary language after promotion and preferred-value
replacements. For example, `ar-ajp-Arab-JO` becomes `apc-Arab-JO`.
The original `ar` suppresses `Arab`, but `apc` retains it. The library also
keeps a default script when omitting it would break a variant prefix.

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
`str(variants)` renders the canonical variant sequence. A complete
grandfathered tag such as `art-lojban` has an empty variant collection.
Supplying `language='art'` and `variants=('lojban',)` separately produces
an invalid tag because `lojban` is unregistered as a variant. The supplied
variant remains available for inspection.

```python
tag = LanguageTag('sl-ROZAJ-biske')
assert list(tag.variants) == ['rozaj', 'biske']
assert tag.variants['ROZAJ'].code == 'rozaj'
assert str(tag.variants) == 'rozaj-biske'
```

Under [strict prefix validation](#strict-prefix-validation), a variant
with registered prefixes must match at least one of them. A variant
without prefixes imposes no such restriction. The library checks the
original sequence before rendering and checks the canonical result again.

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
