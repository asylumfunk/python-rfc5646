"""
Download and parse published country, language, and script datasets.
"""

import csv
import json
import re
from argparse import ArgumentParser
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from datetime import timezone
from email.utils import parsedate_to_datetime
from functools import partial
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from threading import RLock
from urllib.parse import urlencode
from urllib.request import Request
from urllib.request import urlopen

from rfc5646.common import REFERENCE_DIRECTORY
from rfc5646.geography import iso3166_1
from rfc5646.geography import unm49
from rfc5646.language import common as language_common
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import unicode_cldr
from rfc5646.script import iso15924
from rfc5646.subtag.extension import t
from rfc5646.subtag.extension import u

ISO_COUNTRY_ASSIGNMENTS_URL = (
    'https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-1.json'
)
ISO_SUBDIVISIONS_URL = (
    'https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-2.json'
)
ISO_FORMER_COUNTRIES_URL = (
    'https://salsa.debian.org/iso-codes-team/iso-codes/-/raw/main/data/iso_3166-3.json'
)
ISO_COUNTRY_DETAILS_URL = 'https://raw.githubusercontent.com/lbajada/iso3166-scraper/main/countries/countries.json'
ISO_COUNTRY_NAMES_URL = (
    'https://raw.githubusercontent.com/inwebo/iso-3166-dataset/master/iso-3166-dataset'
)
M49_URL = 'https://unstats.un.org/unsd/methodology/m49/overview/'
M49_HISTORY_URL = 'https://unstats.un.org/unsd/methodology/m49/#changes'
ISO_639_2_URL = 'https://www.loc.gov/standards/iso639-2/ISO-639-2_utf-8.txt'
ISO_639_2_CHANGES_URL = 'https://www.loc.gov/standards/iso639-2/php/code_changes.php'
ISO_639_3_URL = 'https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3.tab'
ISO_639_3_MACROLANGUAGES_URL = 'https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3-macrolanguages.tab'
ISO_639_3_RETIREMENTS_URL = (
    'https://iso639-3.sil.org/sites/iso639-3/files/downloads/iso-639-3_Retirements.tab'
)
SIL_CHECKSUMS_FILENAME = 'sil-sha256.json'
SIL_SNAPSHOT_FILENAMES = (
    'language_iso-639-3.tab',
    'language_iso-639-3-macrolanguages.tab',
    'language_iso-639-3-retirements.tab',
)
ISO_639_5_URL = 'https://www.loc.gov/standards/iso639-5/id.php'
ISO_15924_URL = 'https://www.unicode.org/iso15924/iso15924.txt'
CLDR_SCRIPT_METADATA_URL = (
    'https://raw.githubusercontent.com/unicode-org/cldr/main/tools/cldr-code/'
    'src/main/resources/org/unicode/cldr/util/data/Script_Metadata.csv'
)
CLDR_LANGUAGE_GROUPS_URL = (
    'https://raw.githubusercontent.com/unicode-org/cldr/main/'
    'common/supplemental/languageGroup.xml'
)
IANA_URL = (
    'https://www.iana.org/assignments/language-subtag-registry/language-subtag-registry'
)

Download = Callable[[str], bytes]


@dataclass(frozen=True)
class Dataset:
    """
    Describe a synchronized snapshot and its source metadata.
    """

    name: str
    filename: str
    load: Callable[[Download], bytes]
    sources: tuple[tuple[str, str], ...]
    format: str
    snapshot: str
    embedded_date_pattern: str | None = None
    commit_history_url: str | None = None


@dataclass(frozen=True)
class DownloadedSource:
    """
    Keep response bytes together with the publisher's modification date.
    """

    contents: bytes
    last_modified: str | None


class DownloadCache:
    """
    Fetch each source once and retain its HTTP modification date.
    """

    def __init__(self) -> None:
        """
        Initialize the per-command response cache.
        """
        self._contents: dict[str, bytes] = {}
        self.last_modified: dict[str, str | None] = {}
        self._lock = RLock()

    def __call__(self, url: str) -> bytes:
        """
        Return cached bytes, downloading the source when needed.
        """
        with self._lock:
            if url not in self._contents:
                response = download_with_metadata(url)
                self._contents[url] = response.contents
                self.last_modified[url] = response.last_modified
            return self._contents[url]

    @property
    def contents(self) -> dict[str, bytes]:
        """
        Return downloaded source bytes indexed by URL.
        """
        return self._contents


