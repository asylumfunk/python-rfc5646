# Script codes

The `locales.script` package provides lookups for ISO 15924 and Unicode
CLDR script codes.

- [ISO 15924](iso15924.py)
- [Unicode CLDR](unicode_cldr.py)

Each module exposes a read-only `SCRIPTS` collection that loads its
bundled snapshot on first access. Lookups are case-insensitive. For
example, `script.SCRIPTS['Arab'].name` returns `'Arabic'`.

Records expose `code` and `name`. The combined `script.SCRIPTS` collection
contains every code from either source. It prefers the ISO 15924 name
when available and falls back to the CLDR name.

## ISO 15924

`iso15924.SCRIPTS` indexes the bundled semicolon-delimited code list and
uses the English name for each record.

### Code overlap

| Category | Codes | Unique to ISO 15924 | Shared with Unicode CLDR |
| --- | ---: | ---: | ---: |
| **Total** | **226** | **48** | **178** |

## Unicode CLDR

`unicode_cldr.SCRIPTS` indexes the bundled CLDR Script Metadata CSV and
uses the name from that snapshot. Every code in this CLDR snapshot is
also in the ISO 15924 snapshot.

### Code overlap

| Category | Codes | Unique to Unicode CLDR | Shared with ISO 15924 |
| --- | ---: | ---: | ---: |
| **Total** | **178** | **0** | **178** |

## References

- [ISO 15924 code list](https://www.unicode.org/iso15924/iso15924.txt) and
  [bundled snapshot](../data/scripts_iso-15924.txt)
- [Unicode CLDR Script Metadata](https://raw.githubusercontent.com/unicode-org/cldr/main/tools/cldr-code/src/main/resources/org/unicode/cldr/util/data/Script_Metadata.csv)
  and [bundled snapshot](../data/scripts_unicode-cldr-metadata.csv)
