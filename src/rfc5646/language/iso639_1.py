"""
Represent ISO 639-1 languages derived from the ISO 639-2 collection.
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from rfc5646.language import common as language_common
from rfc5646.language import iso639_2
from rfc5646.language.common import LanguageCollection
from rfc5646.language.common import is_effective_on

DEFAULT_PATH = iso639_2.DEFAULT_PATH
HISTORY = LanguageCollection(lambda: language_common.index_iso6392_changes(alpha2=True))


@dataclass(frozen=True, slots=True)
class ISO6391Language:
    """
    Store an ISO 639-1 alpha-2 code and its name fields.
    """

    _alpha2: str
    name: str

    @property
    def code(self) -> str:
        """
        Return the ISO 639-1 alpha-2 code.
        """
        return self._alpha2

    @property
    def effective(self) -> date | None:
        """
        Return the published addition date, when the change log records one.
        """
        return language_common.index_iso6392_addition_dates(alpha2=True).get(self.code)


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6391Language]:
    """
    Select alpha-2 records, reusing the ISO 639-2 collection by default.
    """
    if path == DEFAULT_PATH:
        source = iso639_2.LANGUAGES
    else:
        source = iso639_2.load_languages(path)
    languages: dict[str, ISO6391Language] = {}
    for record in source.values():
        if not record._alpha2:
            continue
        code = record._alpha2.lower()
        if code in RETIREMENTS:
            continue
        if code in languages:
            raise ValueError(f'{path}: duplicate alpha-2 language code {code}.')
        languages[code] = ISO6391Language(code, record.name)
    return languages


LANGUAGES = LanguageCollection(load_languages)


@dataclass(frozen=True, slots=True)
class ISO6391Retirement:
    """
    Record a former alpha-2 code and its current alpha-2 successor, if any.
    """

    _alpha2: str
    name: str
    effective: date
    _successor_code: str | None

    @property
    def code(self) -> str:
        """
        Return the former ISO 639-1 code.
        """
        return self._alpha2

    @property
    def replacement(self) -> ISO6391Language | None:
        """
        Return the current ISO 639-1 successor when available.
        """
        if self._successor_code:
            return LANGUAGES.get(self._successor_code)
        return None


def _load_retirements(
    path: Path = language_common.ISO6392_CHANGES_PATH,
) -> dict[str, ISO6391Retirement]:
    """
    Read former alpha-2 codes from the shared ISO 639 change snapshot.
    """
    retirements = {}
    for change in language_common.read_iso6392_changes(path):
        former_codes, successor = language_common.parse_iso6392_retirement_markers(
            change.alpha2, width=2
        )
        if not former_codes:
            continue
        if not re.fullmatch(r'[a-z]{2}', successor):
            alpha3 = language_common.iso6392_change_successor(
                change.alpha3, change._notes
            )
            language = None
            if alpha3:
                language = iso639_2.LANGUAGES.get(alpha3)
            successor = None
            if language:
                successor = language._alpha2
        for code in former_codes:
            retirements[code] = ISO6391Retirement(
                code,
                change.name,
                change.effective,
                successor,
            )
    return retirements


RETIREMENTS = LanguageCollection(_load_retirements)


def lookup_language_at(
    code: str, on_date: date
) -> ISO6391Language | ISO6391Retirement | None:
    """
    Look up a literal alpha-2 code on a date using the documented code changes.
    """
    retirement = RETIREMENTS.get(code)
    retired = None
    if retirement is not None:
        record = retirement
        retired = retirement.effective
    else:
        record = LANGUAGES.get(code)
    if record is None:
        return None
    if is_effective_on(
        on_date,
        added=language_common.index_iso6392_addition_dates(alpha2=True).get(
            record.code
        ),
        retired=retired,
    ):
        return record
    return None


def name_history(code: str) -> tuple[language_common.ISO6392CodeChange, ...]:
    """
    Return dated additions, renames, and alternate names for an alpha-2 code.
    """
    return language_common.select_iso6392_name_changes(HISTORY.get(code, ()))


def lookup_name_at(code: str, on_date: date) -> str | None:
    """
    Return the documented English name of a valid alpha-2 code on a date.
    """
    language = lookup_language_at(code, on_date)
    if language is None:
        return None
    return language_common.select_iso6392_name_at(
        name_history(code), on_date, language.name
    )


def resolve_language(code: str) -> ISO6391Language | None:
    """
    Look up a current code or follow a former code to its alpha-2 successor.
    """
    if (language := LANGUAGES.get(code)) is not None:
        return language
    retirement = RETIREMENTS.get(code)
    if retirement is not None:
        return retirement.replacement
    return None