def download(url: str) -> bytes:
    """
    Fetch the current published contents with a bounded network timeout.
    """
    return download_with_metadata(url).contents


def download_with_metadata(url: str) -> DownloadedSource:
    """
    Fetch source bytes and retain an HTTP Last-Modified header if present.
    """
    request = Request(
        url,
        headers={
            'User-Agent': 'rfc5646/locale-sync',
            'Cache-Control': 'no-cache',
        },
    )
    with urlopen(request, timeout=30) as response:
        header = response.headers.get('Last-Modified')
        modified = None
        if header:
            try:
                parsed = parsedate_to_datetime(header)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                modified = parsed.astimezone(timezone.utc).strftime(
                    '%Y-%m-%d %H:%M UTC'
                )
            except (TypeError, ValueError, OverflowError):
                modified = None
        return DownloadedSource(response.read(), modified)


def encode_json(
    key: str,
    records: list[dict[str, object]],
    *,
    notes: dict[str, str] | None = None,
) -> bytes:
    """
    Serialize nonempty datasets as UTF-8 JSON.
    """
    if not records:
        raise ValueError(f'No {key} records found.')
    payload: dict[str, object] = {
        key: records,
    }
    if notes:
        payload['notes'] = notes
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    return f'{data}\n'.encode()


def _verified_country_assignments(fetch: Download) -> tuple[bytes, set[str]]:
    contents = fetch(f'{ISO_COUNTRY_NAMES_URL}-EN.csv')
    countries = iso3166_1.parse_assignments(contents)
    debian = {}
    for row in json.loads(fetch(ISO_COUNTRY_ASSIGNMENTS_URL))['3166-1']:
        alpha2, alpha3, numeric = row['alpha_2'], row['alpha_3'], row['numeric']
        if (
            not re.fullmatch(r'[A-Z]{2}', alpha2)
            or not re.fullmatch(r'[A-Z]{3}', alpha3)
            or not re.fullmatch(r'[0-9]{3}', numeric)
            or alpha2 in debian
        ):
            raise ValueError(f'Invalid or duplicate Debian assignment: {alpha2!r}.')
        debian[alpha2] = (alpha3, numeric)
    missing = sorted(countries.keys() ^ debian.keys())
    conflicts = sorted(
        code
        for code in countries.keys() & debian.keys()
        if (countries[code]._alpha3_code, countries[code]._numeric_code) != debian[code]
    )
    if missing or conflicts:
        raise ValueError(
            f'ISO 3166-1 sources disagree. Missing assignments: {missing}. '
            f'Conflicting assignments: {conflicts}.'
        )
    return contents, set(countries)


def load_iso_country_assignments(fetch: Download) -> bytes:
    """
    Preserve inwebo's CSV after verifying its codes against Debian.
    """
    contents, _ = _verified_country_assignments(fetch)
    return contents


def load_iso_country_reserved(fetch: Download) -> bytes:
    """
    Serialize scraper reservations and formerly used codes.
    """
    _, assigned = _verified_country_assignments(fetch)
    statuses = {status.value for status in iso3166_1.ReservationStatus}
    statuses.add('Formerly used')
    rows = {}
    for record in json.loads(fetch(ISO_COUNTRY_DETAILS_URL))['countries']:
        code = record['alpha2_code']
        status = record['status']
        alpha3 = record.get('alpha3_code')
        if (
            (code, alpha3) == ('GF', 'ASC')
            or code in assigned
            or status not in statuses
        ):
            continue
        numeric = record.get('numeric_code')
        if numeric is not None:
            numeric = str(numeric).zfill(3)
        else:
            numeric = ''
        if (
            not re.fullmatch(r'[A-Z]{2}', code or '')
            or (alpha3 and not re.fullmatch(r'[A-Z]{3}', alpha3))
            or (numeric and not re.fullmatch(r'[0-9]{3}', numeric))
            or code in rows
        ):
            raise ValueError(f'Invalid or duplicate supplemental ISO code: {code!r}.')
        name = record.get('short_name_lower_case') or record.get('short_name')
        rows[code] = (code, alpha3, numeric, name, status)
    # ISO 3166/MA lists AC as exceptionally reserved for Ascension Island.
    if 'AC' not in assigned:
        rows.setdefault(
            'AC', ('AC', 'ASC', '', 'Ascension Island', 'Exceptionally reserved')
        )
    output = StringIO(newline='')
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(('alpha2_code', 'alpha3_code', 'numeric_code', 'name', 'status'))
    writer.writerows(rows[code] for code in sorted(rows))
    return output.getvalue().encode('utf-8')


