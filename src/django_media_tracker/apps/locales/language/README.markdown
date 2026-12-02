# Language codes

The `locales.language` package provides Python lookups for ISO 639-1,
ISO 639-2, ISO 639-3, and ISO 639-5. Each module exposes a read-only
`LANGUAGES` collection backed by bundled reference data. See the
[locales README](../README.markdown) for snapshot sync and lookup examples.

## Discrepancies

These comparisons use the bundled snapshots. For ISO 639-2, comparisons
by alpha-3 code use the terminological code when a bibliographic alias
exists.

| Parts | Difference |
| --- | --- |
| ISO 639-1 and ISO 639-2 | The app derives all 183 ISO 639-1 entries from the alpha-2 fields in the ISO 639-2 snapshot. The two collections expose the same alpha-2 codes. |
| ISO 639-1, ISO 639-2, and ISO 639-3 | The 183 shared alpha-2 codes agree. ISO 639-3 also retains `sh` as a cross-reference for Serbo-Croatian (`hbs`). The ISO 639-1 collection excludes `sh`. |
| ISO 639-2 and ISO 639-3 | Of the 63 ISO 639-3 macrolanguages, 59 have ISO 639-2 codes. The other four are `bnc`, `hbs`, `kln`, and `luy`. ISO 639-2 also has collective group codes, such as `afa`, which are outside ISO 639-3. |
| ISO 639-2 and ISO 639-5 | The snapshots share 65 collective codes. ISO 639-5 classifies 29 as language groups and 36 as remainder groups for ISO 639-2 use. ISO 639-2's `him` (Himachali languages) has no ISO 639-5 entry, and 50 ISO 639-5 group codes have no ISO 639-2 entry. |
| ISO 639-3 and ISO 639-5 | None of the 63 ISO 639-3 macrolanguage codes appears among the 115 ISO 639-5 group codes. ISO 639-5 `.members` links groups to individual ISO 639-3 languages using supplemental data. |

[ISO 639-2 FAQ](https://www.loc.gov/standards/iso639-2/faq.html) · [ISO 639-3 scope](https://iso639-3.sil.org/about/scope) · [ISO 639-5 hierarchy](https://www.loc.gov/standards/iso639-5/hier.php)

## Unsupported

### ISO 639-1

There is no independent ISO 639-1 snapshot or historical lookup by date.
Records expose the alpha-2 code and English name derived from ISO 639-2.
Historical `sh` lookup is available through ISO 639-3.

### ISO 639-2

The loader reads the publisher's bilingual table and exposes its English
names. French names are unavailable through the collection. Group
classification depends on a matching ISO 639-5 entry, so `him` has no
`group_type`. There is no dedicated ISO 639-2 retirement or historical
lookup. [ISO 639-2 code list and changes](https://www.loc.gov/standards/iso639-2/)

### ISO 639-3

The Python collection supports SIL macrolanguage memberships and retired
codes, including effective dates and known replacement candidates. There
is no lookup for the full code list as it existed on a given date. A split
with several active candidates requires a choice from the calling code.
Django's macrolanguage links come from IANA. Django has no dedicated
models for SIL membership or retirement records.
[SIL code tables](https://iso639-3.sil.org/code_tables/download_tables)

### ISO 639-5

All 115 bundled groups have known individual members through the ISO group
hierarchy, CLDR containment, SIL macrolanguage data, and documented
supplements. The ISO table supplies relationships between groups. It does
not supply an exhaustive roster of individual languages, so `.members`
can omit languages outside those sources. The loader exposes the first
line of a group footnote. The full text remains in the bundled snapshot.
[ISO 639-5 hierarchy](https://www.loc.gov/standards/iso639-5/hier.php) · [CLDR language containment](https://unicode.org/reports/tr35/tr35-info.html#Supplemental_Language_Grouping)
