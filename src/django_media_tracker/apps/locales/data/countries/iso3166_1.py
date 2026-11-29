"""
Represent countries and territories from the synced ISO 3166-1 snapshot.
"""

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.data.countries.iso3166_2 import (
        ISO3166Subdivision,
    )

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-1.json'


@dataclass(frozen=True, slots=True)
class ISO3166Country:
    """
    Store an ISO assignment and the accompanying details from the snapshot.
    """

    alpha2_code: str
    alpha3_code: str
    numeric_code: str
    short_name: str
    short_name_lower_case: str
    full_name: str | None = None
    remarks: str | None = None
    independent: str | None = None
    territory_name: str | None = None
    status: str | None = None
    subdivision_categories: list[dict[str, object]] | None = None
    subdivisions: list[dict[str, object]] | None = None
    additional_information: list[dict[str, object]] | None = None
    change_history: list[dict[str, object]] | None = None
    short_name_fr: str | None = None
    short_name_lower_case_fr: str | None = None
    full_name_fr: str | None = None
    remarks_fr: str | None = None

    def __getitem__(self, code: str) -> 'ISO3166Subdivision':
        """
        Look up a child subdivision by its suffix or full code.
        """
        return self.children[code]

    @property
    def children(self) -> 'CountryCollection[ISO3166Subdivision]':
        """
        Index subdivisions by suffix and accept full codes on lookup.
        """
        return CountryCollection(
            self._load_children,
            code_prefix=f'{self.alpha2_code}-',
        )

    def _load_children(self) -> 'dict[str, ISO3166Subdivision]':
        from django_media_tracker.apps.locales.data.countries.iso3166_2 import (
            SUBDIVISIONS,
        )

        prefix = f'{self.alpha2_code.upper()}-'
        return {
            code.removeprefix(prefix): subdivision
            for code, subdivision in SUBDIVISIONS.items()
            if code.startswith(prefix)
        }


def load_countries(path: Path = DEFAULT_PATH) -> dict[str, ISO3166Country]:
    """
    Read the synced ISO JSON and index assignments by alpha-2 code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['countries']
    countries: dict[str, ISO3166Country] = {}
    for record in records:
        country = ISO3166Country(**record)
        code = country.alpha2_code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate ISO 3166-1 alpha-2 code: {code!r}')
        countries[code] = country
    return countries


class ISO3166CountryCollection(CountryCollection[ISO3166Country]):
    """
    Index ISO 3166-1 countries by alpha-2 and numeric code.
    """

    @cached_property
    def _countries_by_numeric_code(self) -> dict[str, ISO3166Country]:
        return {country.numeric_code: country for country in self._countries.values()}

    def __getitem__(self, code: str) -> ISO3166Country:
        """
        Look up a country by alpha-2 code or three-digit numeric code.
        """
        if len(code) == 3 and code.isdecimal():
            return self._countries_by_numeric_code[code]
        return super().__getitem__(code)


COUNTRIES = ISO3166CountryCollection(load_countries)
