# Locales

## Locale reference files

Manage countries, language tags, and subtags under **Locales** in Django
Admin. The language tag form also lets you edit its variants and extensions.

After installing the development dependencies and setting
`DJANGO_SECRET_KEY`, run the sync command from the repository root.

```sh
.venv/bin/python -B src/manage.py locale_sync_files
```

It refreshes 16 bundled snapshots in
`src/django_media_tracker/apps/locales/data/`. Wheels and source distributions
include those snapshots. Use `--help` to see the destination
options, such as `--un-m-49-path /tmp/country_un-m-49.csv`. The command skips
files whose contents are byte-for-byte identical. A download or
parsing failure preserves the affected file, and the command still attempts
the other datasets before reporting errors.

## Data sources

This table covers the 16 files refreshed by `locale_sync_files` and the
bundled Unicode license file. Dates are shown in UTC. An asterisk (`*`)
marks a local-file-mtime fallback because no remote modified date was
available. Since the sync command preserves timestamps for unchanged files
and does not log no-op syncs, Last Synced is the snapshot write date, not
necessarily the last date the command checked it.

<!-- locale-data-sources:start -->

| Data source | Bundled file | Format | Encoding | Snapshot | Remote Date | Last Synced |
| --- | --- | --- | --- | --- | --- | --- |
| [country details and reservations](https://raw.githubusercontent.com/lbajada/iso3166-scraper/main/countries/countries.json) | [country_iso-3166-1_details.json](data/country_iso-3166-1_details.json) | JSON | UTF-8 | Copy | 2026-12-03<a href="#remote-date-note">*</a> | 2026-12-03 |
| [ISO 3166-1 assignments](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-1.json), [country details and reservations](https://raw.githubusercontent.com/lbajada/iso3166-scraper/main/countries/countries.json), [English country names](https://raw.githubusercontent.com/inwebo/iso-3166-dataset/master/iso-3166-dataset-EN.csv) | [country_iso-3166-1_fallback.csv](data/country_iso-3166-1_fallback.csv) | CSV | UTF-8 | Derived<sup><a href="#derived-snapshot-note-1">1</a></sup> | 2026-12-03<a href="#remote-date-note">*</a> | 2026-12-03 |
| [ISO 3166-2 subdivisions](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-2.json) | [country_iso-3166-2.json](data/country_iso-3166-2.json) | JSON | UTF-8 | Copy | 2026-11-30<a href="#remote-date-note">*</a> | 2026-11-30 |
| [ISO 3166-3 former countries](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-3.json) | [country_iso-3166-3.json](data/country_iso-3166-3.json) | JSON | UTF-8 | Copy | 2026-11-30<a href="#remote-date-note">*</a> | 2026-11-30 |
| [UN M49 overview](https://unstats.un.org/unsd/methodology/m49/overview/) | [country_un-m-49.csv](data/country_un-m-49.csv) | CSV | UTF-8 | Derived<sup><a href="#derived-snapshot-note-2">2</a></sup> | 2026-12-04<a href="#remote-date-note">*</a> | 2026-12-04 |
| [UN M49 changes](https://unstats.un.org/unsd/methodology/m49/#changes) | [country_un-m-49_history.json](data/country_un-m-49_history.json) | JSON | UTF-8 | Derived<sup><a href="#derived-snapshot-note-3">3</a></sup> | 2026-12-01<a href="#remote-date-note">*</a> | 2026-12-01 |
| [ISO 639-2 list](https://www.loc.gov/standards/iso639-2/ISO-639-2_utf-8.txt) | [language_iso-639-2.txt](data/language_iso-639-2.txt) | Pipe-delimited text | UTF-8 | Copy | 2025-09-29 | 2026-11-30 |
| [ISO 639-2 code changes](https://www.loc.gov/standards/iso639-2/php/code_changes.php) | [language_iso-639-2_changes.csv](data/language_iso-639-2_changes.csv) | CSV | UTF-8 | Derived<sup><a href="#derived-snapshot-note-5">5</a></sup> | 2026-12-04 | 2026-12-04 |
| [ISO 639-3 language table](https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab) | [language_iso-639-3.tab](data/language_iso-639-3.tab) | Tab-delimited text | UTF-8 | Copy | 2026-10-15 | 2026-11-30 |
| [ISO 639-3 macrolanguage table](https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3-macrolanguages.tab) | [language_iso-639-3-macrolanguages.tab](data/language_iso-639-3-macrolanguages.tab) | Tab-delimited text | UTF-8 | Copy | 2026-10-15 | 2026-12-01 |
| [ISO 639-3 retirement table](https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3_Retirements.tab) | [language_iso-639-3-retirements.tab](data/language_iso-639-3-retirements.tab) | Tab-delimited text | UTF-8 | Copy | 2026-10-15 | 2026-12-01 |
| [ISO 639-5 list](https://www.loc.gov/standards/iso639-5/id.php) | [language_iso-639-5.csv](data/language_iso-639-5.csv) | CSV | UTF-8 | Derived<sup><a href="#derived-snapshot-note-4">4</a></sup> | 2026-12-03<a href="#remote-date-note">*</a> | 2026-12-03 |
| [ISO 15924 code list](https://www.unicode.org/iso15924/iso15924.txt) | [scripts_iso-15924.txt](data/scripts_iso-15924.txt) | Semicolon-delimited text | UTF-8 | Copy | 2025-04-25 | 2026-11-30 |
| [CLDR Script Metadata](https://raw.githubusercontent.com/unicode-org/cldr/main/tools/cldr-code/src/main/resources/org/unicode/cldr/util/data/Script_Metadata.csv) | [scripts_unicode-cldr-metadata.csv](data/scripts_unicode-cldr-metadata.csv) | CSV | UTF-8 | Copy | 2026-11-30<a href="#remote-date-note">*</a> | 2026-11-30 |
| [CLDR language containment](https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/languageGroup.xml) | [language_unicode-cldr-groups.xml](data/language_unicode-cldr-groups.xml) | XML | UTF-8 | Copy | 2026-12-01<a href="#remote-date-note">*</a> | 2026-12-01 |
| [IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry) | [language_iana-subtag-registry.txt](data/language_iana-subtag-registry.txt) | IANA registry text | UTF-8 | Copy | 2026-11-30 | 2026-12-03 |
| [Unicode data license](https://www.unicode.org/license.txt) | [unicode-license.txt](data/unicode-license.txt) | Plain text | UTF-8 | Copy<a href="#unicode-license-note">†</a> | 2026-01-05 | 2026-12-01 |

<!-- locale-data-sources:end -->

<a id="remote-date-note"></a>`*` The source returned no usable remote modification date, so this is the
bundled file's local modification date. For derived datasets assembled from
multiple sources, Remote Date is the earliest available source date.

<a id="unicode-license-note"></a>`†` The Unicode data license is bundled but is not refreshed by
`locale_sync_files`.

### Derived Snapshot Notes

1. <a id="derived-snapshot-note-1"></a>[country_iso-3166-1_fallback.csv](data/country_iso-3166-1_fallback.csv):
   Keeps only assigned countries missing from Country details. Combines their
   ISO codes and English name with the English table's `Independent` and
   `Remarks` values.
   - Omits all other assignment and English-table rows and fields.
2. <a id="derived-snapshot-note-2"></a>[country_un-m-49.csv](data/country_un-m-49.csv): Extracts the overview's
   country table into comma-delimited UTF-8 CSV.
   - Omits the surrounding HTML, page text, and presentation markup.
3. <a id="derived-snapshot-note-3"></a>[country_un-m-49_history.json](data/country_un-m-49_history.json): Extracts
   the five historical tables, maps their headings to change types, splits
   comma-separated codes into lists, and preserves footnotes.
   - Omits page markup and content outside those tables and their notes.
4. <a id="derived-snapshot-note-4"></a>[language_iso-639-5.csv](data/language_iso-639-5.csv): Converts the group
   table to CSV and repeats each referenced footnote's first line in its group
   row.
   - Omits `name_fr`, the French second line of `iso_639_2`, and the second
     (French) line of each footnote.
5. <a id="derived-snapshot-note-5"></a>[language_iso-639-2_changes.csv](data/language_iso-639-2_changes.csv)
   preserves the seven columns and row order of the published change table.
   - Omits page markup and content outside the change table.

The ISO 3166-1 country-details snapshot preserves assigned and reserved source
records. A derived fallback CSV combines the assignment and English fields
needed for assigned countries missing from that source. `iso3166_1.COUNTRIES`
combines these snapshots at load time, while `iso3166_1.RESERVED_CODES` reads
the details snapshot. Use `--iso-3166-1-details-path` and
`--iso-3166-1-fallback-path` to override their paths. Debian's `iso-codes` project supplies the ISO 3166-2
subdivision list and ISO 3166-3 former country list. The command saves them as
`data/country_iso-3166-2.json` and `data/country_iso-3166-3.json`.
Use `--iso-3166-2-path` or `--iso-3166-3-path` to override those destinations.
See the [geography README](geography/README.markdown) for lookup examples.
`locale_sync_files` saves the ISO 639-2 text as published in
`data/language_iso-639-2.txt`. It also saves the Library of Congress code
changes table as `data/language_iso-639-2_changes.csv`. Use
`--iso-639-2-changes-path` to override its destination.
The ISO 639-3 language, macrolanguage membership, and retirement tables are
saved in SIL's original tab-delimited format. The two supplemental files
are `data/language_iso-639-3-macrolanguages.tab` and
`data/language_iso-639-3-retirements.tab`. Use `--iso-639-3-macrolanguages-path`
or `--iso-639-3-retirements-path` to override their destinations.
[SIL code tables](https://iso639-3.sil.org/code_tables/download_tables)
The sync command extracts the English country and area table from the
[UN M49 Overview](https://unstats.un.org/unsd/methodology/m49/overview/),
which also uses that table for its browser export. The bundled CSV uses
commas and UTF-8. The conversion preserves the table's columns and
row order, including leading zeros in the codes.
The separate
`data/country_un-m-49_history.json` snapshot preserves the five tables and
footnotes in the UN's Changes section. Use `--un-m-49-history-path` to
override its destination. [UN M49 Changes](https://unstats.un.org/unsd/methodology/m49/#changes)

Use `unm49.HISTORY['200']` for Czechoslovakia's change records and its
immediate successors. `records` preserves each matching row and its referenced
footnotes. `successor_codes` lists the known three-digit codes, and `successors`
links to current countries or geographic entries, or to another history entry
when the successor code is itself historical. For example, `532` links to `530`
and Aruba (`533`). Successor codes are sorted numerically. The loader derives
links from the snapshot's change notes and footnotes, with annotated additions
for relationships documented only in prose or the 1999 print edition.
A code with no documented successor has an empty tuple.

The IANA registry is saved as published. The CLDR script metadata is saved as
`data/scripts_unicode-cldr-metadata.csv`. Use `--unicode-cldr-metadata-path`
to override that destination.
[Unicode CLDR Script Metadata](https://raw.githubusercontent.com/unicode-org/cldr/main/tools/cldr-code/src/main/resources/org/unicode/cldr/util/data/Script_Metadata.csv)

The CLDR language containment snapshot is stored as
`data/language_unicode-cldr-groups.xml`. Use
`--unicode-cldr-language-groups-path` to override its destination.
[CLDR language containment](https://unicode.org/reports/tr35/tr35-info.html#Supplemental_Language_Grouping) · [Unicode data license](data/unicode-license.txt)

For IANA lookups without a database, `locales.subtag.iana`
reads `data/language_iana-subtag-registry.txt` on first access. It exposes
`LANGUAGES`, `EXTLANGS`, `SCRIPTS`, `REGIONS`, `VARIANTS`,
`GRANDFATHERED`, and `REDUNDANT` as read-only mappings. Look up a subtag
or whole tag case-insensitively, as in `REGIONS['us']`, or iterate over
records with `REGIONS.values()`. Private-use region ranges expand into
individual codes such as `REGIONS['QM']` through `REGIONS['QZ']`. Private-use
language ranges likewise expand to individual entries in `LANGUAGES`.
The database sync imports each expanded subtag.

For ISO 639 lookups without a database, the `locales.language` modules
`iso639_1`, `iso639_2`, `iso639_3`, and `iso639_5` each expose a read-only
`LANGUAGES` mapping backed by bundled reference data. ISO 639-2
loads its own snapshot, including group and private-use codes. ISO 639-1
derives its alpha-2 entries from that collection. Both use the English
name from the ISO 639-2 snapshot for `name`.
Use `iso639_1.LANGUAGES['fr']`, `iso639_2.LANGUAGES['fre']`,
`iso639_3.LANGUAGES['fra']`, or `iso639_5.LANGUAGES['roa']` for a lookup.
The ISO 639-2 and ISO 639-3 collections accept available alternate codes.
For ISO 639-3, `LANGUAGES['zho'].members` lists the active member languages.
Use `MACROLANGUAGES['zho']` or `.memberships` on the language record to inspect
the published membership rows, including any retired members.
`iso639_3.resolve_language('fri')` follows an unambiguous retirement to `fry`.
Use `iso639_3.RETIREMENTS['bvs'].replacements` to inspect all known active
replacements for a split. A split resolves automatically only when every
branch leads to the same active identifier.

ISO 639-3 records expose `_scope` as a string-compatible `LanguageScope`
enum with values `I` (individual), `M` (macrolanguage), and `S` (special).
Their `_type` uses the string-compatible `LanguageType` enum with values
`L` (living), `E` (extinct), `H` (historical), `C` (constructed), and
`S` (special). The loader also accepts the legacy `A` (ancient) code.
The `_comment` field holds any comment supplied in the ISO 639-3 snapshot.
The `code` property returns the alpha-2 code for ISO 639-1, the
terminological alpha-3 code for ISO 639-2, and the alpha-3 identifier
for ISO 639-3 and ISO 639-5. ISO 639-5 groups expose their immediate
`parent` and a tuple of direct `children`. A top-level group has
`parent=None`, and a group without children returns an empty tuple.
`iso639_5.LANGUAGES['gem'].members` lists known individual ISO 639-3 languages
in code order, including members of descendant groups. The lookup follows
the ISO 639-5 hierarchy between groups and uses CLDR language containment
for individual membership. It expands SIL macrolanguage members where
applicable. CLDR omits `bih`, `crp`, and `hyx`. The Bihari and Armenian groups
use supplemental membership from the Library of Congress and Glottolog,
respectively. The Creoles and pidgins group uses its three published ISO
subgroups. These sources give every group a membership lookup. Coverage
depends on the source data and can be incomplete. ISO 639-2 remainder-group
classifications remain available separately through `group_type`.
[ISO 639-5 hierarchy](https://www.loc.gov/standards/iso639-5/hier.php) · [Library of Congress subject headings](https://www.loc.gov/aba/publications/Archived-LCSH39/B.pdf#page=202) · [Glottolog Armenic family](https://glottolog.org/resource/languoid/id/arme1241)

The `_notes` field contains the first line of the matching published footnote when
the group references a footnote.
ISO 639-5 records classify shared ISO 639-2 group codes using the
`iso639_5.LanguageGroupType` enum. `LANGUAGE_GROUP` has value `L` and
`REMAINDER_GROUP` has value `R`.
An ISO 639-2 record's `group_type` returns the classification published for
its code in ISO 639-5, or `None` when no classification is available.
Use `.values()` to iterate over records, including language groups and
families in ISO 639-5. Ranges such as `qaa-qtz` and `qaa..qtz` expand into
individual codes.

ISO 639-1 deprecated `sh` (Serbo-Croatian) on February 18, 2000 because
Serbian (`sr`), Croatian (`hr`), and Bosnian (`bs`) had individual codes.
The ISO 639-1 collection omits `sh`. ISO 639-3 retains it as a historical
alpha-2 cross-reference for the Serbo-Croatian macrolanguage (`hbs`).
[Library of Congress change history](https://www.loc.gov/standards/iso639-2/php/code_changes_bycode.php?code_ID=513)

The bundled IANA registry lists `sh` as a BCP 47 macrolanguage subtag
without a deprecation date or a single `Preferred-Value`. Its comment
favors `sr`, `hr`, or `bs` for most modern uses.
[IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry)

Typed IANA primary language subtags expose their required ISO 639 record
through `language`. Alpha-2 subtags use ISO 639-1. Alpha-3 subtags use
exact ISO 639-2 terminological, ISO 639-3, or ISO 639-5 codes in that order.
Withdrawn codes can link to their original retirement records.
Private-use subtags from `qaa` through `qtz` link to ISO 639-2 reservations.
The typed collection reports unresolved codes on first access.
The supplemental `asw` record reflects the 2026 ISO 639 change to
Australian Indigenous Sign Languages with collective scope.
[RFC 5646 §2.2.1](https://www.rfc-editor.org/rfc/rfc5646.html#section-2.2.1) ·
[IETF language-subtag change record](https://mailarchive.ietf.org/arch/msg/ietf-languages/5omw-R9Mf1vricd2N0DDDXR4K5A/)

ISO 3166-1 country records and UN M49 geographic nodes expose
`iana_region` for their exact IANA match. IANA region records link back
through `iso_country` for alpha-2 codes and `unm49_geography` for numeric
codes. For example, IANA `TW` links to Taiwan's ISO record, and `021`
links to Northern America. A link returns `None` when its snapshot has
no matching entry. IANA `003` links to the North America grouping.
UN M49 country and area records also expose `iana_region`, using only their
numeric M49 code. IANA region records can resolve those entries by alpha-2
or numeric M49 code through `unm49_country`.
The required `region` link resolves alpha-2 subtags to exact ISO 3166-1
assignments, reservations, or user-assigned codes, with an exact former
alpha-2 match from ISO 3166-3 where available. Three-digit subtags
resolve to exact UN M49 geographic nodes, groupings, countries, or areas.
The typed region collection rejects unresolved codes when first accessed.

For script lookups without a database, the `locales.script` modules
`iso15924`, `unicode_cldr`, and `meta` each expose a read-only `SCRIPTS`
mapping. The ISO 15924 snapshot keeps the publisher's semicolon-delimited
text in `data/scripts_iso-15924.txt`.
The collections load their snapshots on first access. Iterate over
`SCRIPTS.values()` to get script objects or index by code, such as
`meta.SCRIPTS['Arab']`. The combined mapping retains codes from either
source and exposes both sets of attributes, including `rtl` from CLDR.
CLDR flag values of `yes` and `no` are exposed as Python booleans.
The `Shaping Req?` flag also preserves `min` as a string. Unrecognized
flag values are exposed as `None`.

For country lookups without a database, `locales.geography.iso3166_1`,
`unm49`, and `meta` each expose a read-only `COUNTRIES` mapping backed by
the saved country snapshots in `data/`. Look up alpha-2 codes
case-insensitively with `meta.COUNTRIES['ad']`. All three collections also
accept case-insensitive alpha-3 codes, such as `meta.COUNTRIES['and']`.
Iterate over records with `meta.COUNTRIES.values()`. The combined collection
and geographic `countries` mappings also accept three-digit
ISO numeric codes, such as `meta.COUNTRIES['020']` for Andorra.
Use `unm49.COUNTRIES['020']` to look up the UN record directly by M49 code.
A UN area without an alpha-2 code uses its
three-digit M49 code as its key. The combined mapping retains entries
from either source and prefers the ISO short name for its `name` property.
Geography records expose read-only `name` and `code` properties. The ISO
3166-1 code is alpha-2, the ISO 3166-2 code is the full subdivision code,
the ISO 3166-3 code is alpha-4, and the UN M49 code is numeric. A combined
record's `code` is its collection key.
ISO 3166-1 `_independent` values are exposed as booleans: `Yes` becomes `True`,
`No` becomes `False`, and an empty source value becomes `None`. Dates in
`_change_history` entries are exposed as Python `datetime.date` objects.

The UN M49 flags for least developed countries, landlocked developing
countries, and small island developing states are booleans. A non-empty
source value means `True`, and an empty or missing value means `False`.

The UN M49 geographic collections are `unm49.PLANETS`, `unm49.REGIONS`,
`unm49.SUBREGIONS`, and `unm49.INTERMEDIATE_REGIONS`. Look up entries by
three-digit string codes such as `unm49.PLANETS['001']`. Each entry exposes
`children` for its geographic subdivisions. Index the entry directly to
look up a geographic child, as in `unm49.PLANETS['001']['150']`. A subdivision's
`parent` links back to its nearest classified ancestor.

Each entry's `countries` mapping contains the combined country and area
records whose deepest UN M49 classification is that entry. For example, use
`unm49.PLANETS['001']['150']['039'].countries['AD']` for Andorra and
`unm49.PLANETS['001'].countries['AQ']` for Antarctica. Records without a UN M49
classification are grouped under `unm49.PLANETS['']`, as in
`unm49.PLANETS[''].countries['TW']`.
On a UN M49 country record, `parent` links back to the geographic entry
that lists it, as in `unm49.COUNTRIES['AD'].parent`.
Use `planet`, `region`, `subregion`, or `intermediate_region` to look up a
specific level. Optional levels with no code return `None`.
The combined record exposes the same geographic properties and `parent`,
as in `geography.COUNTRIES['AD'].region`. For ISO-only countries, the four level
properties return `None` and `parent` returns the unclassified root.

The UN M49 grouping `unm49.GROUPINGS['003']` represents North America.
Its `children` mapping links to Northern America (`021`), Central America
(`013`), and the Caribbean (`029`). Its `countries` mapping includes the
countries and areas of all three members. The member regions retain their
parents in the geographic hierarchy. [UN M49 methodology](https://unstats.un.org/unsd/methodology/m49/)

In the same package, look up subdivisions by full code with
`iso3166_2.SUBDIVISIONS['ad-02']` and former countries by four-letter code
with `iso3166_3.COUNTRIES['anhh']`. Both mappings load their saved JSON in
`data/` on first access. Use `.values()` to iterate over the records.
`subdivision.parent` returns the parent subdivision when the snapshot defines
one, or resolves the country through `geography.COUNTRIES` otherwise. On a
combined country record, `country.children` lists its immediate subdivisions.
Each subdivision's `children` lists its own immediate subdivisions. Both
mappings accept suffixes and full codes case-insensitively. For example,
`geography.COUNTRIES['AZ']['NX'].children['AZ-BAB']` looks up Babək under Naxçıvan.
Use `iso3166_2.SUBDIVISIONS['AZ-BAB']` to look it up by full code directly.
The loader splits the snapshot's full subdivision code into `_parent_code`
and `_alpha2`. For `AD-02`, these are `AD` and `02`.

The ISO 3166-1 and combined country collections accept historical codes
with a single current replacement. For example, `BU`, `BUR`, and `BUMM`
resolve to Myanmar, and `UK` resolves to `GB`. Current codes take precedence
over historical reuse. For a split with no single replacement, use an exact
alpha-4 code in `iso3166_3.COUNTRIES` to retrieve the former record.
[ISO 3166-3 splits with no single successor](geography/README.markdown#iso-3166-3-splits-with-no-single-successor)
[ISO 3166 glossary](https://www.iso.org/ru/glossary-for-iso-3166.html)

The `locales` models store ISO 3166-1 countries and BCP 47 tags.
A structured tag links to a primary language and can add an extlang, script, region,
ordered variants, extensions, and a private-use suffix. Numeric UN M49
regions can stand on their own, as in `es-419`. Primary subtags can record
their ISO 639-3 language type and IANA deprecation date. Primary and
extended subtags store IANA scope, defaulting to `individual` when
`Scope:` is absent.

The database import stores IANA registration and deprecation dates
on subtags, including extlangs, and on registered grandfathered and
redundant whole tags. Rerun `locale_sync_db` after migrating to populate
those dates on existing records. Both dates are visible in Django Admin.

Run `make data.migrate` to create the tables, then import the synced files
with `.venv/bin/python -B src/manage.py locale_sync_db`. The import uses
the same path options and defaults as `locale_sync_files`. It refreshes
countries and registered subtags, seeds current primary tags and registered
IANA whole tags, and preserves unrelated rows. It reads assigned countries
from the ISO 3166-1 details and fallback snapshots and uses the ISO 639-5
CSV for language group names. Each successful import records the IANA
registry's `File-Date`. If any input fails, the database changes roll back.

Use `Language.from_string('sr-Latn-RS')` to build an unsaved language tag
from the imported subtags. It raises Django's `ValidationError` for invalid
syntax, unknown registered subtags, or tags outside the model's scope.
Call `save()` to store the tag and its variants and extensions together.
Extensions accept any ASCII letter or digit singleton except `x`, which
introduces private use. The parser checks extension syntax and rejects
duplicate singletons.
The parser also accepts grandfathered tags such as `i-klingon` and
private-use-only tags such as `x-example`, which have no primary language.
The database sync imports grandfathered tags, including deprecated ones.
Fetch an already imported tag with
`Language.objects.get(grandfathered_tag='i-klingon')`.

Pass `canonicalize=True` to apply IANA preferred values from the bundled
registry. For example, `Language.from_string('i-klingon', canonicalize=True)`
produces `tlh`, and `en-BU` becomes `en-MM`. A deprecated tag with no
preferred value can still be represented with its original code.
[RFC 5646 canonicalization](https://www.rfc-editor.org/rfc/rfc5646.html#section-4.5)

## Standalone BCP 47 tags

Use `iana.LanguageTag` for file-backed tag validation without a database.
It accepts a full string or keyword components, such as
`iana.LanguageTag(language='sr', script='Latn', region='RS')`.
Pass variants and private-use subtags as ordered sequences. Pass extensions
as ordered `(singleton, payload)` pairs, such as `('u', 'ca-gregory')`.

`is_valid` checks syntax, registrations, and extlang and variant prefixes.
Rendering an invalid tag raises `ValueError`. Rendering defaults to
canonical form, so `bh` becomes `bih` and `en-Latn` becomes `en`.
Set `canonicalize=False` to retain the supplied subtags with conventional
casing. The standalone validator checks registration and framing for
`t` and `u` extensions. Their payload semantics are outside its scope.
[RFC 5646](https://www.rfc-editor.org/rfc/rfc5646.html)

### Observed language tags

Extract tags from a saved UTF-8 HTML response with the standalone corpus
command. Supply the original URL and capture date for provenance.

```sh
PYTHONPATH=src .venv/bin/python -B -m django_media_tracker.apps.locales.subtag.corpus \
  var/iana-tag-corpus/wikipedia.html var/iana-tag-corpus/observations.csv \
  --source https://www.wikipedia.org/ --capture-date 2026-12-08
```

The CSV records case and whitespace as observed in parsed attributes,
counts by field, the registry date and checksum, and the project's
validation and canonicalization results. Those results are diagnostic.
Review cases against RFC 5646 and the registry before adding them to the
offline test suite.

The same command imports local copies of CLDR's `availableLocales.json`
with `--format cldr` and Firefox's `all-locales` with `--format firefox`.
Pass the downloaded file as the first argument, a separate CSV path as
the second, and the download URL and date as provenance. CLDR uses the
`full` list. The exports retain source identifiers such as Firefox's
`ja-JP-mac` even when they fail project validation.
[CLDR locale list](https://raw.githubusercontent.com/unicode-org/cldr-json/main/cldr-json/cldr-core/availableLocales.json) ·
[Firefox locale list](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/browser/locales/all-locales)

For a broader sample, start with the published HTTP Archive queries for
the June 2024 crawl. Export grouped values without the chart's
lowercasing, trimming, and frequency cutoff. Dry-run the query before
scanning the archive. The saved-HTML command can also process individual
UTF-8 captures extracted from Common Crawl WARC files.
[HTTP Archive markup analysis](https://almanac.httparchive.org/en/2024/markup#document-language) ·
[HTTP Archive hreflang analysis](https://almanac.httparchive.org/en/2024/seo#hreflang-implementation)

## BCP 47 Country Support

| Area | What works | What's missing |
| --- | --- | --- |
| **ISO 3166** | Local loaders cover ISO 3166-1 countries, ISO 3166-2 subdivisions, and ISO 3166-3 former countries. All 249 ISO 3166-1 records in the local snapshot link to their IANA alpha-2 region subtags. Country lookups resolve unambiguous historical replacements and aliases. | A historical split can have multiple successors. Its former record is available by alpha-4 code. |
| **UN M49** | Countries and areas are reachable through their geographic hierarchy. All 30 coded geographic nodes in the local snapshot and the North America grouping (`003`) link to IANA. | The hierarchy covers the UN Overview table, with North America provided as a cross-branch grouping. [UN M49 methodology](https://unstats.un.org/unsd/methodology/m49/) |
| **IANA region subtags** | The local registry exposes 343 individual region entries, including all 42 private-use codes. Django imports those private-use codes as region subtags and preserves `Preferred-Value`, descriptions, and comments. | — |
| **BCP 47** | `Language.from_string()` handles structured, grandfathered, and private-use-only tags. Pass `canonicalize=True` to apply IANA preferred values. | Extension validation covers syntax and duplicate singletons. Extension-specific rules are outside its scope. [RFC 5646 syntax](https://www.rfc-editor.org/rfc/rfc5646.html#section-2.1) |
