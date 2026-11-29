"""
Represent countries and areas from the synced UN M49 overview.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.data.countries.meta import Country
    from django_media_tracker.apps.locales.data.countries.meta import (
        MetaCountryCollection,
    )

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


@dataclass(frozen=True, slots=True)
class Planet:
    """
    Represent an M49 global area.
    """

    code: str
    name: str

    def __getitem__(self, code: str) -> 'Region':
        """
        Look up a child region by M49 code.
        """
        return self.children[code]

    @property
    def children(self) -> CountryCollection['Region']:
        """
        Return regions in this global area, keyed by M49 code.
        """
        return CountryCollection(
            lambda: {
                region.code: region
                for region in REGIONS.values()
                if region.global_code == self.code
            },
        )


@dataclass(frozen=True, slots=True)
class Region:
    """
    Represent an M49 region within a global area.
    """

    code: str
    name: str
    global_code: str

    def __getitem__(self, code: str) -> 'SubRegion':
        """
        Look up a child subregion by M49 code.
        """
        return self.children[code]

    @property
    def parent(self) -> Planet:
        """
        Resolve the containing global area.
        """
        return PLANETS[self.global_code]

    @property
    def children(self) -> CountryCollection['SubRegion']:
        """
        Return subregions in this region, keyed by M49 code.
        """
        return CountryCollection(
            lambda: {
                subregion.code: subregion
                for subregion in SUBREGIONS.values()
                if subregion.region_code == self.code
            },
        )


@dataclass(frozen=True, slots=True)
class SubRegion:
    """
    Represent an M49 subregion within a region.
    """

    code: str
    name: str
    region_code: str

    def __getitem__(self, code: str) -> 'IntermediateRegion':
        """
        Look up a child intermediate region by M49 code.
        """
        return self.children[code]

    @property
    def parent(self) -> Region:
        """
        Resolve the containing region.
        """
        return REGIONS[self.region_code]

    @property
    def children(self) -> CountryCollection['IntermediateRegion']:
        """
        Return intermediate regions in this subregion, keyed by M49 code.
        """
        return CountryCollection(
            lambda: {
                region.code: region
                for region in INTERMEDIATE_REGIONS.values()
                if region.subregion_code == self.code
            },
        )


@dataclass(frozen=True, slots=True)
class IntermediateRegion:
    """
    Represent an M49 intermediate region within a subregion.
    """

    code: str
    name: str
    subregion_code: str

    def __getitem__(self, code: str) -> 'Country':
        """
        Look up a child country by its primary key or ISO numeric code.
        """
        return self.children[code]

    @property
    def parent(self) -> SubRegion:
        """
        Resolve the containing subregion.
        """
        return SUBREGIONS[self.subregion_code]

    @property
    def children(self) -> 'MetaCountryCollection':
        """
        Return combined country records assigned to this intermediate region.
        """
        from django_media_tracker.apps.locales.data.countries import meta

        return meta.MetaCountryCollection(
            lambda: {
                country.code: country
                for country in meta.COUNTRIES.values()
                if country.intermediate_region_code == self.code
            },
        )


PLANETS = CountryCollection(
    lambda: {
        country.global_code: Planet(country.global_code, country.global_name)
        for country in COUNTRIES.values()
        if country.global_code
    },
)
REGIONS = CountryCollection(
    lambda: {
        country.region_code: Region(
            country.region_code, country.region_name, country.global_code
        )
        for country in COUNTRIES.values()
        if country.region_code
    },
)
SUBREGIONS = CountryCollection(
    lambda: {
        country.subregion_code: SubRegion(
            country.subregion_code, country.subregion_name, country.region_code
        )
        for country in COUNTRIES.values()
        if country.subregion_code
    },
)
INTERMEDIATE_REGIONS = CountryCollection(
    lambda: {
        country.intermediate_region_code: IntermediateRegion(
            country.intermediate_region_code,
            country.intermediate_region_name,
            country.subregion_code,
        )
        for country in COUNTRIES.values()
        if country.intermediate_region_code
    },
)