def load_iso_country_json(
    fetch: Download, *, url: str, key: str, record_type: str
) -> bytes:
    """
    Preserve Debian's JSON after checking for a nonempty list of records.
    """
    contents = fetch(url)
    records = json.loads(contents)[key]
    if not isinstance(records, list) or not records:
        raise ValueError(f'No ISO {key} {record_type} records found.')
    return contents


class CodeTable(HTMLParser):
    """
    Extract cells from a published code table identified by its HTML attributes.
    """

    def __init__(self, attribute: str, value: str) -> None:
        """
        Select the table by its id or class.
        """
        super().__init__()
        self.attribute = attribute
        self.value = value
        self.rows: list[list[str]] = []
        self.in_table = False
        self.row: list[str] = []
        self.spanned_row = False
        self.cell: list[str] | None = None
        self.notes: dict[str, str] = {}
        self.note_id: str | None = None
        self.note_start = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """
        Begin collecting rows or cells from the selected table.
        """
        if tag == 'table' and dict(attrs).get(self.attribute) == self.value:
            self.in_table = True
        elif self.in_table:
            if tag in ('td', 'th') and self.cell is not None:
                # HTML permits the closing tag before the next cell to be omitted.
                self.handle_endtag('td')
            if tag == 'tr':
                self.row = []
                self.spanned_row = False
            elif tag in ('th', 'td'):
                self.cell = []
                self.spanned_row |= 'colspan' in dict(attrs)
            elif tag == 'li' and self.spanned_row and self.cell is not None:
                self.note_id = dict(attrs).get('id')
                self.note_start = len(self.cell)
            elif tag in ('br', 'div') and self.cell is not None:
                self.cell.append('\n')

    def handle_data(self, data: str) -> None:
        """
        Preserve the text contained in the current cell.
        """
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        """
        Store completed cells and rows.
        """
        if not self.in_table:
            return
        if tag == 'li' and self.note_id is not None and self.cell is not None:
            self.notes[self.note_id] = ''.join(self.cell[self.note_start :]).strip()
            self.note_id = None
        elif tag in ('th', 'td') and self.cell is not None:
            self.row.append(''.join(self.cell).strip())
            self.cell = None
        elif tag == 'tr':
            if self.cell is not None:
                self.handle_endtag('td')
            if self.row and not self.spanned_row:
                self.rows.append(self.row)
        elif tag == 'table':
            self.in_table = False


def load_html_table(
    content: bytes,
    attribute: str,
    value: str,
    columns: tuple[str, ...],
) -> tuple[list[dict[str, object]], dict[str, str]]:
    """
    Parse a code table with the expected number of columns.
    """
    table = CodeTable(attribute, value)
    table.feed(content.decode('utf-8-sig'))
    rows = [dict(zip(columns, row, strict=True)) for row in table.rows[1:]]
    return rows, table.notes


def load_m49_countries(fetch: Download) -> bytes:
    """
    Convert the UN Overview's English export table to UTF-8 CSV.
    """
    # The UN page generates its CSV in the browser from this HTML table.
    table = CodeTable('id', 'downloadTableEN')
    table.feed(fetch(M49_URL).decode('utf-8-sig'))
    table.close()
    stream = StringIO(newline='')
    csv.writer(stream, lineterminator='\n').writerows(table.rows)
    text = stream.getvalue().removesuffix('\n')
    unm49.parse_country_rows(text, source=M49_URL)
    return text.encode('utf-8')


