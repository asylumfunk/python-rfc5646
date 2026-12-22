# Data licensing and redistribution

- The original project code is licensed under AGPL-3.0-only.
- Upstream data retains its own terms.
- This audit covers the snapshot files listed in `pyproject.toml`.
- The [source inventory](#data-sources)
  records observed upstream and local snapshot dates and the
  transformations used to build derived files.
- A local write date does not establish an upstream revision.

## Release Status

- Hold public uploads while the package includes restricted or
  unverified files.
    - “Cleared” records the project’s decision to include a snapshot
      under the documented terms or basis.
    - “Restricted” means published terms limit redistribution.
    - “Unverified” means the record below does not establish a
      redistribution basis for that snapshot.


## Data sources

This table covers the files refreshed by `rfc5646-refresh`.
Dates are shown in UTC.

<!-- locale-data-sources:start -->

| Bundled file | Data source | Format | Encoding | Snapshot | Status | Remote Date | Last Synced |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [country_iso-3166-1.csv](../src/rfc5646/data/country_iso-3166-1.csv) | [inwebo English country data](https://raw.githubusercontent.com/inwebo/iso-3166-dataset/master/iso-3166-dataset-EN.csv), [Debian assignment comparison](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-1.json) | CSV | UTF-8 | Copy<sup><a href="#snapshot-note-1">1</a></sup> | Cleared | 2026-12-12<a href="#remote-date-note">*</a> | 2026-12-12 |
| [country_iso-3166-1_reserved.csv](../src/rfc5646/data/country_iso-3166-1_reserved.csv) | [ISO 3166 scraper](https://raw.githubusercontent.com/lbajada/iso3166-scraper/main/countries/countries.json), [inwebo English country data](https://raw.githubusercontent.com/inwebo/iso-3166-dataset/master/iso-3166-dataset-EN.csv), [Debian assignment comparison](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-1.json) | CSV | UTF-8 | Derived<sup><a href="#snapshot-note-2">2</a></sup> | Cleared | 2026-12-12<a href="#remote-date-note">*</a> | 2026-12-12 |
| [country_iso-3166-2.json](../src/rfc5646/data/country_iso-3166-2.json) | [ISO 3166-2 subdivisions](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-2.json) | JSON | UTF-8 | Copy<sup><a href="#snapshot-note-3">3</a></sup> | Cleared | 2026-11-30<a href="#remote-date-note">*</a> | 2026-11-30 |
| [country_iso-3166-3.json](../src/rfc5646/data/country_iso-3166-3.json) | [ISO 3166-3 former countries](https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-3.json) | JSON | UTF-8 | Copy<sup><a href="#snapshot-note-4">4</a></sup> | Cleared | 2026-11-30<a href="#remote-date-note">*</a> | 2026-11-30 |
| [country_un-m-49.csv](../src/rfc5646/data/country_un-m-49.csv) | [UN M49 overview](https://unstats.un.org/unsd/methodology/m49/overview/) | CSV | UTF-8 | Derived<sup><a href="#snapshot-note-5">5</a></sup> | Cleared | 2026-12-04<a href="#remote-date-note">*</a> | 2026-12-04 |
| [country_un-m-49_history.json](../src/rfc5646/data/country_un-m-49_history.json) | [UN M49 changes](https://unstats.un.org/unsd/methodology/m49/#changes) | JSON | UTF-8 | Derived<sup><a href="#snapshot-note-6">6</a></sup> | Cleared | 2026-12-01<a href="#remote-date-note">*</a> | 2026-12-01 |
| [language_iana-subtag-registry.txt](../src/rfc5646/data/language_iana-subtag-registry.txt) | [IANA Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry) | IANA registry text | UTF-8 | Copy<sup><a href="#snapshot-note-7">7</a></sup> | Cleared | 2026-11-30 | 2026-12-03 |
| [language_iso-639-2.txt](../src/rfc5646/data/language_iso-639-2.txt) | [ISO 639-2 list](https://www.loc.gov/standards/iso639-2/ISO-639-2_utf-8.txt) | Pipe-delimited text | UTF-8 | Copy<sup><a href="#snapshot-note-8">8</a></sup> | Cleared | 2025-09-29 | 2026-11-30 |
| [language_iso-639-2_changes.csv](../src/rfc5646/data/language_iso-639-2_changes.csv) | [ISO 639-2 code changes](https://www.loc.gov/standards/iso639-2/php/code_changes.php) | CSV | UTF-8 | Derived<sup><a href="#snapshot-note-9">9</a></sup> | Cleared | 2026-12-04 | 2026-12-04 |
| [language_iso-639-3.tab](../src/rfc5646/data/language_iso-639-3.tab) | [ISO 639-3 language table](https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab) | Tab-delimited text | UTF-8 | Copy<sup><a href="#snapshot-note-10">10</a></sup> | Cleared | 2026-10-15 | 2026-11-30 |
| [language_iso-639-3-macrolanguages.tab](../src/rfc5646/data/language_iso-639-3-macrolanguages.tab) | [ISO 639-3 macrolanguage table](https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3-macrolanguages.tab) | Tab-delimited text | UTF-8 | Copy<sup><a href="#snapshot-note-11">11</a></sup> | Cleared | 2026-10-15 | 2026-12-01 |
| [language_iso-639-3-retirements.tab](../src/rfc5646/data/language_iso-639-3-retirements.tab) | [ISO 639-3 retirement table](https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3_Retirements.tab) | Tab-delimited text | UTF-8 | Copy<sup><a href="#snapshot-note-12">12</a></sup> | Cleared | 2026-10-15 | 2026-12-01 |
| [language_iso-639-5.csv](../src/rfc5646/data/language_iso-639-5.csv) | [ISO 639-5 list](https://www.loc.gov/standards/iso639-5/id.php) | CSV | UTF-8 | Derived<sup><a href="#snapshot-note-13">13</a></sup> | Cleared | 2026-12-03<a href="#remote-date-note">*</a> | 2026-12-03 |
| [language_unicode-cldr-groups.xml](../src/rfc5646/data/language_unicode-cldr-groups.xml) | [CLDR language containment](https://raw.githubusercontent.com/unicode-org/cldr/main/common/supplemental/languageGroup.xml) | XML | UTF-8 | Copy<sup><a href="#snapshot-note-14">14</a></sup> | Cleared | 2026-12-01<a href="#remote-date-note">*</a> | 2026-12-01 |
| [scripts_iso-15924.txt](../src/rfc5646/data/scripts_iso-15924.txt) | [ISO 15924 code list](https://www.unicode.org/iso15924/iso15924.txt) | Semicolon-delimited text | UTF-8 | Copy<sup><a href="#snapshot-note-15">15</a></sup> | Cleared | 2025-04-25 | 2026-11-30 |
| [scripts_unicode-cldr-metadata.csv](../src/rfc5646/data/scripts_unicode-cldr-metadata.csv) | [CLDR Script Metadata](https://raw.githubusercontent.com/unicode-org/cldr/main/tools/cldr-code/src/main/resources/org/unicode/cldr/util/data/Script_Metadata.csv) | CSV | UTF-8 | Copy<sup><a href="#snapshot-note-16">16</a></sup> | Cleared | 2026-11-30<a href="#remote-date-note">*</a> | 2026-11-30 |
| [cldr/common/bcp47/transform-destination.xml](../src/rfc5646/data/cldr/common/bcp47/transform-destination.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform-destination.xml) | XML | UTF-8 | Copy | Cleared | 2022-01-31 | 2026-12-16 |
| [cldr/common/bcp47/transform.xml](../src/rfc5646/data/cldr/common/bcp47/transform.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform.xml) | XML | UTF-8 | Copy | Cleared | 2022-02-04 | 2026-12-16 |
| [cldr/common/bcp47/transform_hybrid.xml](../src/rfc5646/data/cldr/common/bcp47/transform_hybrid.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform_hybrid.xml) | XML | UTF-8 | Copy | Cleared | 2017-02-07 | 2026-12-16 |
| [cldr/common/bcp47/transform_ime.xml](../src/rfc5646/data/cldr/common/bcp47/transform_ime.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform_ime.xml) | XML | UTF-8 | Copy | Cleared | 2015-07-16 | 2026-12-16 |
| [cldr/common/bcp47/transform_keyboard.xml](../src/rfc5646/data/cldr/common/bcp47/transform_keyboard.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform_keyboard.xml) | XML | UTF-8 | Copy | Cleared | 2015-07-16 | 2026-12-16 |
| [cldr/common/bcp47/transform_mt.xml](../src/rfc5646/data/cldr/common/bcp47/transform_mt.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform_mt.xml) | XML | UTF-8 | Copy | Cleared | 2015-07-16 | 2026-12-16 |
| [cldr/common/bcp47/transform_private_use.xml](../src/rfc5646/data/cldr/common/bcp47/transform_private_use.xml) | [CLDR transform registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/transform_private_use.xml) | XML | UTF-8 | Copy | Cleared | 2016-02-15 | 2026-12-16 |

| [cldr/common/bcp47/calendar.xml](../src/rfc5646/data/cldr/common/bcp47/calendar.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/calendar.xml) | XML | UTF-8 | Copy | Cleared | 2025-12-04 | 2026-12-21 |
| [cldr/common/bcp47/collation.xml](../src/rfc5646/data/cldr/common/bcp47/collation.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/collation.xml) | XML | UTF-8 | Copy | Cleared | 2024-12-18 | 2026-12-21 |
| [cldr/common/bcp47/currency.xml](../src/rfc5646/data/cldr/common/bcp47/currency.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/currency.xml) | XML | UTF-8 | Copy | Cleared | 2026-05-18 | 2026-12-21 |
| [cldr/common/bcp47/measure.xml](../src/rfc5646/data/cldr/common/bcp47/measure.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/measure.xml) | XML | UTF-8 | Copy | Cleared | 2022-09-19 | 2026-12-21 |
| [cldr/common/bcp47/number.xml](../src/rfc5646/data/cldr/common/bcp47/number.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/number.xml) | XML | UTF-8 | Copy | Cleared | 2026-08-04 | 2026-12-21 |
| [cldr/common/bcp47/segmentation.xml](../src/rfc5646/data/cldr/common/bcp47/segmentation.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/segmentation.xml) | XML | UTF-8 | Copy | Cleared | 2023-03-13 | 2026-12-21 |
| [cldr/common/bcp47/timezone.xml](../src/rfc5646/data/cldr/common/bcp47/timezone.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/timezone.xml) | XML | UTF-8 | Copy | Cleared | 2026-09-18 | 2026-12-21 |
| [cldr/common/bcp47/variant.xml](../src/rfc5646/data/cldr/common/bcp47/variant.xml) | [CLDR locale registry](https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47/variant.xml) | XML | UTF-8 | Copy | Cleared | 2023-03-13 | 2026-12-21 |

<!-- locale-data-sources:end -->

<a id="remote-date-note"></a>`*` The source returned no usable remote
modification date, so this is the bundled file's local modification
date.
For CLDR BCP 47 snapshots, Remote Date is the UTC committer date of the
last upstream commit that changed the file. Refresh downloads the XML at
that commit.
For derived datasets assembled from multiple sources, Remote Date is the
earliest available source date.
Since the sync command preserves timestamps for unchanged files and does
not log no-op syncs, Last Synced is the snapshot write date, not
necessarily the last date the command checked it.

### Snapshot Notes

1. <a id="snapshot-note-1"></a>[country_iso-3166-1.csv](../src/rfc5646/data/country_iso-3166-1.csv):
    - Snapshot: Copy
        - Includes assignments, names, remarks, and other detailed
          fields.
        - [Debian assignments](#debian-iso-codes) verify the country codes during refresh
    - License: [GPLv3](GPL-3.0-only)
        - See the [inwebo notice](#inwebo-iso-3166-dataset)
2. <a id="snapshot-note-2"></a>[country_iso-3166-1_reserved.csv](../src/rfc5646/data/country_iso-3166-1_reserved.csv):
    - Snapshot: Derived
        - from the [scraper](#iso-3166-scraper)
        - Keeps reserved and formerly used codes absent from the
          official lists
        - Excludes the erroneous `GF`/`ASC` row and adds the documented
          Ascension Island reservation, `AC`/`ASC`
            - [ISO 3166 maintenance agency decoding table](https://gtldresult.icann.org/applicationstatus/applicationdetails%3Adownloadattachment/99237?t%3Aac=1481#page=2)
3. <a id="snapshot-note-3"></a>[country_iso-3166-2.json](../src/rfc5646/data/country_iso-3166-2.json):
    - Snapshot: Copy
    - License: LGPL-2.1-or-later
        - See the [Debian notice](#debian-iso-codes)
        - and [license text](LGPL-2.1-or-later.txt).
4. <a id="snapshot-note-4"></a>[country_iso-3166-3.json](../src/rfc5646/data/country_iso-3166-3.json):
    - Snapshot: Copy
    - License: LGPL-2.1-or-later
        - See the [Debian notice](#debian-iso-codes)
        - and [license text](LGPL-2.1-or-later.txt).
5. <a id="snapshot-note-5"></a>[country_un-m-49.csv](../src/rfc5646/data/country_un-m-49.csv):
    - Snapshot: Derived
        - Extracts the overview's country table into comma-delimited
          UTF-8 CSV.
        - Omits the surrounding HTML, page text, and presentation
          markup.
    - License:
        - Retain the [UNdata attribution](#united-nations).
6. <a id="snapshot-note-6"></a>[country_un-m-49_history.json](../src/rfc5646/data/country_un-m-49_history.json):
    - Snapshot: Derived
        - Extracts the five historical tables, maps their headings to
          change types, splits comma-separated codes into lists, and
          preserves footnotes.
        - Omits page markup and content outside those tables and their
          notes.
    - License:
        - Retain the [UNdata attribution](#united-nations).
7. <a id="snapshot-note-7"></a>[language_iana-subtag-registry.txt](../src/rfc5646/data/language_iana-subtag-registry.txt):
    - Snapshot: Copy
    - License: CC0-1.0
        - The [joint IANA/IETF statement](https://www.iana.org/help/licensing-terms)
          applies CC0-1.0 to applicable rights they hold in protocol registry data.
        - See the [IANA attribution](#iana-language-subtag-registry).
            - No attribution is required by CC0.
8. <a id="snapshot-note-8"></a>[language_iso-639-2.txt](../src/rfc5646/data/language_iso-639-2.txt):
    - Snapshot: Copy
    - Includes ISO 639-1 equivalents
    - License:
        - Retain the [Library of Congress note](#library-of-congress).
9. <a id="snapshot-note-9"></a>[language_iso-639-2_changes.csv](../src/rfc5646/data/language_iso-639-2_changes.csv):
    - Snapshot: Derived
        - Preserves the seven columns and row order of the published
          change table.
        - Omits page markup and content outside the change table.
    - License:
        - Retain the [Library of Congress attribution](#library-of-congress).
10. <a id="snapshot-note-10"></a>[language_iso-639-3.tab](../src/rfc5646/data/language_iso-639-3.tab):
    - Snapshot: Copy
    - License:
        - Retain the [SIL incorporation attribution](#sil-international).
11. <a id="snapshot-note-11"></a>[language_iso-639-3-macrolanguages.tab](../src/rfc5646/data/language_iso-639-3-macrolanguages.tab):
    - Snapshot: Copy
    - License:
        - Retain the [SIL incorporation attribution](#sil-international).
12. <a id="snapshot-note-12"></a>[language_iso-639-3-retirements.tab](../src/rfc5646/data/language_iso-639-3-retirements.tab):
    - Snapshot: Copy
    - License:
        - Retain the [SIL incorporation attribution](#sil-international).
13. <a id="snapshot-note-13"></a>[language_iso-639-5.csv](../src/rfc5646/data/language_iso-639-5.csv):
    - Snapshot: Derived
        - Converts the group table to CSV and repeats each referenced
          footnote's first line in its group row.
        - Omits `name_fr`, the French second line of `iso_639_2`, and
          the second (French) line of each footnote.
    - License:
        - Retain the [Library of Congress attribution](#library-of-congress).
14. <a id="snapshot-note-14"></a>[language_unicode-cldr-groups.xml](../src/rfc5646/data/language_unicode-cldr-groups.xml):
    - Snapshot: Copy
    - License: [CLDR Unicode License V3](https://github.com/unicode-org/cldr/blob/main/LICENSE)
        - permits redistribution with the copyright and permission notice.
        - Retain the [Unicode CLDR attribution](#cldr).
15. <a id="snapshot-note-15"></a>[scripts_iso-15924.txt](../src/rfc5646/data/scripts_iso-15924.txt):
    - Snapshot: Copy
    - License:
        - Retain the [Unicode ISO 15924 attribution](#iso-15924).
16. <a id="snapshot-note-16"></a>[scripts_unicode-cldr-metadata.csv](../src/rfc5646/data/scripts_unicode-cldr-metadata.csv):
    - Snapshot: Copy
    - License:
        - Retain the [Unicode CLDR attribution](#cldr).


## Attribution

### ISO 3166 scraper

[lbajada’s iso3166-scraper](https://github.com/lbajada/iso3166-scraper):

- Publishes the ISO 3166-1 source records for reserved/former codes
    - Bundled as [`country_iso-3166-1_reserved.csv`](../src/rfc5646/data/country_iso-3166-1_reserved.csv)

#### License, Terms, and/or Copyright

- [MIT copyright and permission notice](MIT-iso3166-scraper.txt)


### Debian iso-codes

Debian's [iso-codes project](https://salsa.debian.org/iso-codes-team/iso-codes):

- Publishes the ISO 3166-2 code list
    - Bundled as [`country_iso-3166-2.json`](../src/rfc5646/data/country_iso-3166-2.json)
- Publishes the ISO 3166-3 code list
    - Bundled as [`country_iso-3166-3.json`](../src/rfc5646/data/country_iso-3166-3.json)

`rfc5646-refresh` compares official assignment codes against
[`country_iso-3166-1.csv`](../src/rfc5646/data/country_iso-3166-1.csv).

#### License, Terms, and/or Copyright

- [LGPL 2.1 or later license](LGPL-2.1-or-later.txt)
- [Debian copyright record](https://codegraph.jelmer.uk/iso-codes/4.20.1-1/debian/copyright)
    - Copyright © 2001–2008 Alastair McKinstry
    - Copyright © 2004–2016 Christian Perrier
    - Copyright © 2005–2026 Dr. Tobias Quathamer


### United Nations

[UNdata](https://data.un.org/),
United Nations Statistics Division (UNSD):

- Publishes the [M49 overview](https://unstats.un.org/unsd/methodology/m49/overview/)
    - Bundled as [`country_un-m-49.csv`](../src/rfc5646/data/country_un-m-49.csv)
- Publishes the [M49 changes tables and footnotes](https://unstats.un.org/unsd/methodology/m49/#changes)
    - Bundled as [`country_un-m-49_history.json`](../src/rfc5646/data/country_un-m-49_history.json)

#### License, Terms, and/or Copyright

- [UNdata Terms and Conditions of Use](https://data.un.org/Host.aspx?Content=UNdataUse)
    - Permits copying and redistribution of data and metadata with UNdata
      cited as the reference

### IANA Language Subtag Registry

The Internet Assigned Numbers Authority (IANA):

- Publishes the
  [Language Subtag Registry](https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry)
    - Bundled as [`language_iana-subtag-registry.txt`](../src/rfc5646/data/language_iana-subtag-registry.txt)

#### License, Terms, and/or Copyright

- [CC0-1.0](CC0-1.0.txt)
- [Joint IANA/IETF licensing statement](https://www.iana.org/help/licensing-terms)


### Library of Congress

The Library of Congress:

- Publishes the ISO 639-2 code table
    - Bundled as [`language_iso-639-2.txt`](../src/rfc5646/data/language_iso-639-2.txt)
- Publishes the ISO 639-2 changes table
    - Bundled as [`language_iso-639-2_changes.csv`](../src/rfc5646/data/language_iso-639-2_changes.csv)
- Publishes the ISO 639-5 groups table
    - Bundled as [`language_iso-639-5.csv`](../src/rfc5646/data/language_iso-639-5.csv)

#### License, Terms, and/or Copyright

- [Library of Congress copyright guidance](https://www.loc.gov/legal/)


### inwebo ISO 3166 dataset

The [inwebo ISO 3166 dataset](https://github.com/inwebo/iso-3166-dataset#license):

- Publishes the English country list
    - Bundled as [`country_iso-3166-1.csv`](../src/rfc5646/data/country_iso-3166-1.csv)

#### License, Terms, and/or Copyright

- [GPLv3 section 13](GPL-3.0-only)


### SIL International

SIL International is the source of the ISO 639-3 code set.

[SIL International ISO 639-3 Code Tables](https://iso639-3.sil.org/code_tables/download_tables):

- Publishes the ISO 639-3 code set
    - Bundled as [`language_iso-639-3.tab`](../src/rfc5646/data/language_iso-639-3.tab)
- Publishes the ISO 639-3 macrolanguage mappings
    - Bundled as [`language_iso-639-3-macrolanguages.tab`](../src/rfc5646/data/language_iso-639-3-macrolanguages.tab)
- Publishes the ISO 639-3 retired code elements
    - Bundled as [`language_iso-639-3-retirements.tab`](../src/rfc5646/data/language_iso-639-3-retirements.tab)

`rfc5646-refresh` records SHA-256 digests from the individual SIL downloads
in [`sil-sha256.json`](../src/rfc5646/data/sil-sha256.json).
Tests compare the bundled tables against those digests.

#### License, Terms, and/or Copyright

- [SIL software-incorporation terms](https://archive.ph/XAALL)


### Unicode Consortium

#### ISO 15924

The Unicode Consortium

- Publishes the code list as the
  [ISO 15924 Registration Authority](https://www.unicode.org/iso15924/)
    - Bundled as [`scripts_iso-15924.txt`](../src/rfc5646/data/scripts_iso-15924.txt)

##### License, Terms, and/or Copyright

- [Unicode’s copyright and permission notice](Unicode-3.0.txt)
- [Unicode Terms of Use](https://www.unicode.org/copyright.html)

#### CLDR

The Unicode Consortium’s
[Common Locale Data Repository](https://github.com/unicode-org/cldr)

- Publishes the language-group data
    - Bundled as [`language_unicode-cldr-groups.xml`](../src/rfc5646/data/language_unicode-cldr-groups.xml)
- Publishes the script metadata
    - Bundled as [`scripts_unicode-cldr-metadata.csv`](../src/rfc5646/data/scripts_unicode-cldr-metadata.csv)

##### License, Terms, and/or Copyright

- [Unicode v3 CLDR License](Unicode-3.0_CLDR.txt)


## Standards & Specifications

### RFC 5646

The [local plain-text copy](../docs/reference/rfc5646.txt) is an unmodified
copy of the [RFC Editor publication](https://www.rfc-editor.org/rfc/rfc5646.txt).

#### License, Terms, and/or Copyright

It retains the original copyright notice and is redistributed under the
[IETF Trust Legal Provisions](https://trustee.ietf.org/documents/trust-legal-provisions/).

### RFC 6497

The [local plain-text copy](../docs/reference/rfc6497.txt) is an unmodified
copy of the [RFC Editor publication](https://www.rfc-editor.org/rfc/rfc6497.txt).

#### License, Terms, and/or Copyright

It retains the original copyright notice and is redistributed under the
[IETF Trust Legal Provisions](https://trustee.ietf.org/documents/trust-legal-provisions/).

# UTS35 Transform Extension

The bundled CLDR transform XML files retain their upstream copyright notices
and use the Unicode License V3 listed above.

### RFC 6067

The [local plain-text copy](../docs/reference/rfc6067.txt) is an unmodified
copy of the [RFC Editor publication](https://www.rfc-editor.org/rfc/rfc6067.txt).
It retains the original copyright notice and is redistributed under the
[IETF Trust Legal Provisions](https://trustee.ietf.org/documents/trust-legal-provisions/).

# UTS35 Locale Extension

The eight bundled locale XML files in the data source table retain their
upstream copyright notices and use the Unicode License V3 listed above.
