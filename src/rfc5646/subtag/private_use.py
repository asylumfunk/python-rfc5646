"""
Handle private use in complete language tags and explicit components.

Private-use codes have no registry requirements. See
[RFC 5646, Section 2.2.7](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.7).

Attributes:
    _CODE_SYNTAX: Lowercase pattern for one private-use code.
    _CODE_PATTERN: Case-insensitive ASCII matcher for an original code.
    PRIVATE_USE_SYNTAX: Lowercase sequence pattern including the singleton.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import overload

_CODE_SYNTAX = r'[a-z0-9]{1,8}'
_CODE_PATTERN = re.compile(_CODE_SYNTAX, re.ASCII | re.IGNORECASE)
PRIVATE_USE_SYNTAX = rf'x(?:-{_CODE_SYNTAX})+'


@dataclass(frozen=True, slots=True)
class PrivateUseSubtag:
    """
    Retain one private-use code, including malformed input for inspection.

    Attributes:
        code: Original spelling of the code.
    """

    code: str

    @property
    def is_well_formed(self) -> bool:
        """
        Check for one to eight ASCII letters or digits.
        """
        return _CODE_PATTERN.fullmatch(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Return whether the code is well formed without consulting a registry.
        """
        return self.is_well_formed

    def __str__(self) -> str:
        """
        Render the code in lowercase.

        Raises:
            ValueError: The code is malformed.
        """
        if not self.is_valid:
            raise ValueError('Invalid private-use subtag.')
        return self.code.lower()


@dataclass(frozen=True, slots=True)
class PrivateUseCollection(Sequence[PrivateUseSubtag]):
    """
    Keep private-use subtags in input order, including repeated codes.

    Attributes:
        _entries: Immutable subtags excluding the introducing singleton.
    """

    _entries: tuple[PrivateUseSubtag, ...]

    def __init__(self, codes: Sequence[str]) -> None:
        """
        Snapshot the supplied codes without normalizing their spelling.

        Args:
            codes: Individual codes in tag order, excluding the singleton.
        """
        entries = tuple(PrivateUseSubtag(code) for code in codes)
        object.__setattr__(self, '_entries', entries)

    @classmethod
    def _from_sequence(cls, sequence: str) -> 'PrivateUseCollection':
        """
        Parse a complete private-use sequence without normalizing its codes.

        Args:
            sequence: Original text starting with the introducing singleton.

        Returns:
            All codes after the first singleton, including repeated singletons.
        """
        return cls(sequence.split('-')[1:])

    @overload
    def __getitem__(self, index: int) -> PrivateUseSubtag: ...

    @overload
    def __getitem__(self, index: slice) -> tuple[PrivateUseSubtag, ...]: ...

    def __getitem__(
        self, index: int | slice
    ) -> PrivateUseSubtag | tuple[PrivateUseSubtag, ...]:
        """
        Return one subtag or an immutable slice in the requested order.

        Args:
            index: Position or slice relative to the first private-use code.

        Raises:
            IndexError: The position is outside the collection.
        """
        return self._entries[index]

    def __len__(self) -> int:
        """
        Count all private-use codes, including duplicates.
        """
        return len(self._entries)

    @property
    def is_well_formed(self) -> bool:
        """
        Check every code, accepting an empty collection as absent private use.
        """
        return all(entry.is_well_formed for entry in self._entries)

    @property
    def is_valid(self) -> bool:
        """
        Return whether all codes are well formed.
        """
        return self.is_well_formed

    def __str__(self) -> str:
        """
        Render the lowercase sequence with its singleton, or an empty string.

        Raises:
            ValueError: A private-use code is malformed.
        """
        if not self._entries:
            return ''
        return 'x-' + '-'.join(str(entry) for entry in self._entries)


def build_private_use_suffix(codes: Sequence[str]) -> str:
    """
    Assemble the private-use suffix before validating the complete tag.

    Args:
        codes: Original spellings in tag order, excluding the singleton.

    Returns:
        The suffix including the leading hyphen, or an empty string
            when no codes were supplied.
    """
    return '-x-' + '-'.join(codes) if codes else ''