class M49HistoryTables(CodeTable):
    """
    Collect the tables and their footnotes within the UN's Changes pane.
    """

    def __init__(self) -> None:
        """
        Select the striped tables within the Changes pane.
        """
        super().__init__('class', 'table table-striped')
        self.tables: dict[str, list[list[str]]] = {}
        self._div_depth = 0
        self._heading: list[str] | None = None
        self._table_title = ''
        self._footnote: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """
        Track the pane's boundaries and the anchors that start footnotes.
        """
        if tag == 'div' and (self._div_depth or dict(attrs).get('id') == 'changes'):
            self._div_depth += 1
        if not self._div_depth:
            return
        if tag == 'h4':
            self._heading = []
        elif tag == 'a' and not self.in_table:
            anchor = dict(attrs).get('name') or dict(attrs).get('id') or ''
            if re.fullmatch(r'ftn[0-9]+', anchor):
                self.note_id = anchor
                self._footnote = []
        super().handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        """
        Collect both cell text and text following footnote anchors.
        """
        super().handle_data(data)
        if self._heading is not None:
            self._heading.append(data)
        if self.note_id is not None and not self.in_table:
            self._footnote.append(data)

    def handle_endtag(self, tag: str) -> None:
        """
        Save each table separately and associate footnotes with their anchors.
        """
        if not self._div_depth:
            return
        if tag == 'h4' and self._heading is not None:
            self._table_title = ' '.join(''.join(self._heading).split()).rstrip(':.')
            self._heading = None
        if tag == 'table' and self.in_table:
            if self._table_title in self.tables:
                raise ValueError(
                    f'Duplicate UN M49 history table {self._table_title!r}.'
                )
            self.tables[self._table_title] = self.rows
            self.rows = []
        if tag == 'p' and self.note_id is not None:
            content = ' '.join(''.join(self._footnote).split())
            self.notes[self.note_id] = content.removeprefix(self.note_id[3:]).lstrip()
            self.note_id = None
        if tag == 'div':
            self._div_depth -= 1
        super().handle_endtag(tag)


def load_m49_history(fetch: Download) -> bytes:
    """
    Save the UN's five historical tables with their notes and original order.
    """
    parser = M49HistoryTables()
    parser.feed(fetch(M49_HISTORY_URL).decode('utf-8-sig'))
    parser.close()
    change_types = {
        'Country, area or region numerical codes added or changed since 1982': (
            'code_change'
        ),
        'Name changes with no change in code since 1982': 'name_change',
        'Codes not in current use since 1982': 'code_no_longer_in_use',
        'Re-introduced to the M49 numerical code list from the '
        'ISO-3166 numerical code list': 'code_reintroduced',
        'Removed from the M49 numerical code list': 'code_removed',
    }
    if parser.tables.keys() != change_types.keys():
        raise ValueError('Expected five UN M49 history tables.')

    history = []
    for title, table in parser.tables.items():
        change_type = change_types[title]
        headings = [
            'Numerical code',
            'Country or area',
            'Note',
        ]
        if change_type == 'code_change':
            headings.insert(2, 'Date of change')
        if len(table) < 2 or table[0] != headings:
            raise ValueError(f'Invalid UN M49 history table for {change_type}.')
        for row in table[1:]:
            if len(row) != len(headings):
                raise ValueError(f'Invalid UN M49 history row for {change_type}.')
            codes, name, *details, note = row
            m49_codes = [code.strip() for code in codes.split(',')]
            if not name or any(
                not re.fullmatch(r'[0-9]{3}', code) for code in m49_codes
            ):
                raise ValueError(f'Invalid UN M49 history entry for {codes!r}.')
            date_of_change = None
            if details:
                date_of_change = details[0]
            history.append(
                {
                    'change_type': change_type,
                    'm49_codes': m49_codes,
                    'country_or_area': name,
                    'date_of_change': date_of_change,
                    'note': note,
                },
            )
    return encode_json('history', history, notes=parser.notes)


def load_iso_639_2(fetch: Download) -> bytes:
    """
    Validate the publisher's text and preserve it byte for byte.
    """
    contents = fetch(ISO_639_2_URL)
    iso639_2.parse_languages(contents.decode('utf-8-sig'), source=ISO_639_2_URL)
    return contents


