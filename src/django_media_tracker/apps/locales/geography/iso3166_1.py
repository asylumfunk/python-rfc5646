"""
Represent countries and territories from the synced ISO 3166-1 snapshot.
"""

import json
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.geography import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography import CountryCollection
from django_media_tracker.apps.locales.geography import iso3166_3

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.common.iana_subtag_registry import (
        RegionSubtag,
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

    @property
    def iana_region(self) -> 'RegionSubtag | None':
        """
        Resolve the IANA region subtag registered for this alpha-2 code.
        """
        from django_media_tracker.apps.locales.common import iana_subtag_registry

        return iana_subtag_registry.REGIONS.get(self.alpha2_code)

    full_name_fr: str | None = None
    remarks_fr: str | None = None


def load_countries(path: Path = DEFAULT_PATH) -> dict[str, ISO3166Country]:
    """
    Read the synced ISO JSON and index assignments by alpha-2 code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['countries']
    countries: dict[str, ISO3166Country] = {}
    for record in records:
        for entry in record.get('change_history') or []:
            if date_text := entry.get('date'):
                entry['date'] = date.fromisoformat(date_text)
        country = ISO3166Country(**record)
        code = country.alpha2_code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate ISO 3166-1 alpha-2 code: {code!r}')
        countries[code] = country
    return countries


class ISO3166CountryCollection(CountryCollection[ISO3166Country]):
    """
    Resolve current ISO country codes and unambiguous historical aliases.
    """

    @cached_property
    def _countries_by_numeric_code(self) -> dict[str, ISO3166Country]:
        return {country.numeric_code: country for country in self._countries.values()}

    def __getitem__(self, code: str) -> ISO3166Country:
        """
        Prefer current assignments before looking up historical replacements.
        """
        if len(code) == 3 and code.isdecimal():
            if country := self._countries_by_numeric_code.get(code):
                return country
        try:
            return super().__getitem__(code)
        except KeyError:
            return iso3166_3.lookup_country_alias(code, self._countries)


COUNTRIES = ISO3166CountryCollection(
    load_countries, alpha3_code=lambda country: country.alpha3_code
)
