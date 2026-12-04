"""
Represent languages and groups in the bundled ISO 639-2 snapshot.
"""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import cache
from io import StringIO
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import iso639_5
from django_media_tracker.apps.locales.language.common import LanguageCollection
from django_media_tracker.apps.locales.language.common import index_language_records
from django_media_tracker.apps.locales.language.common import is_effective_on

SNAPSHOT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2.txt'
DEFAULT_PATH = SNAPSHOT_PATH
CHANGES_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2_changes.csv'


class ChangeCategory(StrEnum):
    """
    Represent the Library of Congress change categories and blank cells.
    """

    ADDED = 'Add'
    DEPRECATED = 'Dep'
    CODE_CHANGE = 'CC'
    NAME_CHANGE = 'NC'
    VARIANT_NAME_ADDED = 'NA'
    UNSPECIFIED = ''


@dataclass(frozen=True, slots=True)
class ISO639CodeChange:
    """
    Keep the published fields for one ISO 639 change table row.
    """

    alpha2: str
    alpha3: str
    name: str
    effective: date
    category: ChangeCategory
    _notes: str


@cache
def _read_bundled_changes() -> tuple[ISO639CodeChange, ...]:
    """
    Parse the bundled CSV on first access.
    """
    return parse_changes(CHANGES_PATH.read_text(encoding='utf-8'), source=CHANGES_PATH)


def read_changes(path: Path = CHANGES_PATH) -> tuple[ISO639CodeChange, ...]:
    """
    Reuse bundled change records or read a custom snapshot in source order.
    """
    if path == CHANGES_PATH:
        return _read_bundled_changes()
    return parse_changes(path.read_text(encoding='utf-8'), source=path)


def parse_changes(text: str, *, source: Path | str) -> tuple[ISO639CodeChange, ...]:
    """
    Parse dated change rows, skipping the known undated afa duplicate.
    """
    changes = []
    reader = csv.DictReader(StringIO(text, newline=''))
    for row in reader:
        effective = row['Date Added or Changed'].strip()
        alpha3 = row['ISO 639-2 Code'].strip()
        if not effective:
            if alpha3 == 'afa':
                continue
            raise ValueError(
                f'{source}: missing change date on line {reader.line_num}.'
            )
        category = row['Category of Change'].strip()
        try:
            change_category = ChangeCategory(category)
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid change category {category!r} '
                f'on line {reader.line_num}.'
            ) from error
        changes.append(
            ISO639CodeChange(
                row['ISO 639-1 Code'],
                alpha3,
                row['English name of Language'],
                date.fromisoformat(effective),
                change_category,
                row['Notes'],
            ),
        )
    return tuple(changes)


def index_changes(
    *, alpha2: bool, path: Path = CHANGES_PATH
) -> dict[str, tuple[ISO639CodeChange, ...]]:
    """
    Index changes by code in ascending effective date order.
    """
    changes = read_changes(path)
    width = 2 if alpha2 else 3
    pattern = re.compile(rf'(?<![a-z])[a-z]{{{width}}}(?![a-z])')
    history: dict[str, list[ISO639CodeChange]] = defaultdict(list)
    for change in sorted(changes, key=lambda row: row.effective):
        codes = pattern.findall(change.alpha2 if alpha2 else change.alpha3)
        for code in dict.fromkeys(codes):
            history[code].append(change)
    return {code: tuple(records) for code, records in history.items()}


HISTORY = LanguageCollection(lambda: index_changes(alpha2=False))


def name_history(code: str) -> tuple[ISO639CodeChange, ...]:
    """
    Return dated additions, renames, and alternate names for a literal code.
    """
    return select_name_changes(HISTORY.get(code, ()))


def select_name_changes(
    changes: tuple[ISO639CodeChange, ...],
) -> tuple[ISO639CodeChange, ...]:
    """
    Select the published rows that establish or update a name.
    """
    return tuple(
        change
        for change in changes
        if change.name
        and change.category
        in (
            ChangeCategory.ADDED,
            ChangeCategory.NAME_CHANGE,
            ChangeCategory.VARIANT_NAME_ADDED,
        )
    )


@dataclass(frozen=True, slots=True)
class ISO6392Language:
    """
    Store an ISO 639-2 entry with its bibliographic and terminological codes.
    """

    _alpha2: str | None
    _alpha3b: str
    _alpha3t: str
    name: str

    @property
    def code(self) -> str:
        """
        Return the ISO 639-2 terminological code.
        """
        return self._alpha3t

    @property
    def effective(self) -> date | None:
        """
        Return the earliest published addition date for either alpha-3 code.
        """
        dates = _addition_dates()
        return min(
            (dates[code] for code in (self._alpha3t, self._alpha3b) if code in dates),
            default=None,
        )

    @property
    def group_type(self) -> iso639_5.LanguageGroupType | None:
        """
        Resolve the published ISO 639-2 classification for this group code.
        """
        group = iso639_5.LANGUAGES.get(self.code)
        return group._iso639_2_group_type if group is not None else None


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6392Language]:
    """
    Read ISO 639-2 records from the publisher's pipe-delimited snapshot.
    """
    return parse_languages(path.read_text(encoding='utf-8-sig'), source=path)


