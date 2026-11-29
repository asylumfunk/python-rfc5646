"""
Represent former countries from the synced ISO 3166-3 snapshot.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-3.json'
CountryT = TypeVar('CountryT')


@dataclass(frozen=True, slots=True)
class ISO3166FormerCountry:
    """
    Store a former country's codes, name, and published withdrawal date.
    """

    alpha_2: str
    alpha_3: str
    alpha_4: str
    name: str
    withdrawal_date: str
    numeric: str | None = None
    comment: str | None = None


def load_countries(path: Path = DEFAULT_PATH) -> dict[str, ISO3166FormerCountry]:
    """
    Read the synced ISO JSON and index former countries by their alpha-4 codes.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['3166-3']
    countries: dict[str, ISO3166FormerCountry] = {}
    for record in records:
        country = ISO3166FormerCountry(**record)
        code = country.alpha_4
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate ISO 3166-3 alpha-4 code: {code!r}')
        countries[code] = country
    return countries


COUNTRIES = CountryCollection(load_countries)


def _successor_code(former: ISO3166FormerCountry) -> str | None:
    suffix = former.alpha_4[2:]
    # ISO 3166-3 uses AA when the alpha-2 code remained the same and
    # HH or XX when a single successor cannot be identified.
    if suffix == 'AA':
        return former.alpha_2
    if suffix in ('HH', 'XX', 'OO'):
        return None
    return suffix


def _replacement_code(code: str) -> str | None:
    from django_media_tracker.apps.locales.data import iana_subtag_registry

    # UK is an ISO exceptionally reserved alias for the United Kingdom.
    if code == 'UK':
        return 'GB'
    if len(code) == 2 and code.isalpha():
        try:
            region = iana_subtag_registry.REGIONS.get(code)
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
        if code in (former.alpha_2, former.alpha_3, former.alpha_4, former.numeric)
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
