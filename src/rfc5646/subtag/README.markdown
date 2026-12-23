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

## Registry lookups

`rfc5646.subtag.iana` exposes `LANGUAGES`, `EXTLANGS`, `SCRIPTS`,
`REGIONS`, `VARIANTS`, `GRANDFATHERED`, and `REDUNDANT` as read-only,
case-insensitive mappings. For example, look up `iana.REGIONS['us']`.
Private-use ranges are available as individual entries in the language, script,
and region collections.

Language, script, and region records link to their reference entries through
`.language`, `.iso_script`, and `.region`, respectively. See the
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

### Transformed content

`LanguageTag('und-t-und-latn-m0-ungegn')` exposes its source and fields
through `.extensions.t`. The extension checks field registrations
against bundled CLDR data. Canonicalization resolves eligible aliases,
lowercases the extension, and sorts fields by key. Deprecated source
subtags can canonicalize to their preferred forms. Aliases must fit the
tag grammar, and `x0` accepts open-ended values.

See [RFC 6497](../../../docs/reference/rfc6497.txt) and
[UTS #35](https://unicode.org/reports/tr35/#t_Extension).

### Unicode locale extensions

```python
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.extension.u import LocaleExtension

extension = LocaleExtension('u-kn-true-ca-islamicc')
assert extension.is_valid
assert str(extension) == 'u-ca-islamic-civil-kn'
assert str(LanguageTag('en-U-KN-TRUE-CA-ISLAMICC')) == 'en-u-ca-islamic-civil-kn'
```

Access the standalone extension through `LanguageTag.extensions.u`.
Its immutable `attributes` tuple and mapping expose parsed data.
Selected multiple and any values are tuples preserving order and repetitions,
including repeated code points for `vt`. Use `allowed_keys()` to inspect
the bundled registry. Single and incremental keys return one value; multiple
and any keys return tuples. A registered absent key returns `None`.
Unregistered keys raise `KeyError` and invalid selected values raise
`ValueError`. The extension collection supports both singleton indexing and
attribute access. Absent registered extensions return cached empty objects
which validate successfully and render as empty strings.
The former `LanguageTag.locale_extension` and
`LanguageTag.transformed_extension` properties have been replaced by
`LanguageTag.extensions.u` and `LanguageTag.extensions.t`.
Direct key lookup replaces the former `fields` and `selected_values`
interfaces.


RFC 6067 permits two alphanumeric characters in a key. Current UTS #35
requires its second character to be a letter and supplies key-specific
value rules. The validator uses the current grammar, rejects duplicate
attributes and keys, recognizes registered boolean values with omitted
types, resolves tag-compatible CLDR aliases, and sorts attributes and keys.
CLDR currently defines no registered attributes; syntactically valid
attributes are accepted.

Variable values use bundled ISO 15924 scripts, IANA regions and ISO 3166-2
subdivisions as available reference data. CLDR validity datasets can differ
from these sources in their coverage and status classifications. Currency
validation uses the CLDR registry. Locale-dependent collation behavior,
measurement conversion, and other locale-specific operations are outside
the scope of these checks.

See [RFC 6067](../../../docs/reference/rfc6067.txt) and
[UTS #35](https://unicode.org/reports/tr35/#u_Extension).
