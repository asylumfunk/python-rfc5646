"""
Resolve IANA region subtags against ISO 3166 and UN M49 records.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import _Subtag

if TYPE_CHECKING:
    from rfc5646.geography import iso3166_1
    from rfc5646.geography import iso3166_3
    from rfc5646.geography import unm49


class RegionSubtag(_Subtag):
    """
    Represent a region subtag.
    """

    __slots__ = ()
    type = 'region'

    @property
    def region(
        self,
    ) -> (
        iso3166_1.ISO3166Country
        | iso3166_1.ISO3166ReservedCode
        | iso3166_3.ISO3166FormerCountry
        | unm49.Planet
        | unm49.Region
        | unm49.SubRegion
        | unm49.IntermediateRegion
        | unm49.GeographicGrouping
        | unm49.UNM49Country
    ):
        """
        Return the exact ISO alpha-2 or UN M49 numeric target.
        """
        from rfc5646.geography import iso3166_1
        from rfc5646.geography import iso3166_3

        if len(self.code) == 2 and self.code.isascii() and self.code.isalpha():
            code = self.code.upper()
            country = iso3166_1.COUNTRIES.get_exact_alpha2(code)
            if country is not None:
                return country
            reserved = iso3166_1.RESERVED_CODES.get(code)
            if reserved is not None and reserved.code.upper() == code:
                return reserved
            former = [
                record
                for record in iso3166_3.COUNTRIES.values()
                if record._alpha_2 == code
            ]
            if len(former) == 1:
                return former[0]
        elif target := self.unm49_geography or (
            self.unm49_country if len(self.code) == 3 else None
        ):
            return target
        raise ValueError(f'No ISO 3166 or UN M49 region record for {self.code}.')

    @property
    def iso_country(self) -> 'iso3166_1.ISO3166Country | None':
        """
        Resolve an alpha-2 subtag through the ISO 3166-1 country collection.
        """
        from rfc5646.geography import iso3166_1

        if len(self.subtag) == 2 and self.subtag.isalpha():
            return iso3166_1.COUNTRIES.get(self.subtag)
        return None

    @property
    def unm49_country(self) -> unm49.UNM49Country | None:
        """
        Resolve an exact alpha-2 or M49 code to a UN country or area.
        """
        from rfc5646.geography import unm49

        if (len(self.subtag) == 2 and self.subtag.isalpha()) or (
            len(self.subtag) == 3 and self.subtag.isascii() and self.subtag.isdecimal()
        ):
            return unm49.COUNTRIES.get(self.subtag)
        return None

    @property
    def unm49_geography(
        self,
    ) -> (
        unm49.Planet
        | unm49.Region
        | unm49.SubRegion
        | unm49.IntermediateRegion
        | unm49.GeographicGrouping
        | None
    ):
        """
        Resolve a three-digit subtag to an exact UN M49 geographic entry.
        """
        from rfc5646.geography import unm49

        if len(self.subtag) == 3 and self.subtag.isascii() and self.subtag.isdecimal():
            return (
                unm49.PLANETS.get(self.subtag)
                or unm49.REGIONS.get(self.subtag)
                or unm49.SUBREGIONS.get(self.subtag)
                or unm49.INTERMEDIATE_REGIONS.get(self.subtag)
                or unm49.GROUPINGS.get(self.subtag)
            )
        return None


def _validate_region(entry: RegionSubtag) -> None:
    """
    Check that a bundled region subtag resolves to a geographic record.

    Args:
        entry: Region record from the IANA snapshot.

    Raises:
        ValueError: If resolution fails, including the source path and code.
    """
    try:
        entry.region
    except ValueError as error:
        raise ValueError(f'{BUNDLED_REGISTRY_PATH}: {error}') from error
