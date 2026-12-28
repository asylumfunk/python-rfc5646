"""
Link primary language subtags to exact ISO 639 assignments and retirements.

Attributes:
    LANGUAGE_SYNTAX: Regular expression fragment for a lowercase primary code.
    LANGUAGES: Shared, lazily indexed IANA primary language records.
    LanguageReference: ISO 639 assignment, retirement or supplemental record.
    _ASW: Supplemental assignment missing from the bundled ISO tables.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import TypeAlias

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag

LANGUAGE_SYNTAX = r'[a-z]{2,8}'
_LANGUAGE_PATTERN = re.compile(LANGUAGE_SYNTAX, re.ASCII | re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class ISO639SupplementalLanguage:
    """
    Store a published ISO 639 assignment absent from the local tables.
    """

    code: str
    name: str
    scope: str


# https://mailarchive.ietf.org/arch/msg/ietf-languages/5omw-R9Mf1vricd2N0DDDXR4K5A/
_ASW = ISO639SupplementalLanguage(
    code='asw', name='Australian Indigenous Sign Languages', scope='collective'
)


LanguageReference: TypeAlias = (
    iso639_1.ISO6391Language
    | iso639_2.ISO6392Language
    | iso639_3.ISO6393Language
    | iso639_5.ISO6395LanguageGroup
    | iso639_1.ISO6391Retirement
    | iso639_2.ISO6392Retirement
    | iso639_3.ISO6393Retirement
    | ISO639SupplementalLanguage
)


def _is_language_code(code: str) -> bool:
    """
    Check primary language syntax before any case conversion or lookup.

    Args:
        code: Candidate in its original spelling.

    Returns:
        True for two through eight ASCII letters, regardless of registration.
    """
    return _LANGUAGE_PATTERN.fullmatch(code) is not None


def _lookup_registration(code: str) -> LanguageSubtag | None:
    """
    Look up the original primary language without following preferred values.

    Args:
        code: Candidate in its original spelling.

    Returns:
        The shared IANA record or None for malformed or unregistered codes.
    """
    return LANGUAGES.get(code) if _is_language_code(code) else None


def _resolve_reference(code: str) -> LanguageReference:
    """
    Look up an original identifier without accepting alternate codes.

    Args:
        code: Primary language identifier in any ASCII letter case.

    Returns:
        The first exact assignment, retirement or supplemental record.

    Raises:
        ValueError: No exact ISO 639 record exists for the identifier.
    """
    if _is_language_code(code):
        key = code.lower()
        if len(key) == 2:
            sources = (
                iso639_1.LANGUAGES,
                iso639_1.RETIREMENTS,
            )
        elif len(key) == 3:
            sources = (
                iso639_2.LANGUAGES,
                iso639_3.LANGUAGES,
                iso639_5.LANGUAGES,
                iso639_2.RETIREMENTS,
                iso639_3.RETIREMENTS,
            )
        else:
            sources = ()
        for source in sources:
            record = source.get(key)
            if record is not None and record.code == key:
                return record
        if key == _ASW.code:
            return _ASW
    raise ValueError(f'No ISO 639 language record for {code}.')


@dataclass(frozen=True, slots=True)
class LanguageSubtag(_Subtag):
    """
    Represent a registered primary language or a candidate in its original case.

    Direct construction preserves the supplied fields. Registration, scope
    and preferred values come from IANA independently of ISO references.
    """

    type = 'language'
    descriptions: tuple[str, ...] = ()
    added: date | None = None

    @classmethod
    def _from_code(cls, code: str) -> LanguageSubtag:
        """
        Resolve a supplied identifier without applying preferred values.

        Args:
            code: Original spelling of the complete language component.

        Returns:
            The shared registration or a candidate preserving the input.
        """
        return _lookup_registration(code) or cls(code)

    @property
    def is_well_formed(self) -> bool:
        """
        Check for two through eight ASCII letters without consulting IANA.
        """
        return _is_language_code(self.code)

    @property
    def is_valid(self) -> bool:
        """
        Check for a well-formed original identifier registered with IANA.
        """
        return _lookup_registration(self.code) is not None

    @property
    def canonical_code(self) -> str:
        """
        Follow preferred values and lowercase the resulting identifier.

        Returns:
            The final replacement or the lowercase original for an unknown code.

        Raises:
            ValueError: A preferred-value chain contains a cycle.
        """
        if not self.is_well_formed:
            return self.code.lower()
        return _preferred_code(self.code, LANGUAGES).lower()

    def __str__(self) -> str:
        """
        Render the canonical code of a registered primary language.

        Raises:
            ValueError: The code is invalid or preferred values form a cycle.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid language subtag {self.code!r}.')
        return self.canonical_code

    @property
    def _scope(self) -> str | None:
        """
        Apply the default individual scope only to registered languages.
        """
        entry = _lookup_registration(self.code)
        if entry is None:
            return None
        return entry.scope or 'individual'

    @property
    def is_individual(self) -> bool:
        """
        Check whether IANA identifies an individual language.
        """
        return self._scope == 'individual'

    @property
    def is_macrolanguage(self) -> bool:
        """
        Check whether IANA groups languages under this identifier.
        """
        return self._scope == 'macrolanguage'

    @property
    def is_collection(self) -> bool:
        """
        Check whether the registered identifier denotes a collection.
        """
        return self._scope == 'collection'

    @property
    def is_special(self) -> bool:
        """
        Check whether the registration has a special purpose.
        """
        return self._scope == 'special'

    @property
    def is_private_use(self) -> bool:
        """
        Check whether IANA reserves this language for private use.
        """
        return self._scope == 'private-use'

    @property
    def macrolanguage_subtag(self) -> LanguageSubtag | None:
        """
        Return the shared IANA macrolanguage record, if one is listed.
        """
        entry = _lookup_registration(self.code)
        if entry is None or entry.macrolanguage is None:
            return None
        return LANGUAGES.get(entry.macrolanguage)

    def suppresses_script(self, code: str) -> bool:
        """
        Compare a script with the original language's Suppress-Script field.

        Args:
            code: Script identifier in any ASCII letter case.

        Returns:
            True for a matching script. The enclosing tag decides whether
                omitting the script would preserve validity.
        """
        entry = _lookup_registration(self.code)
        return (
            entry is not None
            and entry.suppress_script is not None
            and code.isascii()
            and code.lower() == entry.suppress_script.lower()
        )

    @property
    def reference(self) -> LanguageReference:
        """
        Resolve the original identifier without following IANA replacements.

        Returns:
            The exact ISO 639 assignment or retirement for this code.

        Raises:
            ValueError: The identifier has no exact ISO 639 record.
        """
        return _resolve_reference(self.code)


LANGUAGES = RegistryCollection(_load_bundled_registry, LanguageSubtag)