def load_iso_639_2_changes(fetch: Download) -> bytes:
    """
    Extract the Library of Congress code changes table as UTF-8 CSV.
    """
    table = CodeTable('border', '1')
    table.feed(fetch(ISO_639_2_CHANGES_URL).decode('iso-8859-1'))
    table.close()
    if (
        len(table.rows) < 2
        or table.rows[0][4:6] != ['Date Added or Changed', 'Category of Change']
        or any(len(row) != 7 for row in table.rows)
    ):
        raise ValueError('Invalid ISO 639-2 code changes table.')
    output = StringIO(newline='')
    csv.writer(output, lineterminator='\n').writerows(table.rows)
    text = output.getvalue()
    language_common.parse_iso6392_changes(text, source=ISO_639_2_CHANGES_URL)
    return text.encode('utf-8')


def load_iso_639_3(fetch: Download) -> bytes:
    """
    Validate and preserve SIL's tab-delimited ISO 639-3 table byte for byte.
    """
    contents = fetch(ISO_639_3_URL)
    iso639_3.parse_languages(contents.decode('utf-8-sig'), source=ISO_639_3_URL)
    return contents


def load_iso_639_3_macrolanguages(fetch: Download) -> bytes:
    """
    Validate and preserve SIL's published macrolanguage table.
    """
    contents = fetch(ISO_639_3_MACROLANGUAGES_URL)
    iso639_3.parse_macrolanguages(
        contents.decode('utf-8-sig'), source=ISO_639_3_MACROLANGUAGES_URL
    )
    return contents


def load_iso_639_3_retirements(fetch: Download) -> bytes:
    """
    Validate and preserve SIL's published retirement table.
    """
    contents = fetch(ISO_639_3_RETIREMENTS_URL)
    iso639_3.parse_retirements(
        contents.decode('utf-8-sig'), source=ISO_639_3_RETIREMENTS_URL
    )
    return contents


def load_iso_639_5(fetch: Download) -> bytes:
    """
    Preserve group records and full footnotes in a tabular snapshot.
    """
    columns = (
        'alpha3',
        'name_en',
        'name_fr',
        'iso_639_2',
        'hierarchy',
        'notes',
    )
    records, notes = load_html_table(
        fetch(ISO_639_5_URL), 'class', 'Dynamic639-5OutputTables', columns
    )
    footnotes = {
        note_id.rsplit('-', 1)[-1].lower(): next(iter(text.splitlines()), '')
        for note_id, text in notes.items()
    }
    output = StringIO(newline='')
    fieldnames = tuple(column for column in columns if column != 'name_fr') + (
        'footnote',
    )
    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator='\n')
    writer.writeheader()
    for record in records:
        row = record.copy()
        row.pop('name_fr')
        row['iso_639_2'] = next(iter(str(record['iso_639_2']).splitlines()), '')
        note_ref = str(record['notes']).strip().lower()
        if note_ref:
            row['footnote'] = footnotes[note_ref]
        else:
            row['footnote'] = ''
        writer.writerow(row)
    return output.getvalue().encode('utf-8')


def load_iso_scripts(fetch: Download) -> bytes:
    """
    Validate and preserve the ISO 15924 text byte for byte.
    """
    contents = fetch(ISO_15924_URL)
    iso15924.parse_scripts(contents.decode('utf-8-sig'), source=ISO_15924_URL)
    return contents


def load_cldr_script_metadata(fetch: Download) -> bytes:
    """
    Preserve the CLDR script metadata CSV after checking its columns and rows.
    """
    contents = fetch(CLDR_SCRIPT_METADATA_URL)
    rows = csv.reader(StringIO(contents.decode('utf-8-sig')))
    header = next((row for row in rows if 'Script_Code' in row), [])
    if 'RTL?' not in header:
        raise ValueError('Invalid Unicode CLDR script metadata header.')
    code_column = header.index('Script_Code')
    if not any(
        len(row) == len(header) and re.fullmatch(r'[A-Z][a-z]{3}', row[code_column])
        for row in rows
    ):
        raise ValueError('No Unicode CLDR script metadata rows found.')
    return contents


def load_cldr_language_groups(fetch: Download) -> bytes:
    """
    Validate and preserve the published CLDR language containment XML.
    """
    contents = fetch(CLDR_LANGUAGE_GROUPS_URL)
    unicode_cldr.parse_cldr_language_groups(contents, source=CLDR_LANGUAGE_GROUPS_URL)
    return contents