def parse_languages(
    text: str, *, source: Path | str = 'ISO 639-2'
) -> dict[str, ISO6392Language]:
    """
    Parse and index the publisher's pipe-delimited code list.
    """
    rows = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        columns = line.split('|')
        if len(columns) != 5:
            raise ValueError(f'{source}: expected five columns on line {line_number}.')
        bibliographic, terminological, alpha2, name, _ = columns
        rows.append(
            {
                '_alpha2': alpha2 or None,
                '_alpha3b': bibliographic,
                '_alpha3t': terminological or bibliographic,
                'name': name,
            },
        )
    if not rows:
        raise ValueError(f'{source}: no ISO 639-2 language records.')
    return index_language_records(
        rows,
        ISO6392Language,
        '_alpha3t',
        source,
        alias_fields=('_alpha3b',),
    )


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language._alpha2,
        language._alpha3b,
    ),
)


@dataclass(frozen=True, slots=True)
class ISO6392Retirement:
    """
    Record a withdrawn or deprecated ISO 639-2 code and its successor.
    """

    _alpha3: str
    name: str
    effective: date
    _successor_code: str | None

    @property
    def code(self) -> str:
        """
        Return the former ISO 639-2 code.
        """
        return self._alpha3

    @property
    def replacement(self) -> ISO6392Language | None:
        """
        Return the current successor when it is available.
        """
        return LANGUAGES.get(self._successor_code) if self._successor_code else None


@cache
def _addition_dates() -> dict[str, date]:
    """
    Index recorded ISO 639-2 additions by their alpha-3 codes.
    """
    dates: dict[str, date] = {}
    for change in read_changes():
        if (
            change.category is not ChangeCategory.ADDED
            or 'alpha-2' in change._notes.lower()
        ):
            continue
        effective = change.effective
        for code in re.findall(r'\b[a-z]{3}\b', change.alpha3):
            dates[code] = min(dates.get(code, effective), effective)
    return dates


def change_successor(codes: str, notes: str) -> str | None:
    """
    Extract an unambiguous alpha-3 successor from a published change row.
    """
    current_codes = re.findall(r'\b[a-z]{3}\b', re.sub(r'\[-[a-z]{3}\]', '', codes))
    if not current_codes:
        # Some replacements are named only in the notes, as for mol.
        current_codes = re.findall(r'\b([a-z]{3})\s*\(639-2/T\)', notes)
    return current_codes[0] if len(set(current_codes)) == 1 else None


def _load_retirements(path: Path = CHANGES_PATH) -> dict[str, ISO6392Retirement]:
    """
    Load the withdrawn and deprecated alpha-3 codes from the change history.
    """
    retired_marker = re.compile(r'\[-([a-z]{3})\]')
    retirements = {}
    for change in read_changes(path):
        codes = change.alpha3
        retired_codes = retired_marker.findall(codes)
        if not retired_codes:
            continue
        successor = change_successor(codes, change._notes)
        for code in retired_codes:
            retirements[code] = ISO6392Retirement(
                code,
                change.name,
                change.effective,
                successor,
            )
    return retirements


RETIREMENTS = LanguageCollection(_load_retirements)


def lookup_language_at(
    code: str, on_date: date
) -> ISO6392Language | ISO6392Retirement | None:
    """
    Look up a literal alpha-3 code within its documented date bounds.
    """
    code = code.lower()
    if not re.fullmatch(r'[a-z]{3}', code):
        return None
    retirement = RETIREMENTS.get(code)
    if not is_effective_on(
        on_date,
        added=_addition_dates().get(code),
        retired=retirement.effective if retirement is not None else None,
    ):
        return None
    return retirement if retirement is not None else LANGUAGES.get(code)


def lookup_name_at(code: str, on_date: date, *, alpha2: bool = False) -> str | None:
    """
    Return the documented English name of a literal code on a date.
    """
    if alpha2:
        from django_media_tracker.apps.locales.language import iso639_1

        language = iso639_1.lookup_language_at(code, on_date)
        changes = iso639_1.name_history(code)
    else:
        language = lookup_language_at(code, on_date)
        changes = name_history(code)
    if language is None:
        return None
    if not changes:
        return language.name
    for change in reversed(changes):
        if change.effective <= on_date:
            return change.name
    first = changes[0]
    if first.category is ChangeCategory.NAME_CHANGE:
        # The publisher often gives the former English name before a semicolon.
        match = re.match(
            r'^(?:Name changed|Changed|Change)?\s*from\s+([^;]+)',
            first._notes,
            flags=re.IGNORECASE,
        )
        if match:
            return match[1].strip().strip('"') or None
    return None


def resolve_language(code: str) -> ISO6392Language | None:
    """
    Resolve a current code or follow a retired code to its replacement.
    """
    if (language := LANGUAGES.get(code)) is not None:
        return language
    retirement = RETIREMENTS.get(code)
    return retirement.replacement if retirement is not None else None
