# Geography

The geography package provides local lookups for ISO 3166 countries and
subdivisions and for UN M49 countries, areas, and regions.

`iso3166_1.COUNTRIES` accepts all user-assigned ISO 3166-1 codes. The
alpha-2 codes are `AA`, `QM`–`QZ`, `XA`–`XZ`, and `ZZ`. The alpha-3
ranges are `AAA`–`AAZ`, `QMA`–`QZZ`, `XAA`–`XZZ`, and `ZZA`–`ZZZ`.
The numeric range is `900`–`999`. Each placeholder stores the requested code
without an assigned country name. Iterate over the placeholders with
`iso3166_1.USER_ASSIGNED` or over the published country and area
assignments with `iso3166_1.COUNTRIES`.

`iso3166_1.RESERVED_CODES` covers exceptional, transitional, and indeterminate
reservations in the bundled ISO Online Browsing Platform mirror. It accepts
alpha-2 codes and any associated alpha-3 or numeric codes present in the source.
For example, `RESERVED_CODES['AC']` and `RESERVED_CODES['ASC']` return the same
reservation. Use `RESERVED_CODES.lookup_all('891')` for a numeric code shared by
multiple records. It returns the reservations for `CS` and `YU`. A direct
lookup requires exactly one match. Country resolution stays in `COUNTRIES`,
where `UK` still resolves to `GB`. The sync corrects the mirror's Ascension
Island row to `AC` / `ASC` using ISO's published decoding table.
[ISO reservation categories](https://www.iso.org/glossary-for-iso-3166.html) · [ISO decoding table](https://gtldresult.icann.org/applicationstatus/applicationdetails%3Adownloadattachment/99237?t%3Aac=1481#page=1)

## Discrepancies

### UN M49

The tables compare the bundled UN M49 Overview and Changes snapshots with
the bundled ISO 3166-1 and ISO 3166-3 snapshots. The 248 shared current
entries agree on all alpha-2, alpha-3, and three-digit codes.
[UN M49 Overview](https://unstats.un.org/unsd/methodology/m49/overview/) · [ISO 3166-1](https://www.iso.org/standard/72482.html)

#### Current country and area coverage

Taiwan is the sole entry present in only one bundled current snapshot.
The Kosovo row documents the UN's statistical-use code, which is outside
the Overview. [UN M49 FAQ](https://unstats.un.org/unsd/methodology/m49/#qa)

| Country or area | Bundled ISO 3166-1 | UN M49 |
| --- | --- | --- |
| Taiwan (Province of China) | `TW` / `TWN` / `158` | Included under China (`156`) in the Overview. The UN permits `158` for strictly statistical use. |
| Kosovo | No separate entry | Included under Serbia (`688`) in the Overview. The UN permits `412` for strictly statistical use. |

#### English display names

All 43 literal name differences among the shared current entries are
listed below, including the capitalization-only difference for `MF`.
The combined country record uses the ISO name. The names are the values
in the bundled snapshots.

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

#### Geographic scope and other code assignments

ISO 3166-2 subdivisions and M49 statistical groups cover different
geographic levels. The reserved-alias row describes the app's lookup
behavior. [UN M49 geography](https://unstats.un.org/unsd/methodology/m49/#geo-regions) · [UN M49 FAQ](https://unstats.un.org/unsd/methodology/m49/#qa) · [ISO 3166 country codes](https://www.iso.org/iso-3166-country-codes.html) · [ISO 3166 glossary](https://www.iso.org/glossary-for-iso-3166.html)

| Category | ISO 3166 | UN M49 |
| --- | --- | --- |
| Statistical geography | No equivalent ISO 3166 hierarchy. | Numeric codes for the world, regions, subregions, intermediate regions, and groupings. |
| Administrative subdivisions | ISO 3166-2 assigns country-prefixed subdivision codes. | No equivalent M49 subdivision hierarchy. |
| Exceptionally reserved `UK` | The ISO collection resolves `UK` to `GB`. | The M49 collection accepts `GB`, `GBR`, and `826`. A lookup for `UK` returns no entry. |
| User-assigned alpha-2 | `AA`, `QM`–`QZ`, `XA`–`XZ`, `ZZ`. | M49 assigns numerical codes. |
| User-assigned alpha-3 | `AAA`–`AAZ`, `QMA`–`QZZ`, `XAA`–`XZZ`, `ZZA`–`ZZZ`. | M49 assigns numerical codes. |
| User-assigned numeric | `900`–`999`. | `900`–`999`. |

#### Historical code coverage

This comparison uses the numeric fields of ISO 3166-3 records and the
M49 Changes tables for codes no longer in use or removed. A listing on only
one side means the code is absent from the other comparison set. A code
can still appear in another table, in a comment, or in the current
Overview. [UN M49 Changes](https://unstats.un.org/unsd/methodology/m49/#changes) · [ISO 3166 glossary](https://www.iso.org/glossary-for-iso-3166.html)

**M49 retired or removed codes without a matching ISO 3166-3 numeric field (10)**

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

**ISO 3166-3 numeric fields outside the M49 retired or removed tables (13)**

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

**ISO 3166-3 records without a numeric field (5)**

| ISO 3166-3 alpha-4 | Former name |
| --- | --- |
| `BQAQ` | British Antarctic Territory |
| `FQHH` | French Southern and Antarctic Territories |
| `PZPA` | Panama Canal Zone |
| `SKIN` | Sikkim |
| `VDVN` | Viet-Nam, Democratic Republic of |

**Codes in both historical sets (12)**

The ISO column shows the alpha-2 successor encoded by the former record
when one is specified. M49 lists immediate successors by numeric code,
including multiple successors for splits.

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

### ISO 3166

- **ISO 3166-1.** The 248 shared current entries agree on their codes.
  ISO lists Taiwan separately as `TW` / `TWN` / `158`. The UN permits `158`
  for statistical use, and its Overview treats Taiwan as part of China
  (`156`). ISO also distinguishes reserved and user-assigned alphabetic
  codes. Both standards allow `900`–`999` for local use. See
  [current country and area coverage](#current-country-and-area-coverage),
  [English display names](#english-display-names), and
  [other code assignments](#geographic-scope-and-other-code-assignments).
- **ISO 3166-2.** ISO codes administrative subdivisions within a country.
  M49 codes statistical regions and groupings that can span countries.
  [Geographic scope](#geographic-scope-and-other-code-assignments)
- **ISO 3166-3.** ISO uses alpha-4 codes for former country names. The same
  three-digit code can appear on an ISO former record and remain current
  in M49, as with `104` for Burma and Myanmar. M49 can also list several
  numeric successors where the ISO former record encodes no single
  successor. [Historical code comparison](#historical-code-coverage)

#### ISO 3166-3 Splits With No Single Successor

The local ISO 3166-3 snapshot contains eight former countries or
territories with no single successor. Look up the historical record by
its alpha-4 code in `iso3166_3.COUNTRIES`.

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

Yugoslavia (`YUCS`) names `CS` as its immediate successor. That code
also has no single current successor, so `YUCS` remains unresolved
in current-country lookups.

## Unsupported

### UN M49

Historical lookup through `unm49.HISTORY` covers the UN Statistics Division's
online Changes tables, which document changes since 1982, with a few
supplemental successor links. Older codes found only in archived print
editions are unsupported. There are no current plans to add lookup support
for those codes. [UN M49 Changes](https://unstats.un.org/unsd/methodology/m49/#changes)

### ISO 3166

| Area | Unsupported behavior |
| --- | --- |
| ISO 3166-1 assignments and reservations | There is no lookup for which assignments or reservations were in effect on a given date. `RESERVED_CODES` exposes the bundled records and their categories without evaluating conditions on how a reservation may be used. |
| ISO 3166-2 subdivisions | The Python collection exposes the bundled subdivision hierarchy. There is no historical subdivision lookup by code or date. |
| ISO 3166-3 former country names | Former records are available by alpha-4 code. The ISO lookup does not enumerate successor sets for splits with multiple successors. |
| Django storage | Reserved ISO 3166-1 elements, ISO 3166-2 subdivisions, and ISO 3166-3 former country records have no dedicated Django models. |
