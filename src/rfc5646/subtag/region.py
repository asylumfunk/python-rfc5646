"""
Validate, render and look up RFC 5646 region subtags.

A region identifies a country, territory or wider area associated with
language use. For example, `es-419` identifies Spanish as used in Latin
America and the Caribbean. A tag can have one region after its language,
extended language and script, before any variants, extensions or private
use. See [RFC 5646 §2.2.4](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.4).

Use [`LanguageTag.region`][rfc5646.subtag.iana.LanguageTag.region] to inspect
a tag or look up a code directly in `REGIONS`. Both return the same
[`RegionSubtag`][RegionSubtag] for a registered code. The read-only
[`RegistryCollection`][rfc5646.subtag._registry.RegistryCollection] builds
its index on first access and checks that every bundled region has a
geographic reference. `iana.REGIONS` and all instances of
[`IanaSubtagRegistry`][rfc5646.subtag.iana.IanaSubtagRegistry] share that index.

Three questions matter when interpreting a code.

* Does it have the right form? [`is_well_formed`][RegionSubtag.is_well_formed]
  checks for two ASCII letters or three ASCII digits.
* Can it appear as a region in a language tag?
  [`is_valid`][RegionSubtag.is_valid] also checks IANA registration. See
  [RFC 5646 §2.2.9](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9).
* What place does it identify? [`reference`][RegionSubtag.reference] looks
  up the original code in ISO 3166 or UN M49. Some geographic codes have
  no IANA registration.

For [canonical rendering](https://www.rfc-editor.org/rfc/rfc5646#section-4.5),
`str(record)` follows IANA preferred values. This leaves the original
identifier and geographic reference available for historical lookups.

Attributes:
    REGION_SYNTAX: Regular expression fragment for a lowercase region code.
    _REGION_PATTERN: Case-insensitive ASCII matcher for individual codes.
    REGIONS: Case-insensitive mapping of ASCII identifiers to bundled records.
        Iteration yields registry spellings. Private-use ranges expand to
        individual codes. Indexing an unknown code raises `KeyError`.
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
            that order. Missing or ambiguous former codes return `None`.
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
    if len(former) == 1:
        return former[0]
    return None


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
        The first match among planets, regions, subregions, intermediate
            regions and geographic groupings, or `None` if absent.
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
    Represent an immutable IANA region record or a candidate region code.

    Use `REGIONS` for the metadata of a registered code. Direct construction
    preserves the supplied spelling and metadata. Registration and preferred
    values still come from the bundled registry. As with other
    [`RegistryEntry`][rfc5646.subtag._registry.RegistryEntry] records, missing
    repeated fields are empty tuples and absent optional values are `None`.

    Attributes:
        type: Registry record type, always `'region'`.
        code: Registry spelling for a shared record or the supplied code
            for a directly constructed record.
        subtag: Alias for `code`.
        descriptions: Names or descriptions in registry order.
        added: Registration date, if known.
        deprecated: Deprecation date, if any. A deprecated code remains valid.
        preferred_value: Immediate replacement, if specified. A deprecated
            code can have no preferred value.
        prefixes: Recommended prefixes, empty for region records.
        suppress_script: Default script for a language, unused for regions.
        macrolanguage: Enclosing macrolanguage, unused for regions.
        scope: Language classification, unused for regions.
        comments: Additional registry notes in source order.
        is_well_formed: Whether the code matches the ASCII region grammar.
        is_valid: Whether the code is well formed and registered.
        canonical_code: Uppercase code after preferred-value substitution.
        reference: Geographic record for the original code.
        iso_country: ISO country, possibly a successor, or `None`.
        unm49_country: UN country or area matching this code, or `None`.
        unm49_geography: UN geographic entry for a numeric code, or `None`.

    Examples:
        >>> from rfc5646.subtag.region import REGIONS
        >>> from rfc5646.subtag.region import RegionSubtag
        >>> record = REGIONS['bu']
        >>> record is REGIONS['BU']
        True
        >>> record.code, record.preferred_value, str(record)
        ('BU', 'MM', 'MM')
        >>> record.reference.code, record.iso_country.code
        ('BU', 'MM')

        Andorra's numeric code resolves to a country even though IANA
        registers the two-letter code `AD` for use in language tags.

        >>> candidate = RegionSubtag('020', (), None)
        >>> candidate.is_well_formed, candidate.is_valid
        (True, False)
        >>> candidate.reference is REGIONS['AD'].unm49_country
        True
        >>> str(candidate)
        Traceback (most recent call last):
            ...
        ValueError: Invalid region subtag '020'.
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

        Examples:
            >>> from rfc5646.subtag.region import RegionSubtag
            >>> RegionSubtag('uS', (), None).is_well_formed
            True
            >>> RegionSubtag('００１', (), None).is_well_formed
            False
        """
        return _REGION_PATTERN.fullmatch(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Check syntax and registration independently of geographic resolution.

        Registered private-use regions include `AA`, `QM` through `QZ`, `XA`
        through `XZ` and `ZZ`. In `en-QM`, `QM` is a region. In `en-x-qm`,
        `qm` belongs to a [private-use sequence](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.7).

        Returns:
            True for registered codes, including deprecated and private-use codes.
        """
        return self.is_well_formed and self.code in REGIONS

    @property
    def canonical_code(self) -> str:
        """
        Resolve the preferred region using the bundled registry.

        This property applies [`preferred_region_code`][preferred_region_code]
        and uppercases the result without checking registration. Use
        [`str(record)`][RegionSubtag.__str__] to require a valid region.

        Returns:
            The final code in uppercase, preserving numeric leading zeros.

        Raises:
            ValueError: The chain of preferred values contains a cycle.

        Examples:
            >>> from rfc5646.subtag.region import REGIONS
            >>> REGIONS['001'].canonical_code
            '001'
            >>> REGIONS['SU'].deprecated is not None
            True
            >>> REGIONS['SU'].preferred_value is None
            True
            >>> REGIONS['SU'].canonical_code
            'SU'
        """
        return preferred_region_code(self.code).upper()

    def __str__(self) -> str:
        """
        Render a valid region in canonical form.

        A tag's `canonicalize=False` setting applies only to the tag.
        Rendering its region separately always follows preferred values.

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
        IANA registration. Use [`iso_country`][RegionSubtag.iso_country] to
        follow a country code to its successor when one can be identified.

        Returns:
            For two letters, the current or user-assigned ISO 3166-1 country,
                a reserved code or a unique ISO 3166-3 former country, in
                that order. For three digits, the UN M49 geographic entry
                takes precedence over a country or area.

        Raises:
            ValueError: The code is malformed or has no unambiguous match.

        Examples:
            >>> from rfc5646.subtag.region import REGIONS
            >>> REGIONS['DD'].reference.code
            'DDDE'
            >>> REGIONS['419'].reference.name
            'Latin America and the Caribbean'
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

        The country collection resolves aliases and historical codes. For
        an exact reserved or former record, use [`reference`][RegionSubtag.reference].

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

        The returned record uses a three-digit code even when the lookup
        starts with two letters.

        Returns:
            The matching country or area, or `None` for a malformed or
                unresolved code.

        Examples:
            >>> from rfc5646.subtag.region import REGIONS
            >>> REGIONS['AD'].unm49_country.code
            '020'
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

        Search planets, regions, subregions, intermediate regions and
        geographic groupings in that order. For a country or area, use
        [`unm49_country`][RegionSubtag.unm49_country].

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

    The [Preferred-Value field](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.7)
    points to the next code in a replacement chain. Lookup ignores ASCII
    letter case. Use [`canonical_code`][RegionSubtag.canonical_code] to
    apply conventional casing as well.

    Args:
        code: Region identifier in any letter case.

    Returns:
        The final replacement in registry spelling, or the input unchanged
            if it is unknown or has no preferred value.

    Raises:
        ValueError: The preferred values form a cycle.

    Examples:
        >>> from rfc5646.subtag.region import preferred_region_code
        >>> preferred_region_code('bU')
        'MM'
        >>> preferred_region_code('uS')
        'uS'
    """
    return _preferred_code(code, REGIONS)
