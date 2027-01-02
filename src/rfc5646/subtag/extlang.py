"""
Provide extended language records from the IANA Language Subtag Registry.

Attributes:
    EXTLANG_SYNTAX: One extended language in the lowercase tag grammar.
    EXTLANGS: Shared extended language registrations loaded on first use.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from rfc5646.subtag import language
from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag
from rfc5646.subtag.language import LanguageReference
from rfc5646.subtag.language import LanguageSubtag

EXTLANG_SYNTAX = r'[a-z]{3}'
_EXTLANG_PATTERN = re.compile(EXTLANG_SYNTAX, re.ASCII | re.IGNORECASE)


def _lookup_registration(code: str) -> ExtlangSubtag | None:
    """
    Find an original extended language registration without resolving aliases.

    Args:
        code: Candidate in its original spelling.

    Returns:
        The shared record or `None`. Malformed input skips registry access.
    """
    if _is_extlang_code(code):
        return EXTLANGS.get(code.lower())
    return None


def _is_extlang_code(code: str) -> bool:
    """
    Check individual extended language syntax before case conversion.

    Args:
        code: Original spelling of the candidate.

    Returns:
        True for exactly three ASCII letters.
    """
    return _EXTLANG_PATTERN.fullmatch(code) is not None


@dataclass(frozen=True, slots=True)
class ExtlangSubtag(_Subtag):
    """
    Represent an extended language registration or a supplied candidate.

    Constructing a candidate preserves its spelling without loading the
    registry. Use `EXTLANGS` to retrieve shared records with metadata.

    Attributes:
        code: Original candidate spelling or registered identifier.
        descriptions: Registry descriptions, empty for a candidate.
        added: Registration date, or `None` for a candidate.
        prefixes: Registered primary language codes, empty on a candidate.
        macrolanguage: IANA macrolanguage code, if listed.
        prefix: Required primary language record, if registered.
        language_subtag: Primary registration for the original code, if any.
        macrolanguage_subtag: Linked IANA macrolanguage record, if any.
        reference: Exact ISO 639 record for the original identifier.
        is_well_formed: Whether the code consists of three ASCII letters.
        is_valid: Whether IANA registers the code as an extended language.
        canonical_code: Lowercase identifier after language promotion.
    """

    type = 'extlang'
    descriptions: tuple[str, ...] = ()
    added: date | None = None

    @classmethod
    def _from_code(cls, code: str) -> ExtlangSubtag:
        """
        Resolve the original extended language without following replacements.

        Args:
            code: Component in its supplied spelling, including malformed input.

        Returns:
            The shared registration or a candidate preserving the input.
        """
        return _lookup_registration(code) or cls(code)

    @property
    def is_well_formed(self) -> bool:
        """
        Check the individual syntax defined by [RFC 5646 §2.2.2](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.2).

        Returns:
            True for exactly three ASCII letters, regardless of registration.
        """
        return _is_extlang_code(self.code)

    @property
    def is_valid(self) -> bool:
        """
        Check IANA extended language registration independently of tag context.

        Returns:
            True for registered identifiers, including deprecated ones.
        """
        return _lookup_registration(self.code) is not None

    @property
    def prefix(self) -> LanguageSubtag | None:
        """
        Resolve the required primary language for this extended language.

        Returns:
            The shared prefix record or `None` for an absent or unknown prefix.
        """
        entry = _lookup_registration(self.code)
        if entry is None or not entry.prefixes:
            return None
        return language._lookup_registration(entry.prefixes[0])

    def matches_prefix(self, code: str) -> bool:
        """
        Compare a primary language with the registered prefix.

        Args:
            code: Original primary language in any ASCII letter case.

        Returns:
            True only when a registered prefix matches the entire code.
        """
        entry = _lookup_registration(self.code)
        return entry is not None and entry._matches_registered_prefix(code)

    def _matches_registered_prefix(self, code: str) -> bool:
        """
        Compare a resolved record's prefix without another registry lookup.

        Args:
            code: Original primary language in any ASCII letter case.

        Returns:
            True for a matching prefix. An unresolved candidate has no prefixes.
        """
        return (
            bool(self.prefixes)
            and code.isascii()
            and code.lower() == self.prefixes[0].lower()
        )

    @property
    def language_subtag(self) -> LanguageSubtag | None:
        """
        Resolve the original identifier in the primary language registry.

        Returns:
            The shared primary record even without an extended language
                registration, or `None` for malformed or unknown identifiers.
        """
        if self.is_well_formed:
            return language._lookup_registration(self.code)
        return None

    @property
    def macrolanguage_subtag(self) -> LanguageSubtag | None:
        """
        Follow the IANA Macrolanguage field independently of the prefix.

        Returns:
            The shared primary record or `None` for an absent or unresolved link.
        """
        entry = _lookup_registration(self.code)
        if entry is None or entry.macrolanguage is None:
            return None
        return language._lookup_registration(entry.macrolanguage)

    @property
    def reference(self) -> LanguageReference:
        """
        Look up the original identifier independently of IANA registration.

        Returns:
            The exact ISO 639 assignment, retirement or supplemental record.

        Raises:
            ValueError: The identifier is malformed or lacks an exact record.
        """
        if not self.is_well_formed:
            raise ValueError(f"Invalid extended language subtag '{self.code}'.")
        return language._resolve_reference(self.code)

    @property
    def canonical_code(self) -> str:
        """
        Promote a registered extended language to the primary position.

        Returns:
            The canonical primary language or the lowercase input for a
                malformed or unregistered candidate.

        Raises:
            ValueError: A preferred value is invalid or forms a cycle.
        """
        entry = _lookup_registration(self.code)
        if entry is None:
            return self.code.lower()
        return entry._promote_language()

    def _promote_language(self) -> str:
        """
        Resolve a registration's preferred value in the primary namespace.

        The identical extended language preferred value switches registries.
        Only subsequent primary language replacements can form a cycle.

        Returns:
            The final registered primary language in lowercase.

        Raises:
            ValueError: Promotion lacks a matching primary registration or
                the primary replacement chain is circular or invalid.
        """
        preferred = self.preferred_value
        if (
            not preferred
            or not preferred.isascii()
            or preferred.lower() != self.code.lower()
        ):
            raise ValueError(
                f"Invalid extended language replacement for '{self.code}'."
            )
        return _preferred_code(
            preferred, language.LANGUAGES, require_registered=True
        ).lower()

    def __str__(self) -> str:
        """
        Render a registered extended language as its canonical primary code.

        Returns:
            The lowercase primary identifier after preferred-value resolution.

        Raises:
            ValueError: The code is invalid or its replacements are invalid
                or circular.
        """
        entry = _lookup_registration(self.code)
        if entry is None:
            raise ValueError(f"Invalid extended language subtag '{self.code}'.")
        return entry._promote_language()


EXTLANGS = RegistryCollection(_load_bundled_registry, ExtlangSubtag)
