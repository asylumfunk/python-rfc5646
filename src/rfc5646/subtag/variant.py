"""
Validate and render RFC 5646 variant subtags.

Variants identify distinctions such as dialects, spelling reforms and
transliteration systems. They follow the language and any extended language,
script and region subtags, before extensions and private use. A variant has
five to eight ASCII letters or digits, or four with a digit first. See
[RFC 5646 §2.2.5](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.5).

A well-formed sequence uses this syntax without repeating a code in any
letter case. Registration is a separate check (see
[§2.2.9](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9)).
Look up a code in `VARIANTS` to get its [`VariantSubtag`][VariantSubtag]
record. A registered variant can still be out of place in a particular tag.

[`LanguageTag.variants`][rfc5646.subtag.iana.LanguageTag.variants] exposes a
[`VariantCollection`][VariantCollection] that checks each record against the
subtags before it. The library enforces the registry's recommended
[prefixes](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.8) and rejects
codes that become duplicates after
[canonicalization](https://www.rfc-editor.org/rfc/rfc5646#section-4.5).
Rendering follows preferred values without changing the lookup keys.

Attributes:
    VARIANT_SYNTAX: Regular expression fragment for one lowercase variant.
    _VARIANT_PATTERN: Compiled expression for matching a complete variant code.
    VARIANTS: Read-only, case-insensitive mapping of ASCII codes to variant
        records, loaded from the bundled IANA registry on first access.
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
    """
    Check a single variant without consulting the registry.

    Args:
        code: One subtag in any letter case, without a separator.

    Returns:
        True if the input is ASCII and its lowercase form matches the syntax.
    """
    return code.isascii() and _VARIANT_PATTERN.fullmatch(code.lower()) is not None


def are_variant_codes_well_formed(codes: Sequence[str]) -> bool:
    """
    Check variant syntax and case-insensitive uniqueness without registry lookups.

    Args:
        codes: Individual variant subtags in tag order, in any letter case.

    Returns:
        True for an empty sequence or for syntactically correct ASCII codes
            that are distinct after lowercasing.
    """
    return all(_is_variant_code(code) for code in codes) and len(codes) == len(
        {code.lower() for code in codes}
    )


class VariantSubtag(_Subtag):
    """
    Represent one variant and its IANA metadata.

    Use `VARIANTS` to retrieve a populated record. For directly constructed
    records, registration and preferred-value resolution still use the bundled
    registry. [`matches_prefix`][VariantSubtag.matches_prefix] checks the
    prefixes stored on the record itself.

    Attributes:
        type: Registry record type, always `'variant'`.
        code: Original variant identifier.
        subtag: Alias for `code`.
        descriptions: Registry descriptions in source order.
        added: Date of registration, or `None` if unknown.
        deprecated: Date of deprecation, or `None` if absent.
        preferred_value: Immediate replacement code, if specified.
        prefixes: Recommended tag prefixes. An empty tuple permits any prefix.
        suppress_script: Default script for a language, normally `None` for variants.
        macrolanguage: Enclosing macrolanguage, normally `None` for variants.
        scope: Language classification, normally `None` for variants.
        comments: Additional registry notes in source order.
        is_well_formed: Whether the code satisfies variant syntax.
        is_valid: Whether the code is well formed and registered.
        canonical_code: Lowercase code after following preferred values.

    Examples:
        >>> from rfc5646.subtag.variant import VARIANTS
        >>> record = VARIANTS['HEPLOC']
        >>> record is VARIANTS['heploc']
        True
        >>> record.prefixes
        ('ja-Latn-hepburn',)
        >>> record.matches_prefix('ja-latn-hepburn'.split('-'))
        True
        >>> record.canonical_code
        'alalc97'
    """

    __slots__ = ()
    type = 'variant'

    @property
    def is_well_formed(self) -> bool:
        """
        Check the syntax of the variant code.

        Returns:
            True if the code alone satisfies the ASCII variant grammar.
        """
        return _is_variant_code(self.code)

    @property
    def is_valid(self) -> bool:
        """
        Check syntax and IANA registration.

        Returns:
            True for a well-formed code in `VARIANTS`, even if deprecated.
                This check is independent of the surrounding language tag.
        """
        return self.is_well_formed and self.code in VARIANTS

    def matches_prefix(self, preceding: list[str]) -> bool:
        """
        Check whether this variant fits its position in a tag.

        Args:
            preceding: Lowercase subtags in tag order, starting with the
                language and including all earlier variants.

        Returns:
            True if there are no prefix restrictions or a prefix matches.
                The language must match first. Later prefix components must
                occur in order, but other subtags may intervene.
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

        Returns:
            The final replacement code, or the original code in lowercase
                if the registry supplies no replacement.

        Raises:
            ValueError: The chain of preferred values contains a cycle.
        """
        return _preferred_code(self.code, VARIANTS).lower()


VARIANTS = RegistryCollection(_load_bundled_registry, VariantSubtag)


def _matches_prefix(before: list[str], prefix: str) -> bool:
    """
    Match a single registry prefix against the start of a tag.

    Args:
        before: Nonempty list of lowercase subtags preceding the variant.
        prefix: Hyphenated registry prefix in conventional casing.

    Returns:
        True if the first subtags agree and the remaining prefix subtags
            appear in order anywhere after the first subtag.
    """
    wanted = prefix.lower().split('-')
    if wanted[0] != before[0]:
        return False
    remaining = iter(before[1:])
    return all(part in remaining for part in wanted[1:])


class VariantCollection(Mapping[str, VariantSubtag]):
    """
    Expose a tag's variants as an ordered, read-only mapping.

    Lookup ignores ASCII letter case. Iteration yields lowercase keys in
    order of first occurrence. Duplicate codes and non-ASCII input make the
    sequence malformed even though the index omits repeated and non-ASCII
    keys. An unregistered ASCII code remains available for inspection as a
    [`VariantSubtag`][VariantSubtag] with no registry metadata.

    Order matters. For example, `biske` requires an earlier `rozaj` in a
    Slovenian tag. Distinct codes such as `heploc` and `alalc97` also make
    a collection invalid if they resolve to the same canonical code.
    An empty collection is well formed, valid and renders as an empty string.

    Attributes:
        _codes: Original sequence, including duplicates and malformed codes.
        _prefix: Subtags before the first variant, with ASCII parts lowercased.
        _entries: First record for each lowercase ASCII key in input order.
        is_well_formed: Whether the original sequence passes syntax and
            uniqueness checks.
        is_valid: Whether the sequence is well formed, registered, compatible
            with its prefix and unique after canonicalization.

    Examples:
        >>> from rfc5646.subtag.iana import LanguageTag
        >>> variants = LanguageTag('sl-ROZAJ-biske').variants
        >>> list(variants)
        ['rozaj', 'biske']
        >>> variants['ROZAJ'].code
        'rozaj'
        >>> variants.is_valid
        True

        Supply the parts before the variants separately when constructing
            a collection directly. Rendering preserves the order of the variants.

        >>> from rfc5646.subtag.variant import VariantCollection
        >>> codes = tuple('hepburn-HEPLOC'.split('-'))
        >>> prefix = tuple('ja-Latn'.split('-'))
        >>> str(VariantCollection(codes, prefix))
        'hepburn-alalc97'

        Reversing the Slovenian variants breaks the prefix required by `biske`.

        >>> reversed_variants = LanguageTag('sl-biske-rozaj').variants
        >>> reversed_variants.is_well_formed
        True
        >>> reversed_variants.is_valid
        False
    """

    def __init__(self, codes: tuple[str, ...], prefix: tuple[str, ...]) -> None:
        """
        Keep the original sequence for validation and index its first occurrences.

        Lowercase only ASCII prefix subtags to avoid folding Unicode lookalikes.

        Args:
            codes: Variant codes in tag order, with original casing.
            prefix: Individual subtags before the variants in tag order,
                including the language. Conventional casing is accepted.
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
        """
        Look up an original variant by code.

        Args:
            code: ASCII variant key in any letter case.

        Returns:
            The first indexed record for the key, before canonicalization.

        Raises:
            KeyError: The key is missing or is not an ASCII string.
        """
        if not isinstance(code, str) or not code.isascii():
            raise KeyError(code)
        return self._entries[code.lower()]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over the indexed variant keys.

        Returns:
            An iterator over distinct lowercase ASCII codes in input order.
        """
        return iter(self._entries)

    def __len__(self) -> int:
        """
        Count the indexed variants.

        Returns:
            The number of distinct ASCII keys, including unregistered codes.
        """
        return len(self._entries)

    @property
    def is_well_formed(self) -> bool:
        """
        Check syntax and case-insensitive uniqueness.

        Returns:
            True if the original input passes
                [`are_variant_codes_well_formed`][are_variant_codes_well_formed],
                including when no variants were supplied.
        """
        return are_variant_codes_well_formed(self._codes)

    @property
    def is_valid(self) -> bool:
        """
        Check syntax, registration, prefix compatibility, and canonical uniqueness.

        Returns:
            True if all checks pass. Each prefix check uses the supplied
                prefix and the original codes of earlier variants. Only the
                final uniqueness check compares canonical codes.

        Raises:
            ValueError: Resolving a preferred value encounters a cycle.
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

        Returns:
            Lowercase canonical codes joined by hyphens in input order,
                or an empty string when the tag has no variants.

        Raises:
            ValueError: The collection is invalid or a preferred-value
                chain contains a cycle.
        """
        if not self.is_valid:
            raise ValueError('Invalid language tag variants.')
        return '-'.join(entry.canonical_code for entry in self._entries.values())
