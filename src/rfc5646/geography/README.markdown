# Geography codes

The `rfc5646.geography` package provides lookups for:

- [ISO 3166-1](iso3166_1.py)
- [ISO 3166-2](iso3166_2.py)
- [ISO 3166-3](iso3166_3.py)
- [UN M49](unm49.py)

[Combined country records](__init__.py) use the ISO name when available and
include UN M49 geography. For example, `geography.COUNTRIES['AD']`,
`geography.COUNTRIES['and']`, and `geography.COUNTRIES['020']` all look up
Andorra. `unm49.COUNTRIES['020']` retrieves its UN record directly.

Use `iso3166_2.SUBDIVISIONS['AD-02']` for a subdivision or
`iso3166_3.COUNTRIES['ANHH']` for a former country. Combined country records
and subdivisions expose their immediate subdivisions through `.children`.

### Code overlap tables

Lookup aliases, subdivision prefixes, and numeric codes
mentioned only in comments are excluded from the counts.

## ISO 3166-1

- `iso3166_1.COUNTRIES` provides case-insensitive lookup of countries
  and areas by:
    - Alpha2 country/area codes
    - Alpha3 country/area codes
    - Digit3 country/area codes
    - Aliases:
        - `UK` resolves to `GB`.
- `iso3166_1.RESERVED_CODES` looks up reserved codes and associated codes.
- `iso3166_1.USER_ASSIGNED` lists the user-assigned placeholders that
  `COUNTRIES` also accepts.

