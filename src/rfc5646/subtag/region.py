"""
Load IANA region subtags and resolve their exact geographic records.

Preferred values apply to canonical tags, while geographic lookup retains
the original code, including reserved and former country codes.

Attributes:
    REGION_SYNTAX: Lowercase region grammar from
        https://www.rfc-editor.org/rfc/rfc5646#section-2.2.4.
    _REGION_PATTERN: Case-insensitive ASCII matcher for individual codes.
    REGIONS: Lazy, case-insensitive collection of bundled region records.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag

if TYPE_CHECKING:
    from rfc5646.geography import iso3166_1
    from rfc5646.geography import iso3166_3
    from rfc5646.geography import unm49


REGION_SYNTAX = r'(?:[a-z]{2}|[0-9]{3})'
_REGION_PATTERN = re.compile(REGION_SYNTAX, re.ASCII | re.IGNORECASE)


def _resolve_iso_region(
    code: str,
) -> (
    iso3166_1.ISO3166Country
    | iso3166_1.ISO3166ReservedCode
    | iso3166_3.ISO3166FormerCountry
    | None
):
    """
    Look up an exact ISO 3166 code without following successors.

    Args:
        code: Uppercase alpha-2 code.

    Returns:
        The current country, reserved code or unique former country, in
            that order. Missing or ambiguous former codes return None.
    """
    from rfc5646.geography import iso3166_1
    from rfc5646.geography import iso3166_3

    country = iso3166_1.COUNTRIES.get_exact_alpha2(code)
    if country is not None:
        return country
    reserved = iso3166_1.RESERVED_CODES.get(code)
    if reserved is not None and reserved.code.upper() == code:
        return reserved
    former = [
        record for record in iso3166_3.COUNTRIES.values() if record._alpha_2 == code
    ]
    return former[0] if len(former) == 1 else None


def _resolve_unm49_country(code: str) -> unm49.UNM49Country | None:
    """
    Look up a country or area after checking region syntax.

    Args:
        code: Two ASCII letters in either case or three ASCII digits.

    Returns:
        The matching UN M49 country or area, or `None` if absent.
    """
    from rfc5646.geography import unm49

    return unm49.COUNTRIES.get(code)


def _resolve_unm49_geography(
    code: str,
) -> (
    unm49.Planet
    | unm49.Region
    | unm49.SubRegion
    | unm49.IntermediateRegion
    | unm49.GeographicGrouping
    | None
):
    """
    Look up a geographic entry across UN M49 collections.

    Args:
        code: Three ASCII digits including any leading zeros.

    Returns:
        The first matching geographic entry or None for an unknown code.
    """
    from rfc5646.geography import unm49

    return (
        unm49.PLANETS.get(code)
        or unm49.REGIONS.get(code)
        or unm49.SUBREGIONS.get(code)
        or unm49.INTERMEDIATE_REGIONS.get(code)
        or unm49.GROUPINGS.get(code)
    )


class RegionSubtag(_Subtag):
    """
    Represent an IANA region or a candidate code supplied by a caller.

    Syntax can be checked without loading the registry. Registration and
    canonicalization use the bundled records, even for direct construction.

    Attributes:
        code: Original region identifier, also available as `subtag`.
        is_well_formed: Whether the code matches the ASCII region grammar.
        is_valid: Whether the code is well formed and registered.
        canonical_code: Uppercase code after preferred-value substitution.
        reference: Geographic record for the original code.

    Examples:
        >>> from rfc5646.subtag.region import REGIONS
        >>> record = REGIONS['bu']
        >>> record.code, str(record)
        ('BU', 'MM')
    """

    __slots__ = ()
    type = 'region'

    @classmethod
    def _from_code(cls, code: str) -> RegionSubtag:
        """
        Resolve a tag component without following preferred values.

        Args:
            code: Original spelling of the supplied region, including invalid input.

        Returns:
            The shared record or a candidate without registry metadata.
                Malformed codes never require a registry lookup.
        """
        if _REGION_PATTERN.fullmatch(code):
            entry = REGIONS.get(code)
            if entry is not None:
                return entry
        return cls(code, (), None)

    @property
    def is_well_formed(self) -> bool:
        """
        Check region syntax without consulting the registry.

        Returns:
            True for two ASCII letters in either case or three ASCII digits.
        """
        return _REGION_PATTERN.fullmatch(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Check syntax and registration independently of geographic resolution.

        Returns:
            True for registered codes, including deprecated and private-use codes.
        """
        return self.is_well_formed and self.code in REGIONS

    @property
    def canonical_code(self) -> str:
        """
        Resolve the preferred region using the bundled registry.

        Returns:
            The final code in uppercase, preserving numeric leading zeros.

        Raises:
            ValueError: The chain of preferred values contains a cycle.
        """
        return preferred_region_code(self.code).upper()

    def __str__(self) -> str:
        """
        Render a valid region in canonical form.

        Returns:
            The canonical region code.

        Raises:
            ValueError: The region is invalid or preferred values form a cycle.
        """
        if not self.is_valid:
            raise ValueError(f"Invalid region subtag '{self.code}'.")
        return self.canonical_code

    @property
    def reference(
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
        Resolve the original code without following preferred values.

        Geographic lookup requires well-formed syntax but does not require
        IANA registration.

        Returns:
            The current, reserved or unique former ISO alpha-2 record, in
                that order. Numeric codes prefer UN M49 geography over countries.

        Raises:
            ValueError: The code is malformed or has no unambiguous match.
        """
        code = self.code
        if not self.is_well_formed:
            target = None
        elif len(code) == 2:
            target = _resolve_iso_region(code.upper())
        else:
            target = _resolve_unm49_geography(code) or _resolve_unm49_country(code)
        if target is None:
            raise ValueError(f'No ISO 3166 or UN M49 region record for {self.code}.')
        return target

    @property
    def iso_country(self) -> 'iso3166_1.ISO3166Country | None':
        """
        Resolve an alpha-2 subtag through the ISO 3166-1 country collection.

        Returns:
            The matching country or its successor, or `None` for a malformed,
                numeric or unresolved code.
        """
        if len(self.code) != 2 or not self.is_well_formed:
            return None

        from rfc5646.geography import iso3166_1

        return iso3166_1.COUNTRIES.get(self.code)

    @property
    def unm49_country(self) -> unm49.UNM49Country | None:
        """
        Resolve an exact alpha-2 or M49 code to a UN country or area.

        Returns:
            The matching country or area, or `None` for a malformed or
                unresolved code.
        """
        if not self.is_well_formed:
            return None
        return _resolve_unm49_country(self.code)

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

        Returns:
            The matching entry or `None` for a malformed, alphabetic or
                unresolved code.
        """
        if len(self.code) != 3 or not self.is_well_formed:
            return None
        return _resolve_unm49_geography(self.code)


def _validate_region(entry: RegionSubtag) -> None:
    """
    Check that a bundled region subtag resolves to a geographic record.

    Args:
        entry: Region record from the IANA snapshot.

    Raises:
        ValueError: If resolution fails, including the source path and code.
    """
    try:
        entry.reference
    except ValueError as error:
        raise ValueError(f'{BUNDLED_REGISTRY_PATH}: {error}') from error


REGIONS = RegistryCollection(
    _load_bundled_registry,
    RegionSubtag,
    validate=_validate_region,
)


def preferred_region_code(code: str) -> str:
    """
    Follow the bundled registry's preferred values for a region.

    Args:
        code: Region identifier in any letter case.

    Returns:
        The final replacement or the original spelling if none applies.

    Raises:
        ValueError: The preferred values form a cycle.
    """
    return _preferred_code(code, REGIONS)
