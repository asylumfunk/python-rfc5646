"""
Represent former countries from the synced ISO 3166-3 snapshot.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-3.json'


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