The primary snapshot comes from the ISO browsing platform scraper. The fallback
uses Debian's ISO assignments and inwebo's independence and remarks fields for
official assignments missing from the primary snapshot, such as French Guiana.
[Snapshot sources and derivation](../../../LICENSES/README.markdown#snapshot-note-2)

### Code overlap

| Category | Codes | Unique to ISO 3166-1 | Shared with ISO 3166-2 | Shared with ISO 3166-3 | Shared with UN M49 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Assigned alpha-2 | 249 | 1 | 0 | 5 | 248 |
| Assigned alpha-3 | 249 | 1 | 0 | 1 | 248 |
| Assigned numeric | 249 | 1 | 0 | 10 | 248 |
| Reserved alpha-2 | 50 | 39 | 0 | 11 | 0 |
| Reserved alpha-3 | 14 | 5 | 0 | 9 | 0 |
| Reserved numeric | 9 | 0 | 0 | 8 | 7 |
| **Sub-Total** | **817** | **47** | **0** | **41** | **748** |
| User-assigned alpha-2 | 42 | 42 | 0 | 0 | 0 |
| User-assigned alpha-3 | 1,092 | 1,092 | 0 | 0 | 0 |
| User-assigned numeric | 100 | 100 | 0 | 0 | 0 |
| **Total** | **2,051** | **1,281** | **0** | **41** | **748** |

#### Footnotes

- The 248 shared UN M49 Overview entries agree on all three code forms.
    - See [current country and area coverage](#current-country-and-area-coverage)
      for `TW` / `TWN` / `158` and the UN's statistical-use codes.
- UN M49 also shares seven reserved numeric strings through its Changes
  history.
    - See [codes shared with UN M49 Changes](#codes-shared-with-un-m49-changes).
- The user-assigned ranges are:
    - Alpha2: `AA`, `QM`–`QZ`, `XA`–`XZ`, and `ZZ`
    - Alpha3: `AAA`–`AAZ`, `QMA`–`QZZ`, `XAA`–`XZZ`, and `ZZA`–`ZZZ`
    - Both standards (ISO/UNM) allow `900`–`999` for local use.
        - Only the ISO 3166-1 module exposes that range as placeholders.
            - Placeholders carry the requested code without a country
              name.

#### Codes shared with ISO 3166-3

| ISO 3166-1 category | Shared codes |
| --- | --- |
| Assigned alpha-2 | `AI`, `BQ`, `BY`, `GE`, `SK` |
| Assigned alpha-3 | `ATF` |
| Assigned numeric | `104`, `112`, `180`, `204`, `262`, `296`, `548`, `626`, `716`, `854` |
| Reserved alpha-2 | `AN`, `BU`, `CS`, `DY`, `FX`, `NT`, `RH`, `SU`, `TP`, `YU`, `ZR` |
| Reserved alpha-3 | `ANT`, `BUR`, `FXX`, `NTZ`, `SCG`, `SUN`, `TMP`, `YUG`, `ZAR` |
| Reserved numeric | `104`, `180`, `249`, `530`, `536`, `626`, `810`, `891` |


### Reservations

`iso3166_1.RESERVED_CODES` provides case-insensitive lookup of
exceptional, transitional, and indeterminate reserved countries by:
    - Alpha2 country codes
    - Alpha3 country codes

`RESERVED_CODES.lookup_all('891')` for a numeric code shared by
multiple records. It returns the reservations for `CS` and `YU`.
A direct lookup requires exactly one match.
Country resolution stays in `COUNTRIES`, where `UK` still resolves to
`GB`.
When loading reservations, the app uses ISO's published decoding table
to interpret the mirror's mislabeled `GF` / `ASC` row as Ascension
Island (`AC` / `ASC`).

#### References

- [ISO reservation categories](https://www.iso.org/glossary-for-iso-3166.html)
- [ISO decoding table](https://gtldresult.icann.org/applicationstatus/applicationdetails%3Adownloadattachment/99237?t%3Aac=1481#page=1)


### Unsupported

- Date-based lookup for assignments and reservations.
- Evaluation of conditions on how reservations may be used.


## ISO 3166-2

Child collections accept either the complete code or its suffix.
- `iso3166_2.SUBDIVISIONS` provides case-insensitive lookup of country
  subdivisions by:
    - subdivision code: a parent code and a child code, separated by `-`
        - parent code is an alpha2 country code
        - child code is an alpha-numeric string, 1-3 characters long
        - e.g. `AD-02`, `CZ-201`, `US-CA`
- Subdivision children provide lookups either by their full code or by
  the child code:
    - `iso3166_2.SUBDIVISIONS['AZ-NX'].children['AZ-BAB']`
    - `iso3166_2.SUBDIVISIONS['AZ-NX'].children['BAB']`

### Code overlap

| Category | Codes | Unique to ISO 3166-2 | Shared with ISO 3166-1 | Shared with ISO 3166-3 | Shared with UN M49 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full subdivision codes | 5,046 | 5,046 | 0 | 0 | 0 |
| **Total** | **5,046** | **5,046** | **0** | **0** | **0** |

#### Footnotes

- The 5,046 codes use 200 distinct country prefixes.
    - All 200 are assigned alpha-2 codes in ISO 3166-1.
    - The UN M49 Overview includes 199 of them.
        - Taiwan's prefix, `TW`, is the exception.
- ISO 3166-2 codes administrative subdivisions.
    - UN M49 codes statistical regions and groupings, which can span
      countries.


### Unsupported

- Historical subdivision lookup by code or date.


## ISO 3166-3

Records carry the former alpha-2, alpha-3, and, when available, numeric code.

- `iso3166_3.COUNTRIES` looks up former country records by:
    - Alpha4 country codes

### Code overlap

| Category | Codes | Unique to ISO 3166-3 | Shared with ISO 3166-1 | Shared with ISO 3166-2 | Shared with UN M49 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Former country alpha-4 | 31 | 31 | 0 | 0 | 0 |
| Former alpha-2 | 30 | 14 | 16 | 0 | 5 |
| Former alpha-3 | 31 | 21 | 10 | 0 | 1 |
| Former numeric | 25 | 1 | 15 | 0 | 22 |
| **Total** | **117** | **67** | **41** | **0** | **28** |

#### Footnotes

- See [codes shared with ISO 3166-3](#codes-shared-with-iso-3166-3) for
  the 41 strings also found in ISO 3166-1.
- UN M49 shares the current:
    - alpha-2 codes: `AI`, `BQ`, `BY`, `GE`, and `SK`
    - alpha-3 codes: `ATF`
    - numeric overlap:
        - 10 current Overview codes
        - 17 Changes codes
        - with 5 in both sets
    - [codes shared with UN M49 Changes](#codes-shared-with-un-m49-changes)
    - [historical code coverage](#historical-code-coverage).


### Splits with no single successor

Some former countries or territories have no single successor.

| Alpha-4 | Former alpha-2 | Former alpha-3 | Former country or territory |
| --- | --- | --- | --- |
| `ANHH` | `AN` | `ANT` | Netherlands Antilles |
| `CSHH` | `CS` | `CSK` | Czechoslovakia |
| `CSXX` | `CS` | `SCG` | Serbia and Montenegro |
| `FQHH` | `FQ` | `ATF` | French Southern and Antarctic Territories |
| `GEHH` | `GE` | `GEL` | Gilbert and Ellice Islands |
| `NTHH` | `NT` | `NTZ` | Neutral Zone |
| `PCHH` | `PC` | `PCI` | Pacific Islands Trust Territory |
| `SUHH` | `SU` | `SUN` | Soviet Union |

#### Lookup

```python
list(c for c in iso3166_3.COUNTRIES.values() if not iso3166_3._successor_code(c))
```

Yugoslavia (`YUCS`) names `CS` as its immediate successor.
That code also has no single current successor, so `YUCS` remains
unresolved in current-country lookups.

```python
[
    (former.code, successor, later.code)
    for former in iso3166_3.COUNTRIES.values()
    if (successor := iso3166_3._successor_code(former))
    for later in iso3166_3.COUNTRIES.values()
    if (
        later.code[:2] == successor
        and
        later._withdrawal_date > former._withdrawal_date
        and
        iso3166_3._successor_code(later) is None
    )
]
```

### Unsupported

- Successor sets for splits with multiple successors.


## UN M49

- `unm49.COUNTRIES` provides case-insensitive lookup of countries
  and areas by:
    - digit3 M49 codes
    - Alpha2 ISO codes
    - Alpha3 ISO codes
- Geographic codes are relationships are exposed by:
    - `unm49.PLANETS`
    - `unm49.REGIONS`
    - `unm49.SUBREGIONS`
    - `unm49.INTERMEDIATE_REGIONS`
    - `unm49.GROUPINGS`
- `unm49.HISTORY` provides successor codes where available

### Code overlap

| Category | Codes | Unique to UN M49 | Shared with ISO 3166-1 | Shared with ISO 3166-2 | Shared with ISO 3166-3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current country or area alpha-2 | 248 | 0 | 248 | 0 | 5 |
| Current country or area alpha-3 | 248 | 0 | 248 | 0 | 1 |
| Current country or area numeric | 248 | 0 | 248 | 0 | 10 |
| World | 1 | 1 | 0 | 0 | 0 |
| Regions | 5 | 5 | 0 | 0 | 0 |
| Subregions | 17 | 17 | 0 | 0 | 0 |
| Intermediate regions | 7 | 7 | 0 | 0 | 0 |
| Groupings | 1 | 1 | 0 | 0 | 0 |
| Changes history | 100 | 14 | 77 | 0 | 17 |
| **Total** | **799** | **42** | **748** | **0** | **28** |

#### Footnotes

- The world count covers `001`.
    - The empty code used as the unclassified root is excluded.
- Changes history includes current codes mentioned in change records.
  The [historical code coverage](#historical-code-coverage) comparison
  uses the narrower retired-or-removed set.
- The United Kingdom is available as `GB`, `GBR`, and `826`.
    - The `UK` alias is available in ISO 3166-1 country lookups.

#### Codes shared with UN M49 Changes

- ISO 3166-1 assigned numeric (73): `010`, `028`, `031`, `051`, `068`, `070`,
  `074`, `086`, `096`, `104`, `112`, `116`, `120`, `132`, `162`, `166`, `175`,
  `180`, `191`, `203`, `231`, `232`, `233`, `239`, `248`, `260`, `268`, `275`,
  `276`, `334`, `344`, `364`, `384`, `398`, `417`, `428`, `434`, `440`, `446`,
  `498`, `499`, `528`, `531`, `533`, `534`, `535`, `580`, `581`, `583`, `584`,
  `585`, `612`, `626`, `643`, `652`, `663`, `688`, `703`, `705`, `728`, `729`,
  `748`, `762`, `792`, `795`, `804`, `807`, `831`, `832`, `854`, `860`, `862`,
  `887`
- ISO 3166-1 reserved numeric (7): `104`, `180`, `530`, `626`, `680`, `810`,
  `891`
- ISO 3166-3 former numeric (17): `104`, `112`, `128`, `180`, `200`, `278`,
  `396`, `488`, `530`, `582`, `626`, `720`, `810`, `849`, `854`, `872`, `891`


### Lookup examples

- `unm49.PLANETS['001']['150']['039'].countries['AD']` finds Andorra through
  the regional hierarchy. A geographic node's `.parent` links to its ancestor.
- `unm49.GROUPINGS['003']` represents North America. Its `.children` are
  Northern America, Central America, and the Caribbean.
- `unm49.HISTORY['200'].successor_codes` lists Czechoslovakia's documented
  successors. Use `.records` to inspect the source rows and footnotes.
  The history includes annotated links from the 1999 print edition where available.
- ISO and UN M49 records expose `.iana_region` where an exact match exists.
  IANA region records link back through `.iso_country`, `.unm49_geography`,
  or `.unm49_country` when the corresponding record exists.

### Current country and area coverage

| Country or area | Bundled ISO 3166-1 | UN M49 |
| --- | --- | --- |
| Taiwan (Province of China) | `TW` / `TWN` / `158` | Included under China (`156`) in the Overview. The UN permits `158` for strictly statistical use. |
| Kosovo | No separate entry | Included under Serbia (`688`) in the Overview. The UN permits `412` for strictly statistical use. |

#### Footnotes

- Taiwan is the sole entry present in only one bundled current snapshot.
- The Kosovo row documents the UN's statistical-use code, which is outside
the Overview.


### English display names

All 43 literal name differences among the shared current entries are
listed below, including the capitalization-only difference for `MF`.
The combined country record uses the ISO name.

| Alpha-2 | ISO 3166-1 | UN M49 |
| --- | --- | --- |
| `AE` | United Arab Emirates (the) | United Arab Emirates |
| `BS` | Bahamas (The) | Bahamas |
| `CC` | Cocos (Keeling) Islands (the) | Cocos (Keeling) Islands |
| `CD` | Congo (the Democratic Republic of the) | Democratic Republic of the Congo |
| `CF` | Central African Republic (the) | Central African Republic |
| `CG` | Congo (the) | Congo |
| `CI` | Côte d'Ivoire | Côte d’Ivoire |
| `CK` | Cook Islands (the) | Cook Islands |
| `DO` | Dominican Republic (the) | Dominican Republic |
| `FK` | Falkland Islands (the) [Malvinas] | Falkland Islands (Malvinas) |
| `FO` | Faroe Islands (the) | Faroe Islands |
| `GB` | United Kingdom of Great Britain and Northern Ireland (the) | United Kingdom of Great Britain and Northern Ireland |
| `GM` | Gambia (the) | Gambia |
| `HK` | Hong Kong | China, Hong Kong Special Administrative Region |
| `IO` | British Indian Ocean Territory (the) | British Indian Ocean Territory |
| `KM` | Comoros (the) | Comoros |
| `KP` | Korea (the Democratic People's Republic of) | Democratic People's Republic of Korea |
| `KR` | Korea (the Republic of) | Republic of Korea |
| `KY` | Cayman Islands (the) | Cayman Islands |
| `LA` | Lao People's Democratic Republic (the) | Lao People's Democratic Republic |
| `MD` | Moldova (the Republic of) | Republic of Moldova |
| `MF` | Saint Martin (French part) | Saint Martin (French Part) |
| `MH` | Marshall Islands (the) | Marshall Islands |
| `MO` | Macao | China, Macao Special Administrative Region |
| `MP` | Northern Mariana Islands (the) | Northern Mariana Islands |
| `NE` | Niger (the) | Niger |
| `NR` | Nauru | Naoero |
| `PH` | Philippines (the) | Philippines |
| `PS` | Palestine, State of | State of Palestine |
| `RU` | Russian Federation (the) | Russian Federation |
| `SD` | Sudan (the) | Sudan |
| `SH` | Saint Helena, Ascension and Tristan da Cunha | Saint Helena |
| `SJ` | Svalbard and Jan Mayen | Svalbard and Jan Mayen Islands |
| `SY` | Syrian Arab Republic (the) | Syrian Arab Republic |
| `TC` | Turks and Caicos Islands (the) | Turks and Caicos Islands |
| `TF` | French Southern Territories (the) | French Southern Territories |
| `TZ` | Tanzania, the United Republic of | United Republic of Tanzania |
| `UM` | United States Minor Outlying Islands (the) | United States Minor Outlying Islands |
| `US` | United States of America (the) | United States of America |
| `VA` | Holy See (the) | Holy See |
| `VG` | Virgin Islands (British) | British Virgin Islands |
| `VI` | Virgin Islands (U.S.) | United States Virgin Islands |
| `WF` | Wallis and Futuna | Wallis and Futuna Islands |

### Historical code coverage

A missing code can still appear in another table, in a comment, or in
the current Overview.

#### M49 retired or removed codes without a matching ISO 3166-3 numeric field (10)

| M49 code | UN M49 name |
| --- | --- |
| `062` | South-Central Asia |
| `230` | Ethiopia (now 231) |
| `274` | Gaza Strip |
| `280` | Federal Republic of Germany |
| `532` | Netherlands Antilles (the ISO record `ANHH` mentions `532` in its comment) |
| `680` | Sark |
| `736` | Sudan (now 729) |
| `830` | Channel Islands |
| `886` | Yemen |
| `890` | Socialist Federal Republic of Yugoslavia |

#### ISO 3166-3 numeric fields outside the M49 retired or removed tables (13)

| Numeric code | ISO 3166-3 record | Current UN M49 Overview entry |
| --- | --- | --- |
| `104` | `BUMM` Burma, Socialist Republic of the Union of | Myanmar |
| `112` | `BYAA` Byelorussian SSR Soviet Socialist Republic | Belarus |
| `180` | `ZRCD` Zaire, Republic of | Democratic Republic of the Congo |
| `204` | `DYBJ` Dahomey | Benin |
| `216` | `NQAQ` Dronning Maud Land | — |
| `249` | `FXFR` France, Metropolitan | — |
| `262` | `AIDJ` French Afars and Issas | Djibouti |
| `296` | `GEHH` Gilbert and Ellice Islands | Kiribati |
| `536` | `NTHH` Neutral Zone | — |
| `548` | `NHVU` New Hebrides | Vanuatu |
| `626` | `TPTL` East Timor | Timor-Leste |
| `716` | `RHZW` Southern Rhodesia | Zimbabwe |
| `854` | `HVBF` Upper Volta, Republic of | Burkina Faso |

#### ISO 3166-3 records without a numeric field (5)

| ISO 3166-3 alpha-4 | Former name |
| --- | --- |
| `BQAQ` | British Antarctic Territory |
| `FQHH` | French Southern and Antarctic Territories |
| `PZPA` | Panama Canal Zone |
| `SKIN` | Sikkim |
| `VDVN` | Viet-Nam, Democratic Republic of |

#### Codes in both historical sets (12)

- The ISO column shows the alpha-2 successor encoded by the former
  record when one is specified.
- M49 lists immediate successors by numeric code, including multiple
  successors for splits.

| Numeric code | ISO 3166-3 former record | UN M49 former name | ISO successor alpha-2 | M49 successor codes |
| --- | --- | --- | --- | --- |
| `128` | `CTKI` Canton and Enderbury Islands | Canton and Enderbury Islands | `CTKI` → `KI` | `296` |
| `200` | `CSHH` Czechoslovakia, Czechoslovak Socialist Republic | Czechoslovakia | `CSHH` has no single successor | `203`, `703` |
| `278` | `DDDE` German Democratic Republic | German Democratic Republic | `DDDE` → `DE` | `276` |
| `396` | `JTUM` Johnston Island | Johnston Island | `JTUM` → `UM` | `581` |
| `488` | `MIUM` Midway Islands | Midway Islands | `MIUM` → `UM` | `581` |
| `530` | `ANHH` Netherlands Antilles | Netherlands Antilles | `ANHH` has no single successor | `531`, `534`, `535` |
| `582` | `PCHH` Pacific Islands (trust territory) | Pacific Islands (Trust Territory) | `PCHH` has no single successor | `580`, `583`, `584`, `585` |
| `720` | `YDYE` Yemen, Democratic, People's Democratic Republic of | Democratic Yemen | `YDYE` → `YE` | `887` |
| `810` | `SUHH` USSR, Union of Soviet Socialist Republics | USSR | `SUHH` has no single successor | `031`, `051`, `112`, `233`, `268`, `398`, `417`, `428`, `440`, `498`, `643`, `762`, `795`, `804`, `860` |
| `849` | `PUUM` US Miscellaneous Pacific Islands | United States miscellaneous Pacific Islands | `PUUM` → `UM` | `581` |
| `872` | `WKUM` Wake Island | Wake Island | `WKUM` → `UM` | `581` |
| `891` | `CSXX` Serbia and Montenegro<br>`YUCS` Yugoslavia, (Socialist) Federal Republic of | Serbia and Montenegro | `CSXX` has no single successor<br>`YUCS` → `CS` | `499`, `688` |


### Unsupported

- No helpers or code examples for retrieving edge cases

#### Unplanned

- Historical changes lookup only has data going back to 1982
    - Older codes found only in archived print editions are unsupported.

#### References

- [UN M49 Changes](https://unstats.un.org/unsd/methodology/m49/#changes)
- [UN M49 FAQ](https://unstats.un.org/unsd/methodology/m49/#qa)
- [ISO 3166 glossary](https://www.iso.org/glossary-for-iso-3166.html)


## References

### Data

- [Data sources](../../../LICENSES/README.markdown#data-sources) and [sync instructions](../README.markdown#locale-reference-files)

### Standards

- [ISO 3166 country codes](https://www.iso.org/iso-3166-country-codes.html)
- [ISO 3166-1](https://www.iso.org/standard/72482.html)
- [UN M49 Overview](https://unstats.un.org/unsd/methodology/m49/overview/)
- [UN M49 geographic regions](https://unstats.un.org/unsd/methodology/m49/#geo-regions)
