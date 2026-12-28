"""
Validate and render private-use subtags defined by private agreement.

The first `x` singleton introduces a sequence of one or more codes. It can
start the tag or follow the language and any other components, including
extensions. Every subsequent code belongs to private use, even another `x`.
See [RFC 5646 §2.2.7](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.7).

[`LanguageTag.private_use`][rfc5646.subtag.iana.LanguageTag.private_use]
exposes a [`PrivateUseCollection`][PrivateUseCollection] of immutable
[`PrivateUseSubtag`][PrivateUseSubtag] objects. Each code needs only a syntax
check. There are no IANA records, required prefixes or preferred values for
these codes. Their meaning depends on an agreement between the parties
exchanging the tag.

The registry also reserves ranges of language, script and region codes for
private use. In `qaa-Qaba-QM`, all three codes occupy their usual positions
and the private-use collection is empty. In `x-qaa-Qaba-QM`, all three are
private-use subtags. See
[RFC 5646 §4.6](https://www.rfc-editor.org/rfc/rfc5646#section-4.6).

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
    Keep the original spelling of one private-use code.

    Construction preserves malformed input for inspection. Use
    [`is_valid`][PrivateUseSubtag.is_valid] before rendering a candidate.

    Args:
        code: One code in any letter case, without separators.

    Attributes:
        code: Original spelling of the code.
        is_well_formed: Whether the code satisfies the ASCII syntax.
        is_valid: Whether the code can occur in a private-use sequence.

    Examples:
        >>> from rfc5646.subtag.private_use import PrivateUseSubtag
        >>> code = PrivateUseSubtag('Lab7')
        >>> code.code, code.is_valid, str(code)
        ('Lab7', True, 'lab7')
        >>> PrivateUseSubtag('x').is_valid
        True
        >>> PrivateUseSubtag('lab-7').is_valid
        False
        >>> PrivateUseSubtag('123456789').is_well_formed
        False
    """

    code: str

    @property
    def is_well_formed(self) -> bool:
        """
        Check the complete code before converting its case.

        Returns:
            True for one to eight ASCII letters or digits. Empty strings,
                separators and non-ASCII lookalikes fail this check.
        """
        return _CODE_PATTERN.fullmatch(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Check validity without consulting a registry.

        Returns:
            The same result as [`is_well_formed`][PrivateUseSubtag.is_well_formed].
        """
        return self.is_well_formed

    def __str__(self) -> str:
        """
        Render the code in lowercase.

        Returns:
            The lowercase code without a separator or introducing singleton.

        Raises:
            ValueError: The code is malformed.
        """
        if not self.is_valid:
            raise ValueError('Invalid private-use subtag.')
        return self.code.lower()


@dataclass(frozen=True, slots=True)
class PrivateUseCollection(Sequence[PrivateUseSubtag]):
    """
    Provide a read-only sequence of private-use subtags in input order.

    Iteration yields [`PrivateUseSubtag`][PrivateUseSubtag] objects. Positions
    count from zero after the introducing singleton. Repeated codes retain
    their positions even when they differ only in case. Rendering lowercases
    the codes and adds the singleton once for a nonempty collection.

    Attributes:
        _entries: Snapshot of the codes as immutable subtags, excluding the
            introducing singleton. An empty tuple represents absent private use.
        is_well_formed: Whether each entry satisfies the subtag syntax.
        is_valid: Whether all entries are valid, including repeated codes.

    Examples:
        >>> from rfc5646.subtag.private_use import PrivateUseCollection
        >>> codes = PrivateUseCollection(('Lab', 'x', 'LAB'))
        >>> len(codes), codes[-1].code
        (3, 'LAB')
        >>> [entry.code for entry in codes[:2]]
        ['Lab', 'x']
        >>> codes.is_valid, str(codes)
        (True, 'x-lab-x-lab')
        >>> empty = PrivateUseCollection(())
        >>> empty.is_valid, str(empty)
        (True, '')
        >>> PrivateUseCollection(('lab-7',)).is_valid
        False
    """

    _entries: tuple[PrivateUseSubtag, ...]

    def __init__(self, codes: Sequence[str]) -> None:
        """
        Snapshot the supplied codes without normalizing their spelling.

        Args:
            codes: One string per code in tag order, excluding the introducing
                singleton. Hyphens within a string make that entry malformed.
        """
        entries = tuple(PrivateUseSubtag(code) for code in codes)
        object.__setattr__(self, '_entries', entries)

    @classmethod
    def _from_sequence(cls, sequence: str) -> 'PrivateUseCollection':
        """
        Parse a complete private-use sequence without normalizing its codes.

        Args:
            sequence: Original text starting with the introducing singleton
                in either case, without a leading hyphen.

        Returns:
            All codes after the first singleton, including repeated singletons.
                A bare singleton produces an empty collection. The tag validator
                rejects that input.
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
            index: Zero-based position or slice. Negative positions count
                from the end.

        Returns:
            One subtag for an integer or a tuple of subtags for a slice.

        Raises:
            IndexError: The position is outside the collection.
            ValueError: The slice step is zero.
        """
        return self._entries[index]

    def __len__(self) -> int:
        """
        Count all private-use codes, including duplicates.

        Returns:
            The number of entries after the singleton, or zero when absent.
        """
        return len(self._entries)

    @property
    def is_well_formed(self) -> bool:
        """
        Check each code independently.

        Returns:
            True for an empty collection or when every entry passes
                [`is_well_formed`][PrivateUseSubtag.is_well_formed].
        """
        return all(entry.is_well_formed for entry in self._entries)

    @property
    def is_valid(self) -> bool:
        """
        Check the sequence without imposing registration or uniqueness rules.

        Returns:
            The same result as
                [`is_well_formed`][PrivateUseCollection.is_well_formed].
        """
        return self.is_well_formed

    def __str__(self) -> str:
        """
        Render the sequence in its original order.

        Returns:
            Lowercase codes joined by hyphens and prefixed with `x-`, or an
                empty string for an empty collection. No leading hyphen is added.

        Raises:
            ValueError: A private-use code is malformed.
        """
        if not self._entries:
            return ''
        return 'x-' + '-'.join(str(entry) for entry in self._entries)


def build_private_use_suffix(codes: Sequence[str]) -> str:
    """
    Assemble the private-use suffix before validating the complete tag.

    Keep the original spelling and separators here so that
    [`LanguageTag`][rfc5646.subtag.iana.LanguageTag] can retain malformed
    arguments for inspection. Rendering a collection would validate them
    immediately and lowercase valid codes.

    Args:
        codes: Original spellings in tag order, excluding the singleton.

    Returns:
        The suffix including the leading hyphen, or an empty string
            when no codes were supplied.
    """
    if codes:
        return '-x-' + '-'.join(codes)
    return ''
