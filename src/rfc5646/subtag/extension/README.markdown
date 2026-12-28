# Language tag extensions

The `x` singleton ends the extension sequence. In `en-u-ca-gregory`,
`u-ca-gregory` is a Unicode locale extension. In `en-x-u-ca-gregory`,
all three codes belong to [private use](../README.markdown#private-use)
and `tag.extensions` is empty.

## Rendering extensions

An extension and its transformed source each default to canonical rendering,
even if the containing tag uses conventional casing. Set the extension's
`canonicalize` attribute to `False` to retain its original order and values
when calling `str()` on the extension.

```python
from rfc5646.subtag.iana import LanguageTag

tag = LanguageTag('en-u-kn-true-x-kn-true', canonicalize=False)
locale = tag.extensions.u
assert str(tag) == 'en-u-kn-true-x-kn-true'
assert str(locale) == 'u-kn'
locale.canonicalize = False
tag.canonicalize = True
assert str(tag) == 'en-u-kn-x-kn-true'
assert str(locale) == 'u-kn-true'
```

## U: Locale

The Unicode locale extension (`u`) is defined by
[RFC 6067](../../../../docs/reference/rfc6067.txt) and
[UTS #35](https://unicode.org/reports/tr35/).
The [locale extension implementation](u.py) supports all 29 registered keys
in the bundled CLDR registry.

### Supported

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
the bundled registry. Each key exposes its selection rule as an
`ExtensionValueType` enum member through `value_type`.
Single and incremental keys return one value; multiple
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

See [RFC 6067](../../../../docs/reference/rfc6067.txt) and
[UTS #35](https://unicode.org/reports/tr35/#u_Extension).

### Unsupported

The following limitations were identified against UTS #35, CLDR Version 49.

#### Validation and canonicalization

| Language tag | Current behavior | Expected behavior |
| --- | --- | --- |
| `en-CA-u-sd-gbsct` | Accepted | Reject the mismatch between region and subdivision. |
| `en-u-rg-419zzzz` | Accepted | Reject macroregion overrides. |
| `en-u-rg-xxzzzz` | Accepted | Reject unregistered region overrides. |
| `en-u-rg-fi01` | Retained | Canonicalize to `en-u-rg-axzzzz`. |
| `en-u-kr-qaai` | Accepted | Account for the deprecated alias for the inherited script. |

Variable values currently use the bundled ISO and IANA records.
See [UTS #35, Part 1](https://unicode.org/reports/tr35/) for the CLDR
validity and canonicalization rules.

#### Reference data

The following additional CLDR reference datasets are outstanding.

| Dataset | Purpose |
| --- | --- |
| `common/validity/subdivision.xml` | CLDR-specific, historical and deprecated subdivision codes |
| `common/validity/region.xml` | Region validity classifications |
| `common/validity/script.xml` | Script validity classifications |
| `common/validity/currency.xml` | Currency validity classifications |
| `common/validity/unit.xml` | Measurement unit validity |
| `common/supplemental/supplementalMetadata.xml` | Subdivision and other alias mappings |

Independent ISO 4217 reference data and validation are also deferred.

See the [CLDR validity datasets](https://github.com/unicode-org/cldr/tree/main/common/validity).

#### Registry and API

- Registered attribute metadata for future CLDR releases.
- Public access to allowed value collections.
- TODO: Use linked reference record names for special values. Currently
  `value.name` retains the generic CLDR marker description and
  `value.reference.name` exposes the specific name where available.
- TODO: Investigate Unicode character records for `vt` using `unicodedata`.
- TODO: Integrate ISO 4217 currency (`cu`), IANA time zone (`tz`), and
  measurement unit (`mu`) reference records.
- TODO: Expand CLDR-specific region, subdivision, and script reference coverage.
- A property for checking whether an extension is canonical (`is_canonical`).

#### Compatibility and conversion

- Tolerant parsing that preserves unknown keywords from newer CLDR releases.
- Duplicate handling using RFC 6067's first-occurrence interpretation rule.
- Conversion between legacy and BCP 47 locale identifiers.
- Conversion between Unicode CLDR and Unicode BCP 47 locale identifiers.
- Full Unicode locale canonicalization, including supplemental aliases and
  legacy POSIX variants.

Examples of currently unsupported conversions:

| Input | Canonical Unicode BCP 47 locale identifier |
| --- | --- |
| `de_DE@collation=phonebook` | `de-DE-u-co-phonebk` |
| `eng-u-ca-gregory` | `en-u-ca-gregory` |
| `en-US-POSIX` | `en-US-u-va-posix` |

See [UTS #35, Annex C](https://unicode.org/reports/tr35/) and
[RFC 6067, Section 2.1](../../../../docs/reference/rfc6067.txt).

#### Locale behavior

Operational support for locale preferences is deferred.

- Calendar calculations and week rules.
- Number, currency and date formatting.
- Collation and script reordering.
- Measurement preferences and conversion.
- Text segmentation.
- Locale inheritance, defaults and matching.


## T: Transformed

### Supported

`LanguageTag('und-t-und-latn-m0-ungegn')` exposes its source and fields
through `.extensions.t`. The extension checks field registrations
against bundled CLDR data. Canonicalization resolves eligible aliases,
lowercases the extension, and sorts fields by key. Deprecated source
subtags can canonicalize to their preferred forms. Aliases must fit the
tag grammar, and `x0` accepts open-ended values.

Private-use transform values (`x0`) have no corresponding reference registry.

See [RFC 6497](../../../../docs/reference/rfc6497.txt) and
[UTS #35](https://unicode.org/reports/tr35/#t_Extension).

### Future work

[RFC 6497 §2.2](https://www.rfc-editor.org/rfc/rfc6497.html#section-2.2)
requires a canonical source tag when a source is present. Revisit how
validation handles preferred-value replacements under
[RFC 5646 §4.5](https://www.rfc-editor.org/rfc/rfc5646.html#section-4.5)
when they change which variant prefixes match.

For example, `zh-cmn-Latn-pinyin` matches the recommended `zh-Latn`
prefix for `pinyin`. Replacing `zh-cmn` with `cmn` produces
`cmn-Latn-pinyin`, which fails the library's prefix check. As a result,
reading `is_valid` on the source, the `t` extension or the enclosing
tag `en-t-zh-cmn-latn-pinyin` currently raises `ValueError`.
