"""
Represent languages and groups in the bundled ISO 639-2 snapshot.
"""

import re
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import common
from django_media_tracker.apps.locales.language import iso639_5
from django_media_tracker.apps.locales.language.common import LanguageCollection
from django_media_tracker.apps.locales.language.common import index_language_records
from django_media_tracker.apps.locales.language.common import is_effective_on

SNAPSHOT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2.txt'
DEFAULT_PATH = SNAPSHOT_PATH
HISTORY = LanguageCollection(lambda: common.index_iso6392_changes(alpha2=False))


def name_history(code: str) -> tuple[common.ISO6392CodeChange, ...]:
    """
    Return dated additions, renames, and alternate names for a literal code.
    """
    return common.select_iso6392_name_changes(HISTORY.get(code, ()))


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
    for change in common.read_iso6392_changes():
        if (
            change.category is not common.ISO6392ChangeCategory.ADDED
            or 'alpha-2' in change._notes.lower()
        ):
            continue
        effective = change.effective
        for code in re.findall(r'\b[a-z]{3}\b', change.alpha3):
            dates[code] = min(dates.get(code, effective), effective)
    return dates


def _load_retirements(
    path: Path = common.ISO6392_CHANGES_PATH,
) -> dict[str, ISO6392Retirement]:
    """
    Load the withdrawn and deprecated alpha-3 codes from the change history.
    """
    retired_marker = re.compile(r'\[-([a-z]{3})\]')
    retirements = {}
    for change in common.read_iso6392_changes(path):
        codes = change.alpha3
        retired_codes = retired_marker.findall(codes)
        if not retired_codes:
            continue
        successor = common.iso6392_change_successor(codes, change._notes)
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


def lookup_name_at(code: str, on_date: date) -> str | None:
    """
    Return the documented English name of a literal code on a date.
    """
    language = lookup_language_at(code, on_date)
    if language is None:
        return None
    return common.select_iso6392_name_at(name_history(code), on_date, language.name)


def resolve_language(code: str) -> ISO6392Language | None:
    """
    Resolve a current code or follow a retired code to its replacement.
    """
    if (language := LANGUAGES.get(code)) is not None:
        return language
    retirement = RETIREMENTS.get(code)
    return retirement.replacement if retirement is not None else None
