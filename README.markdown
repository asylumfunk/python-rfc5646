# Django Media Tracker

A starter Django project with Django REST Framework, SQLite, and Django admin.
The media app is registered and ready for collection models.
The locales app manages reference files for countries, languages, and scripts.

## Local development

Use Python 3.11 or newer. Run these commands from the repository root.

```sh
make venv.install
make data.migrate
make run
```

`make run` starts Django at `http://127.0.0.1:8000/` using the project
virtual environment. It enables debug mode and generates a temporary
secret key by default. Set `DJANGO_DEBUG` or `DJANGO_SECRET_KEY` to
override those defaults.

`make data.migrate` applies pending migrations to the local SQLite database
at `src/db.sqlite3`. It generates a temporary secret key if
`DJANGO_SECRET_KEY` is unset. Set `DJANGO_DATABASE_PATH` to use another
local database file. Keep the database out of source control.

After changing models, run `make data.migrations` to generate migration
files. Review the generated files before applying them with
`make data.migrate`.

`make venv` creates `.venv` if needed. `make venv.install` also installs
the runtime and development dependencies into it. The Django commands
above run the application directly from `src/`. Set `BOOTSTRAP_PYTHON`
when creating the environment to choose a Python other than `python3`.

Send a GET request to `http://127.0.0.1:8000/api/health/` for
`{"status": "ok"}`. The endpoint checks that the API responds and does not
query the database. To create an account for
`http://127.0.0.1:8000/admin/`, run these commands after applying migrations.

```sh
source .venv/bin/activate
export DJANGO_SECRET_KEY="$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')"
python src/manage.py createsuperuser
```

`DJANGO_SECRET_KEY` is required for direct Django commands. Django settings
enable debug mode when `DJANGO_DEBUG=1`.
Set `DJANGO_ALLOWED_HOSTS` to a space-separated list of hostnames when
running with debug mode off.

## Development data

- `make data.export` exports the development database as a Django JSON
  fixture at `var/django-db.json`, creating `var/` as needed.
- `make data.import` loads that fixture into the development database.
  It first copies the existing SQLite file to `var/django-db.sqlite3`.
  Run `make data.migrate` first and stop the development server before
  importing so the file is idle during the copy. For a clean restore, use
  a fresh database because importing can update matching records and
  leaves unrelated records in place.

Both targets honor `DJANGO_DATABASE_PATH`. The fixture can contain user data
and password hashes and is kept out of source control.

## Locale reference files

Manage countries, language tags, and subtags under **Locales** in Django
Admin. The language tag form also lets you edit its variants and extensions.

After installing the development dependencies and setting
`DJANGO_SECRET_KEY`, run the sync command from the repository root.

```sh
.venv/bin/python -B src/manage.py locale_sync_files
```

It refreshes eleven files in `etc/`. Use `--help` to see the destination
options, such as `--un-m-49-path /tmp/country_un-m-49.json`. A download or
parsing failure preserves the affected file, and the command still attempts
the other datasets before reporting errors.

