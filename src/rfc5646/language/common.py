"""
Provide collections and indexing for language snapshots.
"""

import csv
import re
from collections import defaultdict
from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import cache
from functools import cached_property
from io import StringIO
from pathlib import Path
from typing import TypeVar

from rfc5646.common import REFERENCE_DIRECTORY
from rfc5646.common.codes import expand_alpha_range

LanguageT = TypeVar('LanguageT')


def is_effective_on(
    on_date: date, *, added: date | None, retired: date | None = None
) -> bool:
    """
    Check inclusive addition and exclusive retirement bounds when recorded.
    """
    return (added is None or added <= on_date) and (
        retired is None or on_date < retired
    )


class LanguageCollection(Mapping[str, LanguageT]):
    """
    Load a snapshot lazily and look up primary and alternate codes by case.
    """

    def __init__(
        self,
        load: Callable[[], Mapping[str, LanguageT]],
        *,
        alternate_codes: Callable[[LanguageT], tuple[str | None, ...]] | None = None,
    ) -> None:
        """
        Defer reading the snapshot until the collection is used.
        """
        self._load = load
        self._alternate_codes = alternate_codes

    @cached_property
    def _languages(self) -> Mapping[str, LanguageT]:
        return self._load()

    @cached_property
    def _aliases(self) -> dict[str, LanguageT]:
        aliases: dict[str, LanguageT] = {}
        if self._alternate_codes is not None:
            for language in self._languages.values():
                for code in self._alternate_codes(language):
                    if code:
                        key = code.lower()
                        previous = aliases.setdefault(key, language)
                        if previous is not language:
                            raise ValueError(
                                f'Duplicate alternate language code: {code}.'
                            )
        return aliases

    def __getitem__(self, code: str) -> LanguageT:
        """
        Resolve an exact code first, with case-insensitive alias fallback.
        """
        key = code.lower()
        if key in self._languages:
            return self._languages[key]
        return self._aliases[key]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over primary codes in snapshot order.
        """
        return iter(self._languages)

    def __len__(self) -> int:
        """
        Return the number of language records.
        """
        return len(self._languages)


def index_language_records(
    rows: Iterable[dict[str, str | None]],
    record_type: type[LanguageT],
    code_field: str,
    source: Path | str,
    *,
    alias_fields: tuple[str, ...] = (),
) -> dict[str, LanguageT]:
    """
    Index parsed records by code and expand literal ranges into individual records.
    """
    languages: dict[str, LanguageT] = {}
    for row in rows:
        code = row[code_field]
        if not code:
            raise ValueError(f'{source}: missing language code.')
        for expanded in expand_alpha_range(code, width=3):
            key = expanded.lower()
            if key in languages:
                raise ValueError(f'{source}: duplicate language code {expanded}.')
            fields = row.copy()
            for field in (code_field, *alias_fields):
                if fields.get(field) == code:
                    fields[field] = expanded
            languages[key] = record_type(**fields)
    return languages


ISO6392_CHANGES_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2_changes.csv'


class ISO6392ChangeCategory(StrEnum):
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
class ISO6392CodeChange:
    """
    Keep the published fields for one ISO 639 change table row.
    """

    alpha2: str
    alpha3: str
    name: str
    effective: date
    category: ISO6392ChangeCategory
    _notes: str


@cache
def _read_bundled_iso6392_changes() -> tuple[ISO6392CodeChange, ...]:
    """
    Parse the bundled CSV on first access.
    """
    return parse_iso6392_changes(
        ISO6392_CHANGES_PATH.read_text(encoding='utf-8'), source=ISO6392_CHANGES_PATH
    )


def read_iso6392_changes(
    path: Path = ISO6392_CHANGES_PATH,
) -> tuple[ISO6392CodeChange, ...]:
    """
    Reuse bundled change records or read a custom snapshot in source order.
    """
    if path == ISO6392_CHANGES_PATH:
        return _read_bundled_iso6392_changes()
    return parse_iso6392_changes(path.read_text(encoding='utf-8'), source=path)


def parse_iso6392_changes(
    text: str, *, source: Path | str
) -> tuple[ISO6392CodeChange, ...]:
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
            change_category = ISO6392ChangeCategory(category)
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid change category {category!r} '
                f'on line {reader.line_num}.'
            ) from error
        changes.append(
            ISO6392CodeChange(
                row['ISO 639-1 Code'],
                alpha3,
                row['English name of Language'],
                date.fromisoformat(effective),
                change_category,
                row['Notes'],
            ),
        )
    return tuple(changes)


def index_iso6392_changes(
    *, alpha2: bool, path: Path = ISO6392_CHANGES_PATH
) -> dict[str, tuple[ISO6392CodeChange, ...]]:
    """
    Index changes by code in ascending effective date order.
    """
    changes = read_iso6392_changes(path)
    if alpha2:
        width = 2
    else:
        width = 3
    pattern = re.compile(rf'(?<![a-z])[a-z]{{{width}}}(?![a-z])')
    history: dict[str, list[ISO6392CodeChange]] = defaultdict(list)
    for change in sorted(changes, key=lambda row: row.effective):
        if alpha2:
            codes = pattern.findall(change.alpha2)
        else:
            codes = pattern.findall(change.alpha3)
        for code in dict.fromkeys(codes):
            history[code].append(change)
    return {code: tuple(records) for code, records in history.items()}


def select_iso6392_name_changes(
    changes: tuple[ISO6392CodeChange, ...],
) -> tuple[ISO6392CodeChange, ...]:
    """
    Select the published rows that establish or update a name.
    """
    return tuple(
        change
        for change in changes
        if change.name
        and change.category
        in (
            ISO6392ChangeCategory.ADDED,
            ISO6392ChangeCategory.NAME_CHANGE,
            ISO6392ChangeCategory.VARIANT_NAME_ADDED,
        )
    )


def select_iso6392_name_at(
    changes: tuple[ISO6392CodeChange, ...], on_date: date, fallback: str
) -> str | None:
    """
    Select the English name documented by the ISO 639-2 change table.
    """
    if not changes:
        return fallback
    for change in reversed(changes):
        if change.effective <= on_date:
            return change.name
    first = changes[0]
    if first.category is ISO6392ChangeCategory.NAME_CHANGE:
        # The publisher often gives the former English name before a semicolon.
        match = re.match(
            r'^(?:Name changed|Changed|Change)?\s*from\s+([^;]+)',
            first._notes,
            flags=re.IGNORECASE,
        )
        if match:
            return match[1].strip().strip('"') or None
    return None


def parse_iso6392_retirement_markers(
    codes: str, *, width: int
) -> tuple[list[str], str]:
    """
    Return the marked former codes and the remaining code text.
    """
    marker = re.compile(rf'\[-([a-z]{{{width}}})\]')
    return marker.findall(codes), marker.sub('', codes).strip()


@cache
def index_iso6392_addition_dates(*, alpha2: bool) -> dict[str, date]:
    """
    Index the earliest published addition date per code for the selected part.
    """
    dates: dict[str, date] = {}
    for change in read_iso6392_changes():
        if change.category is not ISO6392ChangeCategory.ADDED:
            continue
        if alpha2:
            code = change.alpha2.strip()
            if not re.fullmatch(r'[a-z]{2}', code):
                continue
            codes = [
                code,
            ]
        else:
            if 'alpha-2' in change._notes.lower():
                continue
            codes = re.findall(r'\b[a-z]{3}\b', change.alpha3)
        for code in codes:
            dates[code] = min(dates.get(code, change.effective), change.effective)
    return dates


def iso6392_change_successor(codes: str, notes: str) -> str | None:
    """
    Extract an unambiguous alpha-3 successor from a published change row.
    """
    _, remaining = parse_iso6392_retirement_markers(codes, width=3)
    current_codes = re.findall(r'\b[a-z]{3}\b', remaining)
    if not current_codes:
        # Some replacements are named only in the notes, as for mol.
        current_codes = re.findall(r'\b([a-z]{3})\s*\(639-2/T\)', notes)
    if len(set(current_codes)) == 1:
        return current_codes[0]
    return None
