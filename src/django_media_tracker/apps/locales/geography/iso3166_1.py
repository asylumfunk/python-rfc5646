"""
Represent countries and territories from the synced ISO 3166-1 snapshot.
"""

import json
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.common.codes import expand_alpha_range
from django_media_tracker.apps.locales.geography import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography import CountryCollection
from django_media_tracker.apps.locales.geography import iso3166_3

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.subtag.iana import RegionSubtag

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-1.json'
_USER_ASSIGNED_ALPHA2_RANGES = (
    'AA',
    'QM-QZ',
    'XA-XZ',
    'ZZ',
)


@dataclass(frozen=True, slots=True)
class ISO3166Country:
    """
    Store an ISO assignment and the accompanying details from the snapshot.
    """

    _alpha2_code: str
    _alpha3_code: str
    _numeric_code: str
    _short_name: str
    _short_name_lower_case: str
    _full_name: str | None = None
    _remarks: str | None = None
    _independent: str | None = None
    _territory_name: str | None = None
    _status: str | None = None
    _subdivision_categories: list[dict[str, object]] | None = None
    _subdivisions: list[dict[str, object]] | None = None
    _additional_information: list[dict[str, object]] | None = None
    _change_history: list[dict[str, object]] | None = None
    _short_name_fr: str | None = None
    _short_name_lower_case_fr: str | None = None
    _full_name_fr: str | None = None
    _remarks_fr: str | None = None

    @property
    def iana_region(self) -> 'RegionSubtag | None':
        """
        Resolve the IANA region subtag registered for this alpha-2 code.
        """
        from django_media_tracker.apps.locales.subtag import iana

        return iana.REGIONS.get(self.code)

    @property
    def code(self) -> str:
        """
        Return the ISO 3166-1 alpha-2 code.
        """
        return self._alpha2_code

    @property
    def name(self) -> str:
        """
        Return the record's display name.
        """
        return self._short_name_lower_case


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
        country = ISO3166Country(**{f'_{key}': value for key, value in record.items()})
        code = country.code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate ISO 3166-1 alpha-2 code: {code!r}')
        countries[code] = country
    return countries


def _load_user_assigned_codes() -> dict[str, ISO3166Country]:
    return {
        code: ISO3166Country(
            _alpha2_code=code,
            _alpha3_code='',
            _numeric_code='',
            _short_name='USER-ASSIGNED',
            _short_name_lower_case='User-assigned',
            _status='User-assigned',
        )
        for bounds in _USER_ASSIGNED_ALPHA2_RANGES
        for code in expand_alpha_range(bounds, width=2)
    }


USER_ASSIGNED = CountryCollection(_load_user_assigned_codes)


class ISO3166CountryCollection(CountryCollection[ISO3166Country]):
    """
    Resolve current countries, user-assigned alpha-2 codes, and historical aliases.
    """

    @cached_property
    def _countries_by_numeric_code(self) -> dict[str, ISO3166Country]:
        return {country._numeric_code: country for country in self._countries.values()}

    def __getitem__(self, code: str) -> ISO3166Country:
        """
        Resolve published assignments and replacements before using a placeholder.
        """
        if len(code) == 3 and code.isdecimal():
            if country := self._countries_by_numeric_code.get(code):
                return country
        try:
            return super().__getitem__(code)
        except KeyError:
            pass
        try:
            return iso3166_3.lookup_country_alias(code, self._countries)
        except KeyError:
            if country := USER_ASSIGNED.get(code):
                return country
            raise


COUNTRIES = ISO3166CountryCollection(
    load_countries, alpha3_code=lambda country: country._alpha3_code
)