def load_iana_registry(fetch: Download) -> bytes:
    """
    Preserve the registry text byte for byte after checking its header.
    """
    contents = fetch(IANA_URL)
    text = contents.decode('utf-8')
    if not re.match(r'File-Date: [0-9]{4}-[0-9]{2}-[0-9]{2}\r?\n%%\r?\n', text):
        raise ValueError('Invalid IANA language subtag registry header.')
    return contents


CLDR_BCP47_INDEX = 'https://api.github.com/repos/unicode-org/cldr/contents/common/bcp47'
CLDR_BCP47_BASE = 'https://raw.githubusercontent.com/unicode-org/cldr/main/common/bcp47'


def github_file_revision(contents: bytes) -> tuple[str, str]:
    """
    Return the SHA and UTC committer date from a file history response.
    """
    commits = json.loads(contents)
    if not isinstance(commits, list) or not commits:
        raise ValueError('Missing upstream file history.')
    revision = commits[0]
    sha = revision['sha']
    timestamp = revision['commit']['committer']['date']
    if not re.fullmatch(r'[0-9a-f]{40}', sha) or not re.fullmatch(
        r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z', timestamp
    ):
        raise ValueError('Invalid upstream file revision.')
    return sha, date.fromisoformat(timestamp[:10]).isoformat()


def _bcp47_dataset(filename: str) -> Dataset:
    if filename in t.SNAPSHOT_NAMES:
        registry = t
        registry_name = 'transform'
    else:
        registry = u
        registry_name = 'locale'
    url = f'{CLDR_BCP47_BASE}/{filename}'
    query = urlencode(dict(sha='main', path=f'common/bcp47/{filename}', per_page=1))
    history_url = f'https://api.github.com/repos/unicode-org/cldr/commits?{query}'

    def load(fetch: Download) -> bytes:
        listing = json.loads(fetch(CLDR_BCP47_INDEX))
        unexpected = {
            entry['name']
            for entry in listing
            if entry['name'].endswith('.xml')
            and (registry is u or entry['name'].startswith(('transform', 'test_')))
        }.difference(t.SNAPSHOT_NAMES + u.SNAPSHOT_NAMES)
        if unexpected:
            raise ValueError(
                f'Unsupported CLDR BCP 47 files: {", ".join(sorted(unexpected))}.'
            )
        sha, _ = github_file_revision(fetch(history_url))
        contents = fetch(url.replace('/main/', f'/{sha}/', 1))
        registry.read_snapshot(contents)
        return contents

    return Dataset(
        f'cldr-{filename.removesuffix(".xml").replace("_", "-")}',
        f'cldr/common/bcp47/{filename}',
        load,
        ((f'CLDR {registry_name} registry', url),),
        'XML, UTF-8',
        'Copy',
        commit_history_url=history_url,
    )


