"""
Represent countries and areas from the synced UN M49 overview.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_un-m-49.json'


@dataclass(frozen=True, slots=True)
class UNM49Country:
    """
    Store a UN M49 country or area and its geographic classifications.
    """

    country_or_area: str
    m49_code: str
    global_code: str
    global_name: str
    region_code: str
    region_name: str
    subregion_code: str
    subregion_name: str
    intermediate_region_code: str
    intermediate_region_name: str
    iso_alpha2_code: str = ''
    iso_alpha3_code: str = ''
    least_developed_countries: str = ''
    landlocked_developing_countries: str = ''
    small_island_developing_states: str = ''


def load_countries(path: Path = DEFAULT_PATH) -> dict[str, UNM49Country]:
    """
    Read the synced UN JSON, using M49 codes for entries without alpha-2 codes.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['countries']
    countries: dict[str, UNM49Country] = {}
    for record in records:
        country = UNM49Country(**record)
        code = country.iso_alpha2_code or country.m49_code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate UN M49 country key: {code!r}')
        countries[code] = country
    return countries


COUNTRIES = CountryCollection(load_countries)