The ISO country JSON combines public country datasets and preserves their
available attributes. Debian's `iso-codes` project supplies the ISO 3166-2
subdivision list and ISO 3166-3 former country list. The command saves them
as `etc/country_iso-3166-2.json` and `etc/country_iso-3166-3.json`.
Use `--iso-3166-2-path` or `--iso-3166-3-path` to override those destinations.
ISO 639-1 is derived from
alpha-2 entries in the ISO 639-2 table. UN M49 uses the English overview
table, and the IANA registry
is saved as published. The CLDR script metadata is saved as
`etc/scripts_unicode-cldr-metadata.csv`. Use `--unicode-cldr-metadata-path`
to override that destination.
[Unicode CLDR Script Metadata](https://raw.githubusercontent.com/unicode-org/cldr/main/tools/cldr-code/src/main/resources/org/unicode/cldr/util/data/Script_Metadata.csv)

For IANA lookups without a database, `locales.data.iana_subtag_registry`
reads `etc/language_iana-subtag-registry.txt` on first access. It exposes
`LANGUAGES`, `EXTLANGS`, `SCRIPTS`, `REGIONS`, `VARIANTS`,
`GRANDFATHERED`, and `REDUNDANT` as read-only mappings. Look up a subtag
or whole tag case-insensitively, as in `REGIONS['us']`, or iterate over
records with `REGIONS.values()`. Private-use region ranges expand into
individual codes such as `REGIONS['QM']` through `REGIONS['QZ']`. The
database sync imports each code as a region subtag.

ISO 3166-1 country records and UN M49 geographic nodes expose
`iana_region` for their exact IANA match. IANA region records link back
through `iso_country` for alpha-2 codes and `unm49_geography` for numeric
codes. For example, IANA `TW` links to Taiwan's ISO record, and `021`
links to Northern America. A link returns `None` when its snapshot has
no matching entry, as with `unm49_geography` for North America (`003`).
UN M49 country and area records also expose `iana_region`, using only their
numeric M49 code. IANA region records can resolve those entries by alpha-2
or numeric M49 code through `unm49_country`.

For script lookups without a database, the `locales.data.scripts` modules
`iso15924`, `unicode_cldr`, and `meta` each expose a read-only `SCRIPTS`
mapping. They load the synced files in `etc/` on first access. Iterate over
`SCRIPTS.values()` to get script objects or index by code, such as
`meta.SCRIPTS['Arab']`. The combined mapping retains codes from either
source and exposes both sets of attributes, including `rtl` from CLDR.
CLDR flag values of `yes` and `no` are exposed as Python booleans.
The `Shaping Req?` flag also preserves `min` as a string. Unrecognized
flag values are exposed as `None`.

For country lookups without a database, `locales.data.countries.iso3166_1`,
`unm49`, and `meta` each expose a read-only `COUNTRIES` mapping backed by
the saved country JSON files in `etc/`. Look up alpha-2 codes
case-insensitively with `meta.COUNTRIES['ad']`. All three collections also
accept case-insensitive alpha-3 codes, such as `meta.COUNTRIES['and']`.
Iterate over records with `meta.COUNTRIES.values()`. The combined collection
and geographic `countries` mappings also accept three-digit
ISO numeric codes, such as `meta.COUNTRIES['020']` for Andorra.
A UN area without an alpha-2 code uses its
three-digit M49 code as its key. The combined mapping retains entries
from either source, exposes both records' fields, and prefers the ISO
short name for its `name` attribute.
Dates in ISO 3166-1 `change_history` entries are exposed as Python
`datetime.date` objects.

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
as in `meta.COUNTRIES['AD'].region`. For ISO-only countries, the four level
properties return `None` and `parent` returns the unclassified root.

In the same package, look up subdivisions by full code with
`iso3166_2.SUBDIVISIONS['ad-02']` and former countries by four-letter code
with `iso3166_3.COUNTRIES['anhh']`. Both mappings load their saved JSON in
`etc/` on first access. Use `.values()` to iterate over the records.
`subdivision.parent` resolves its country through `meta.COUNTRIES`. On that
combined country record, `country.children`
provides a case-insensitive mapping of all its ISO 3166-2 subdivisions by code
suffix, such as `country.children['02']` for `AD-02`. Lookups also accept
the full code, as in `country.children['AD-02']`. You can also index the country
directly with either form, such as `country['02']` or `country['AD-02']`.
`subdivision.parent_code` uses the hierarchy code from the JSON when
available and otherwise uses the alpha-2 prefix of the subdivision code.

The ISO 3166-1 and combined country collections accept historical codes
with a single current replacement. For example, `BU`, `BUR`, and `BUMM`
resolve to Myanmar, and `UK` resolves to `GB`. Current codes take precedence
over historical reuse. For a split with no single replacement, use an exact
alpha-4 code in `iso3166_3.COUNTRIES` to retrieve the former record.
[ISO 3166 glossary](https://www.iso.org/ru/glossary-for-iso-3166.html)

The `locales` models store ISO 3166-1 countries and structured BCP 47 tags.
A tag links to a primary language and can add an extlang, script, region,
ordered variants, extensions, and a private-use suffix. Numeric UN M49
regions can stand on their own, as in `es-419`. Primary subtags can record
their ISO 639-3 language type and IANA deprecation date. Primary and
extended subtags store IANA scope, defaulting to `individual` when
`Scope:` is absent.

The database import also stores IANA registration dates (`Added:`) on
subtags and on whole tags explicitly registered by IANA that the importer
supports. Rerun `locale_sync_db` after migrating to populate scope and
registration dates on existing records.

Run `make data.migrate` to create the tables, then import the synced files
with `.venv/bin/python -B src/manage.py locale_sync_db`. The import uses
the same path options and defaults as `locale_sync_files`. It refreshes
countries and registered subtags, seeds current primary tags and structured
IANA whole tags, and preserves unrelated rows. If any input fails, the
database changes roll back. The schema covers tags with a primary language,
with legacy whole tags and private-use-only tags outside its scope.

Use `Language.from_string('sr-Latn-RS')` to build an unsaved language tag
from the imported subtags. It raises Django's `ValidationError` for invalid
syntax, unknown registered subtags, or tags outside the model's scope.
Call `save()` to store the tag and its variants and extensions together.

## ISO 3166-3 Splits With No Single Successor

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

## Checks

Run `make test` from the repository root after `make venv.install`.
It uses `.venv` directly to format Python files, run Ruff lint checks,
and run the Django test suite. The suite uses an in-memory SQLite database
and a temporary secret key by default.
Run `make test.format`, `make test.lint`, or `make test.python` to run a
single step.

GitHub Actions runs the same Make targets on pull requests across the
supported Python, Debian, and Ubuntu versions.
