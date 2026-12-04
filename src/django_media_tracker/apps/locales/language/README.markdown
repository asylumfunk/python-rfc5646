# Language codes

The `locales.language` package provides lookups for:
- [ISO 639-1](iso639_1.py)
- [ISO 639-2](iso639_2.py)
- [ISO 639-3](iso639_3.py)
- [ISO 639-5](iso639_5.py)

Each module exposes a read-only `LANGUAGES` collection backed by bundled
reference data.

## ISO 639-1

### Code Overlap

| ISO 639-1 category | Codes | Unique to ISO 639-1 | Shared with ISO 639-2 | Shared with ISO 639-3 | Shared with ISO 639-5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Individual language codes | 149 | 0 | 149 | 149 | 0 |
| Macrolanguage codes | 34 | 0 | 34 | 34 | 0 |
| **Subtotal** | **183** | **0** | **183** | **183** | **0** |
| Retired, active elsewhere | 1 | 0 | 0 | 1 | 0 |
| Retired, retired elsewhere | 0 | 0 | 0 | 0 | 0 |
| Retired, no match elsewhere | 6 | 6 | 0 | 0 | 0 |
| **Total** | **190** | **6** | **183** | **184** | **0** |

#### Footnotes

- ISO 639-3 retains `sh` as an alpha-2 cross-reference for `hbs`.


### Unsupported

- There is no independent ISO 639-1 data source.
    - [Infoterm](http://www.infoterm.info/) no longer provides a public
      list.
    - Per their recommendation, language names and alpha-2 codes are
      derived from ISO 639-2 sources.


## ISO 639-2

### Code Overlap

| ISO 639-2 category | Codes | Unique to ISO 639-2 | Shared with ISO 639-1 | Shared with ISO 639-3 | Shared with ISO 639-5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Individual language codes | 357 | 0 | 149 | 357 | 0 |
| Macrolanguage codes | 59 | 0 | 34 | 59 | 0 |
| Collective group codes | 66 | 1 | 0 | 0 | 65 |
| Special codes | 4 | 0 | 0 | 4 | 0 |
| **Sub-Total** | **486** | **1** | **183** | **420** | **65** |
| Private-use codes | 520 | 520 | 0 | 0 | 0 |
| Retired, active elsewhere | 0 | 0 | 0 | 0 | 0 |
| Retired, retired elsewhere | 3 | 0 | 0 | 3 | 0 |
| Retired, no match elsewhere | 1 | 1 | 0 | 0 | 0 |
| **Total** | **1,010** | **522** | **183** | **423** | **65** |

#### Footnotes

- Private-use codes: `qaa`–`qtz`
- Special codes: `mis`, `mul`, `und`, `zxx`
- Collective code absent from ISO 639-3 and ISO 639-5:
    - `him` (Himachali languages / Western Pahari languages)
- Comparisons by alpha-3 code use the terminological code when a
  bibliographic alias exists.


### Unsupported

- Group classification depends on a matching ISO 639-5 entry
    - `him` has no `group_type`.

#### Unplanned

- French names are not exposed.


## ISO 639-3

### Code Overlap

| ISO 639-3 category | Codes | Unique to ISO 639-3 | Shared with ISO 639-1 | Shared with ISO 639-2 | Shared with ISO 639-5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Individual language codes | 7,861 | 7,504 | 149 | 357 | 0 |
| Macrolanguage codes | 63 | 4 | 34 | 59 | 0 |
| Special codes | 4 | 0 | 0 | 4 | 0 |
| **Subtotal** | **7,928** | **7,508** | **183** | **420** | **0** |
| Retired, active elsewhere | 0 | 0 | 0 | 0 | 0 |
| Retired, retired elsewhere | 3 | 0 | 0 | 3 | 0 |
| Retired, no match elsewhere | 385 | 385 | 0 | 0 | 0 |
| **Total** | **8,316** | **7,893** | **183** | **423** | **0** |

#### Footnotes

- `sh` is retained as a cross-reference for Serbo-Croatian (`hbs`).
- Macrolanguages omitted from ISO 639-2:
    - `bnc`
    - `hbs`
    - `kln`
    - `luy`
- ISO 639-5 `.members` links groups to individual ISO 639-3 languages
  using supplemental data.


### Unsupported

- There is no lookup for the full code list as it existed on a given
  date.
- A split with several active candidates requires a choice from the
  calling code.

#### Django
- Django's macrolanguage links come from IANA.
- Django has no dedicated models for SIL membership or retirement
  records.


## ISO 639-5

### Code Overlap

| ISO 639-5 category | Codes | Unique to ISO 639-5 | Shared with ISO 639-1 | Shared with ISO 639-2 | Shared with ISO 639-3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| ISO 639-2 language groups | 29 | 0 | 0 | 29 | 0 |
| ISO 639-2 remainder groups | 36 | 0 | 0 | 36 | 0 |
| Groups without an ISO 639-2 classification | 50 | 50 | 0 | 0 | 0 |
| **Total** | **115** | **50** | **0** | **65** | **0** |

### Unsupported

- The ISO table supplies relationships between groups.
    - It does not supply an exhaustive roster of individual languages,
      so `.members` can omit languages outside those sources.
- The CSV keeps the footnote reference and repeats the English first
  line on each group row that cites it.

#### Unplanned

- The French group names, group classifications, and footnote
  translations are omitted from the CSV.


## References

- [ISO 639-1](http://www.infoterm.info/standardization/iso_639_1_2002.php)
- [ISO 639-2 FAQ](https://www.loc.gov/standards/iso639-2/faq.html)
- [ISO 639-2 code list and changes](https://www.loc.gov/standards/iso639-2/)
- [ISO 639-3 scope](https://iso639-3.sil.org/about/scope)
- [ISO 639-5 hierarchy](https://www.loc.gov/standards/iso639-5/hier.php)
- [CLDR language containment](https://unicode.org/reports/tr35/tr35-info.html#Supplemental_Language_Grouping)
- [SIL code tables](https://iso639-3.sil.org/code_tables/download_tables)
