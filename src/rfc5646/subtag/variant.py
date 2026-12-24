"""
Validate and render RFC 5646 variant subtags.
"""

import re
from collections.abc import Iterator
from collections.abc import Mapping
from collections.abc import Sequence

from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag

VARIANT_SYNTAX = r'(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3})'
_VARIANT_PATTERN = re.compile(VARIANT_SYNTAX)


def _is_variant_code(code: str) -> bool:
    return code.isascii() and _VARIANT_PATTERN.fullmatch(code.lower()) is not None


def are_variant_codes_well_formed(codes: Sequence[str]) -> bool:
    """
    Check variant syntax and case-insensitive uniqueness without registry lookups.
    """
    return all(_is_variant_code(code) for code in codes) and len(codes) == len(
        {code.lower() for code in codes}
    )


class VariantSubtag(_Subtag):
    """
    Represent a variant subtag.
    """

    __slots__ = ()
    type = 'variant'

    @property
    def is_well_formed(self) -> bool:
        """
        Check the syntax of the variant code.
        """
        return _is_variant_code(self.code)

    @property
    def is_valid(self) -> bool:
        """
        Check syntax and IANA registration.
        """
        return self.is_well_formed and self.code in VARIANTS

    def matches_prefix(self, preceding: list[str]) -> bool:
        """
        Check the registry prefixes against the preceding lowercase subtags.
        """
        return (
            not self.prefixes
            or bool(preceding)
            and any(_matches_prefix(preceding, prefix) for prefix in self.prefixes)
        )

    @property
    def canonical_code(self) -> str:
        """
        Return the lowercase code after resolving IANA Preferred-Value records.
        """
        return _preferred_code(self.code, VARIANTS).lower()


VARIANTS = RegistryCollection(_load_bundled_registry, VariantSubtag)


def _matches_prefix(before: list[str], prefix: str) -> bool:
    wanted = prefix.lower().split('-')
    if wanted[0] != before[0]:
        return False
    remaining = iter(before[1:])
    return all(part in remaining for part in wanted[1:])


class VariantCollection(Mapping[str, VariantSubtag]):
    """
    Index the variants of a language tag in their original order.
    """

    def __init__(self, codes: tuple[str, ...], prefix: tuple[str, ...]) -> None:
        """
        Keep the original sequence for validation and index its first occurrences.

        Lowercase only ASCII prefix subtags to avoid folding Unicode lookalikes.
        """
        self._codes = codes
        self._prefix = tuple(
            part.lower() if part.isascii() else part for part in prefix
        )
        entries: dict[str, VariantSubtag] = {}
        for code in codes:
            if not code.isascii():
                continue
            key = code.lower()
            if key not in entries:
                record = VARIANTS.get(key)
                entries[key] = record or VariantSubtag(code, (), None)
        self._entries = entries

    def __getitem__(self, code: str) -> VariantSubtag:
        if not isinstance(code, str) or not code.isascii():
            raise KeyError(code)
        return self._entries[code.lower()]

    def __iter__(self) -> Iterator[str]:
        return iter(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    @property
    def is_well_formed(self) -> bool:
        """
        Check syntax and case-insensitive uniqueness.
        """
        return are_variant_codes_well_formed(self._codes)

    @property
    def is_valid(self) -> bool:
        """
        Check syntax, registration, prefix compatibility, and canonical uniqueness.
        """
        if not self.is_well_formed:
            return False
        preceding = list(self._prefix)
        canonical_codes: set[str] = set()
        for code, entry in self._entries.items():
            if not entry.is_valid or not entry.matches_prefix(preceding):
                return False
            canonical_codes.add(entry.canonical_code)
            preceding.append(code)
        return len(canonical_codes) == len(self._entries)

    def __str__(self) -> str:
        """
        Render the canonical variant sequence without a leading hyphen.
        """
        if not self.is_valid:
            raise ValueError('Invalid language tag variants.')
        return '-'.join(entry.canonical_code for entry in self._entries.values())
