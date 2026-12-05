"""
Combine country records from the synced ISO 3166-1 and UN M49 snapshots.
"""

from collections.abc import Callable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import fields
from functools import cached_property
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.geography import iso3166_1
from django_media_tracker.apps.locales.geography import iso3166_3
from django_media_tracker.apps.locales.geography import unm49
from django_media_tracker.apps.locales.geography.common import CountryCollection

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.geography.iso3166_2 import ISO3166Subdivision

ISO_FIELDS = frozenset(field.name for field in fields(iso3166_1.ISO3166Country))
UN_FIELDS = frozenset(field.name for field in fields(unm49.UNM49Country))


@dataclass(frozen=True, slots=True)
class Country:
    """
    Proxy the fields of a country's ISO and UN records.
    """

    _code: str
    _iso3166_1: iso3166_1.ISO3166Country | None
    _unm49: unm49.UNM49Country | None

    @property
    def name(self) -> str | None:
        """
        Prefer the ISO short name and fall back to the UN country or area name.
        """
        if self._iso3166_1 is not None:
            return self._iso3166_1.name
        return self._unm49.name if self._unm49 is not None else None

    @property
    def planet(self) -> unm49.Planet | None:
        """
        Return the planet from the UN M49 record, if present.
        """
        return self._unm49.planet if self._unm49 is not None else None

    @property
    def region(self) -> unm49.Region | None:
        """
        Return the region from the UN M49 record, if present.
        """
        return self._unm49.region if self._unm49 is not None else None

    @property
    def subregion(self) -> unm49.SubRegion | None:
        """
        Return the subregion from the UN M49 record, if present.
        """
        return self._unm49.subregion if self._unm49 is not None else None

    @property
    def intermediate_region(self) -> unm49.IntermediateRegion | None:
        """
        Return the intermediate region from the UN M49 record, if present.
        """
        return self._unm49.intermediate_region if self._unm49 is not None else None

    @property
    def parent(
        self,
    ) -> unm49.IntermediateRegion | unm49.SubRegion | unm49.Region | unm49.Planet:
        """
        Resolve the UN M49 geographic parent or the unclassified root.
        """
        if self._unm49 is not None:
            return self._unm49.parent
        return unm49.PLANETS['']

    def __getitem__(self, code: str) -> 'ISO3166Subdivision':
        """
        Look up a child subdivision by its suffix or full code.
        """
        return self.children[code]

    @property
    def children(self) -> 'CountryCollection[ISO3166Subdivision]':
        """
        Index immediate subdivisions by suffix and accept full codes on lookup.
        """
        return CountryCollection(
            self._load_children,
            code_prefix=f'{self.code}-',
        )

    def _load_children(self) -> 'dict[str, ISO3166Subdivision]':
        from django_media_tracker.apps.locales.geography.iso3166_2 import SUBDIVISIONS

        prefix = f'{self.code.upper()}-'
        return {
            code.removeprefix(prefix): subdivision
            for code, subdivision in SUBDIVISIONS.items()
            if code.startswith(prefix) and subdivision._subdivision_parent is None
        }

    def __getattr__(self, name: str) -> object:
        """
        Delegate known fields and return None when their source has no record.
        """
        if name in ISO_FIELDS:
            return getattr(self._iso3166_1, name, None)
        if name in UN_FIELDS:
            return getattr(self._unm49, name, None)
        raise AttributeError(name)

    @property
    def code(self) -> str:
        """
        Return the combined collection key.
        """
        return self._code


def _combine_countries(
    iso_countries: Mapping[str, iso3166_1.ISO3166Country] = iso3166_1.COUNTRIES,
    un_countries: Mapping[str, unm49.UNM49Country] = unm49.COUNTRIES,
) -> dict[str, Country]:
    """
    Match countries by alpha-2 code and retain entries unique to either source.
    """
    iso_by_code = dict(iso_countries.items())
    return {
        code: Country(code, iso_by_code.get(code), un_countries.get(code))
        for code in sorted(iso_by_code.keys() | un_countries.keys())
    }


def _alpha3_code(country: Country) -> str | None:
    if country._iso3166_1 is not None and country._iso3166_1._alpha3_code:
        return country._iso3166_1._alpha3_code
    return country._unm49._iso_alpha3_code if country._unm49 is not None else None


class MetaCountryCollection(CountryCollection[Country]):
    """
    Index combined country records by their primary keys and alternate ISO codes.
    """

    def __init__(
        self,
        load: Callable[[], Mapping[str, Country]],
        *,
        code_prefix: str = '',
        historical_aliases: bool = True,
    ) -> None:
        """
        Load combined records and use their ISO or UN alpha-3 codes as aliases.
        """
        super().__init__(load, code_prefix=code_prefix, alpha3_code=_alpha3_code)
        self._historical_aliases = historical_aliases

    @cached_property
    def _countries_by_numeric_code(self) -> dict[str, Country]:
        return {
            country._iso3166_1._numeric_code: country
            for country in self._countries.values()
            if country._iso3166_1 is not None
        }

    def __getitem__(self, code: str) -> Country:
        """
        Resolve primary keys first, including numeric keys for UN-only areas.
        """
        if len(code) == 3 and code.isdecimal() and code not in self._countries:
            if country := self._countries_by_numeric_code.get(code):
                return country
        try:
            return super().__getitem__(code)
        except KeyError:
            if not self._historical_aliases:
                raise
            return iso3166_3.lookup_country_alias(code, self._countries)


COUNTRIES = MetaCountryCollection(_combine_countries)
