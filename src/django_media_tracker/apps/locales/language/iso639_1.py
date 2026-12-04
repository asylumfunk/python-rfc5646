"""
Represent ISO 639-1 languages derived from the ISO 639-2 collection.
"""

import csv
import re
from dataclasses import dataclass
from datetime import date
from functools import cache
from pathlib import Path

from django_media_tracker.apps.locales.language import iso639_2
from django_media_tracker.apps.locales.language.common import LanguageCollection

DEFAULT_PATH = iso639_2.DEFAULT_PATH
HISTORY = LanguageCollection(lambda: iso639_2.index_changes(alpha2=True))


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
        return _addition_dates().get(self.code)


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6391Language]:
    """
    Select alpha-2 records, reusing the ISO 639-2 collection by default.
    """
    source = (
        iso639_2.LANGUAGES if path == DEFAULT_PATH else iso639_2.load_languages(path)
    )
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
        return LANGUAGES.get(self._successor_code) if self._successor_code else None


def _load_retirements(
    path: Path = iso639_2.CHANGES_PATH,
) -> dict[str, ISO6391Retirement]:
    """
    Read former alpha-2 codes from the shared ISO 639 change snapshot.
    """
    marker = re.compile(r'\[-([a-z]{2})\]')
    retirements = {}
    with path.open(encoding='utf-8', newline='') as source:
        for row in csv.DictReader(source):
            codes = row['ISO 639-1 Code']
            former_codes = marker.findall(codes)
            if not former_codes:
                continue
            successor = marker.sub('', codes).strip()
            if not re.fullmatch(r'[a-z]{2}', successor):
                alpha3 = iso639_2.change_successor(row['ISO 639-2 Code'], row['Notes'])
                language = iso639_2.LANGUAGES.get(alpha3) if alpha3 else None
                successor = language._alpha2 if language else None
            for code in former_codes:
                retirements[code] = ISO6391Retirement(
                    code,
                    row['English name of Language'],
                    date.fromisoformat(row['Date Added or Changed']),
                    successor,
                )
    return retirements


RETIREMENTS = LanguageCollection(_load_retirements)


@cache
def _addition_dates() -> dict[str, date]:
    """
    Index the earliest published Add date for each alpha-2 code.
    """
    dates: dict[str, date] = {}
    with iso639_2.CHANGES_PATH.open(encoding='utf-8', newline='') as source:
        for row in csv.DictReader(source):
            code = row['ISO 639-1 Code'].strip()
            if row['Category of Change'] != 'Add' or not re.fullmatch(
                r'[a-z]{2}', code
            ):
                continue
            effective = date.fromisoformat(row['Date Added or Changed'])
            dates[code] = min(dates.get(code, effective), effective)
    return dates


def lookup_language_at(
    code: str, on_date: date
) -> ISO6391Language | ISO6391Retirement | None:
    """
    Look up a literal alpha-2 code on a date using the documented code changes.
    """
    if (retirement := RETIREMENTS.get(code)) is not None:
        added = _addition_dates().get(retirement.code)
        if added is not None and on_date < added:
            return None
        return retirement if on_date < retirement.effective else None
    language = LANGUAGES.get(code)
    if language is None:
        return None
    added = language.effective
    return language if added is None or on_date >= added else None


def name_history(code: str) -> tuple[iso639_2.ISO639CodeChange, ...]:
    """
    Return dated additions, renames, and alternate names for an alpha-2 code.
    """
    return iso639_2.select_name_changes(HISTORY.get(code, ()))


def lookup_name_at(code: str, on_date: date) -> str | None:
    """
    Return the documented English name of a valid alpha-2 code on a date.
    """
    return iso639_2.lookup_name_at(code, on_date, alpha2=True)


def resolve_language(code: str) -> ISO6391Language | None:
    """
    Look up a current code or follow a former code to its alpha-2 successor.
    """
    if (language := LANGUAGES.get(code)) is not None:
        return language
    retirement = RETIREMENTS.get(code)
    return retirement.replacement if retirement is not None else None
