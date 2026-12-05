"""
Represent former countries from the synced ISO 3166-3 snapshot.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from django_media_tracker.apps.locales.geography.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography.common import CountryCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-3.json'
CountryT = TypeVar('CountryT')


@dataclass(frozen=True, slots=True)
class ISO3166FormerCountry:
    """
    Store a former country's codes, name, and published withdrawal date.
    """

    _alpha_2: str
    _alpha_3: str
    _alpha4: str
    _name: str
    _withdrawal_date: str
    _numeric: str | None = None
    _comment: str | None = None

    @property
    def code(self) -> str:
        """
        Return the ISO 3166-3 alpha-4 code.
        """
        return self._alpha4

    @property
    def name(self) -> str:
        """
        Return the record's display name.
        """
        return self._name


def _load_countries(path: Path = DEFAULT_PATH) -> dict[str, ISO3166FormerCountry]:
    """
    Read the synced ISO JSON and index former countries by their alpha-4 codes.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['3166-3']
    countries: dict[str, ISO3166FormerCountry] = {}
    for record in records:
        country = ISO3166FormerCountry(
            _alpha4=record['alpha_4'],
            **{f'_{key}': value for key, value in record.items() if key != 'alpha_4'},
        )
        code = country.code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate ISO 3166-3 alpha-4 code: {code!r}')
        countries[code] = country
    return countries


COUNTRIES = CountryCollection(_load_countries)


def _successor_code(former: ISO3166FormerCountry) -> str | None:
    suffix = former.code[2:]
    # ISO 3166-3 uses AA when the alpha-2 code remained the same and
    # HH or XX when a single successor cannot be identified.
    if suffix == 'AA':
        return former._alpha_2
    if suffix in ('HH', 'XX', 'OO'):
        return None
    return suffix


def _replacement_code(code: str) -> str | None:
    from django_media_tracker.apps.locales.subtag import iana

    # UK is an ISO exceptionally reserved alias for the United Kingdom.
    if code == 'UK':
        return 'GB'
    if len(code) == 2 and code.isalpha():
        try:
            region = iana.REGIONS.get(code)
        except FileNotFoundError:
            region = None
        if region is not None and region.preferred_value:
            return region.preferred_value.upper()

    try:
        former_countries = tuple(COUNTRIES.values())
    except FileNotFoundError:
        return None
    successors = {
        _successor_code(former)
        for former in former_countries
        if code in (former._alpha_2, former._alpha_3, former.code, former._numeric)
    }
    return successors.pop() if len(successors) == 1 else None


def lookup_country_alias(code: str, countries: Mapping[str, CountryT]) -> CountryT:
    """
    Follow unambiguous replacements to a country in the supplied collection.
    """
    candidate = code.upper()
    seen: set[str] = set()
    while candidate.isascii() and candidate not in seen and len(candidate) in (2, 3, 4):
        if candidate in countries:
            return countries[candidate]
        seen.add(candidate)
        replacement = _replacement_code(candidate)
        if replacement is None:
            break
        candidate = replacement
    raise KeyError(code)