DATASETS = (
    Dataset(
        'iso-3166-1',
        iso3166_1.DEFAULT_PATH.name,
        load_iso_country_assignments,
        (
            ('inwebo English country data', f'{ISO_COUNTRY_NAMES_URL}-EN.csv'),
            ('Debian assignment comparison', ISO_COUNTRY_ASSIGNMENTS_URL),
        ),
        'CSV, UTF-8',
        'Copy',
    ),
    Dataset(
        'iso-3166-1-reserved',
        iso3166_1.RESERVED_PATH.name,
        load_iso_country_reserved,
        (
            ('ISO 3166 scraper', ISO_COUNTRY_DETAILS_URL),
            ('inwebo English country data', f'{ISO_COUNTRY_NAMES_URL}-EN.csv'),
            ('Debian assignment comparison', ISO_COUNTRY_ASSIGNMENTS_URL),
        ),
        'CSV, UTF-8',
        'Derived',
    ),
    Dataset(
        'iso-3166-2',
        'country_iso-3166-2.json',
        partial(
            load_iso_country_json,
            url=ISO_SUBDIVISIONS_URL,
            key='3166-2',
            record_type='subdivision',
        ),
        (('ISO 3166-2 subdivisions', ISO_SUBDIVISIONS_URL),),
        'JSON, UTF-8',
        'Copy',
    ),
    Dataset(
        'iso-3166-3',
        'country_iso-3166-3.json',
        partial(
            load_iso_country_json,
            url=ISO_FORMER_COUNTRIES_URL,
            key='3166-3',
            record_type='former country',
        ),
        (('ISO 3166-3 former countries', ISO_FORMER_COUNTRIES_URL),),
        'JSON, UTF-8',
        'Copy',
    ),
    Dataset(
        'un-m-49',
        'country_un-m-49.csv',
        load_m49_countries,
        (('UN M49 overview', M49_URL),),
        'CSV, UTF-8',
        'Derived',
    ),
    Dataset(
        'un-m-49-history',
        'country_un-m-49_history.json',
        load_m49_history,
        (('UN M49 changes', M49_HISTORY_URL),),
        'JSON, UTF-8',
        'Derived',
    ),
    Dataset(
        'iso-639-2',
        'language_iso-639-2.txt',
        load_iso_639_2,
        (('ISO 639-2 list', ISO_639_2_URL),),
        'Pipe-delimited text, UTF-8',
        'Copy',
    ),
    Dataset(
        'iso-639-2-changes',
        language_common.ISO6392_CHANGES_PATH.name,
        load_iso_639_2_changes,
        (('ISO 639-2 code changes', ISO_639_2_CHANGES_URL),),
        'CSV, UTF-8',
        'Derived',
    ),
    Dataset(
        'iso-639-3',
        'language_iso-639-3.tab',
        load_iso_639_3,
        (('ISO 639-3 language table', ISO_639_3_URL),),
        'Tab-delimited text, UTF-8',
        'Copy',
    ),
    Dataset(
        'iso-639-3-macrolanguages',
        iso639_3.MACROLANGUAGES_PATH.name,
        load_iso_639_3_macrolanguages,
        (('ISO 639-3 macrolanguage table', ISO_639_3_MACROLANGUAGES_URL),),
        'Tab-delimited text, UTF-8',
        'Copy',
    ),
    Dataset(
        'iso-639-3-retirements',
        iso639_3.RETIREMENTS_PATH.name,
        load_iso_639_3_retirements,
        (('ISO 639-3 retirement table', ISO_639_3_RETIREMENTS_URL),),
        'Tab-delimited text, UTF-8',
        'Copy',
    ),
    Dataset(
        'iso-639-5',
        'language_iso-639-5.csv',
        load_iso_639_5,
        (('ISO 639-5 list', ISO_639_5_URL),),
        'CSV, UTF-8',
        'Derived',
    ),
    Dataset(
        'iso-15924',
        'scripts_iso-15924.txt',
        load_iso_scripts,
        (('ISO 15924 code list', ISO_15924_URL),),
        'Semicolon-delimited text, UTF-8',
        'Copy',
    ),
    Dataset(
        'unicode-cldr-metadata',
        'scripts_unicode-cldr-metadata.csv',
        load_cldr_script_metadata,
        (('CLDR Script Metadata', CLDR_SCRIPT_METADATA_URL),),
        'CSV, UTF-8',
        'Copy',
    ),
    Dataset(
        'unicode-cldr-language-groups',
        unicode_cldr.CLDR_GROUPS_PATH.name,
        load_cldr_language_groups,
        (('CLDR language containment', CLDR_LANGUAGE_GROUPS_URL),),
        'XML, UTF-8',
        'Copy',
    ),
    *(_bcp47_dataset(filename) for filename in t.SNAPSHOT_NAMES + u.SNAPSHOT_NAMES),
    Dataset(
        'iana',
        'language_iana-subtag-registry.txt',
        load_iana_registry,
        (('IANA Language Subtag Registry', IANA_URL),),
        'IANA registry text, UTF-8',
        'Copy',
        r'(?m)^File-Date: (\d{4}-\d{2}-\d{2})$',
    ),
)


def add_path_arguments(parser: ArgumentParser, label: str) -> None:
    """
    Use the same options and defaults for both locale sync commands.
    """
    for dataset in DATASETS:
        parser.add_argument(
            f'--{dataset.name}-path',
            dest=dataset.name.replace('-', '_'),
            type=Path,
            default=REFERENCE_DIRECTORY / dataset.filename,
            help=f'{label} path (default: %(default)s).',
        )


def dataset_paths(options: dict[str, str | Path]) -> dict[str, Path]:
    """
    Resolve each dataset name to its supplied command argument.
    """
    return {
        dataset.name: Path(options[dataset.name.replace('-', '_')])
        for dataset in DATASETS
    }
