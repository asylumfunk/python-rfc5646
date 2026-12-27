# Script codes

The `rfc5646.script` package provides lookups for:
- [ISO 15924](iso15924.py)

with data supplemented by:
- [Unicode CLDR](unicode_cldr.py)

## Use

- `script.SCRIPTS['Arab']` for a combined record
    - or look up the code directly in `iso15924.SCRIPTS` or `unicode_cldr.SCRIPTS`.
- Iterate with `SCRIPTS.values()`.

The combined record uses the ISO name when available and exposes CLDR
metadata where present.

Look up IANA subtags in [`rfc5646.subtag.script.SCRIPTS`](https://asylumfunk.github.io/python-rfc5646/api/subtag-script/).
Use [`ScriptSubtag.reference`](https://asylumfunk.github.io/python-rfc5646/api/subtag-script/#rfc5646.subtag.script.ScriptSubtag.reference)
to retrieve the original ISO 15924 record.

## ISO 15924

- `iso15924.SCRIPTS` provides case-insensitive lookup by:
    - Alpha4 script codes
- The loader includes all 50 private-use codes from `Qaaa` through `Qabx`
  and preserves any records supplied by the snapshot.

### Code overlap

| Category | Codes | Unique to ISO 15924 | Shared with Unicode CLDR |
| --- | ---: | ---: | ---: |
| Non-private | 224 | 46 | 178 |
| Private-use | 50 | 50 | 0 |
| **Total** | **274** | **96** | **178** |

#### Footnotes

- All script codes are defined by ISO 15924; CLDR scripts are a subset
  that provide additional metadata.


### Unsupported

- Change history and date-based lookup
- Alias and numeric lookup
- Most metadata is listed as private.
- There is no explicit check if a script is private-use.

#### Unplanned

- French names are not exposed.
- Multilingual names are not provided.


## Unicode CLDR

- `unicode_cldr.SCRIPTS` provides case-insensitive lookup by Alpha4
  script codes

### Code overlap

| Category | Codes | Unique to Unicode CLDR | Shared with ISO 15924 |
| --- | ---: | ---: | ---: |
| **Total** | **178** | **0** | **178** |

#### Footnotes

- All script codes are defined by ISO 15924; CLDR scripts are a subset
  that provide additional metadata.


### Unsupported

- Most metadata is listed as private.


## References

### Data

- [ISO 15924 code list](../data/scripts_iso-15924.txt)
- [Unicode CLDR Script Metadata](../data/scripts_unicode-cldr-metadata.csv)
- [Scripts with no ISO 15924 code](https://en.wikipedia.org/wiki/List_of_scripts_with_no_ISO_15924_code)

### Wikipedia

- [ISO 15924](https://en.wikipedia.org/wiki/ISO_15924)
- [Unicode CLDR](https://en.wikipedia.org/wiki/Common_Locale_Data_%26_Rules)
