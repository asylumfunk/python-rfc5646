# Language tag extensions

## U: Locale

The Unicode locale extension (`u`) is defined by
[RFC 6067](../../../../docs/reference/rfc6067.txt) and
[UTS #35](https://unicode.org/reports/tr35/).
The [locale extension implementation](u.py) supports all 29 registered keys
in the bundled CLDR registry.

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

Private-use transform values (`x0`) have no corresponding reference registry.
