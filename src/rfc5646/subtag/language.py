"""
Inspect, validate and render RFC 5646 primary language subtags.

The [primary language](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.1)
starts a regular tag. In `zh-yue`, the primary language is `zh` even though
the tag renders canonically as `yue`. Use
[`LanguageTag.language`][rfc5646.subtag.iana.LanguageTag.language] to inspect
`zh` and [`LanguageTag.extlang`][rfc5646.subtag.iana.LanguageTag.extlang] to
inspect `yue`. Construct a [`LanguageSubtag`][LanguageSubtag] to check a
primary language on its own.

* [`is_well_formed`][LanguageSubtag.is_well_formed] checks spelling and length
  without loading any registry.
* [`is_valid`][LanguageSubtag.is_valid] also checks IANA registration.
  The [validity of the whole tag](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9)
  depends on its other components too.
* [`reference`][LanguageSubtag.reference] looks up the original ISO 639
  identifier independently of registration and preferred values.

The read-only [`RegistryCollection`][rfc5646.subtag._registry.RegistryCollection]
builds the language index on first use. `iana.LANGUAGES` and every
[`IanaSubtagRegistry`][rfc5646.subtag.iana.IanaSubtagRegistry] share that index.
Looking up a language or rendering a tag requires no ISO 639 lookup.

Attributes:
    LANGUAGE_SYNTAX: Regular expression fragment for a lowercase primary code.
    _LANGUAGE_PATTERN: Case-insensitive ASCII matcher for a complete code.
    LANGUAGES: Mapping from ASCII codes to immutable IANA records. Lookup
        ignores case and raises `KeyError` for unknown codes. Iteration yields
        registry spellings in source order, expanding `qaa` through `qtz`.
    LanguageReference: ISO 639 assignment, retirement or supplemental record.
    _ASW: Supplemental assignment missing from the bundled ISO tables.

Examples:
    >>> from rfc5646.subtag.iana import IanaSubtagRegistry
    >>> from rfc5646.subtag.iana import LanguageTag
    >>> from rfc5646.subtag.language import LANGUAGES
    >>> tag = LanguageTag('ZH-Yue')
    >>> tag.language is IanaSubtagRegistry().languages['zH'] is LANGUAGES['zh']
    True
    >>> tag.language.code, str(tag)
    ('zh', 'yue')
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

    [`LanguageSubtag.reference`][LanguageSubtag.reference] uses this immutable
    record for [`asw`](https://mailarchive.ietf.org/arch/msg/ietf-languages/5omw-R9Mf1vricd2N0DDDXR4K5A/)
    only after exhausting exact matches in the bundled ISO data.

    Attributes:
        code: Lowercase identifier of the assignment.
        name: Published English name.
        scope: Classification in the supplemental source. IANA records
            express the corresponding scope as `collection`.

    Examples:
        >>> from rfc5646.subtag.language import LANGUAGES
        >>> record = LANGUAGES['asw'].reference
        >>> record.name, record.scope
        ('Australian Indigenous Sign Languages', 'collective')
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
        The shared IANA record or `None` for malformed or unregistered codes.
            Malformed codes skip registry access.
    """
    if _is_language_code(code):
        return LANGUAGES.get(code)
    return None


def _resolve_reference(code: str) -> LanguageReference:
    """
    Look up an original identifier without accepting alternate codes.

    ISO collections can index several spellings for the same assignment.
    Compare the returned record's own code with the lowercase lookup key
    before accepting it. Continue to the next source after an alias match.

    Args:
        code: Primary language identifier in any ASCII letter case.

    Returns:
        The first exact assignment, retirement or supplemental record.

    Raises:
        ValueError: The code is malformed or has no exact ISO 639 record.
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
    Represent an immutable IANA primary language record or a candidate code.

    Use `LANGUAGES[code]` for the shared record and its metadata. Calling
    `LanguageSubtag(code)` preserves the supplied spelling and leaves unspecified
    fields at their defaults. Both forms consult the bundled registration for
    validity, scope predicates, macrolanguage links, script matching and
    preferred values. Missing scalar fields are `None` and missing repeated
    fields are empty tuples.

    Each registered language has one effective
    [scope](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.11). An omitted
    scope means an individual language. For an unregistered candidate, all
    five scope predicates return `False`.

    Attributes:
        type: Registry record type, always `'language'`.
        code: Registry spelling or the original candidate spelling.
        subtag: Alias for `code`.
        descriptions: Language names in registry order.
        added: Registration date, if known.
        deprecated: Deprecation date, if any. Deprecated codes remain registered.
        preferred_value: Immediate IANA replacement, if specified.
        prefixes: Empty for primary languages.
        suppress_script: Script normally omitted for this language, if specified.
        macrolanguage: Code of the encompassing macrolanguage, if specified.
        scope: Explicit IANA classification. An omitted field stays `None`.
        comments: Registry notes in source order.
        is_well_formed: Whether the code satisfies primary language syntax.
        is_valid: Whether the code is well formed and registered.
        canonical_code: Lowercase result of following preferred values.
        _scope: Effective classification of the original registration, or
            `None` for an unregistered candidate.
        is_individual: Whether the registration identifies an individual language.
        is_macrolanguage: Whether it groups languages under one identifier.
        is_collection: Whether it identifies a language collection.
        is_special: Whether it has a special purpose.
        is_private_use: Whether it is reserved for private agreement.
        macrolanguage_subtag: Shared record for the encompassing language, if any.
        reference: Exact ISO 639 record for the original identifier.

    Examples:
        >>> from rfc5646.subtag.language import LANGUAGES
        >>> from rfc5646.subtag.language import LanguageSubtag
        >>> candidate = LanguageSubtag('EN')
        >>> candidate.code, candidate.descriptions, candidate.is_valid
        ('EN', (), True)
        >>> record = LANGUAGES['EN']
        >>> record.code, record.descriptions, record.reference.code
        ('en', ('English',), 'en')
        >>> record.scope is None and record.is_individual
        True
        >>> str(LanguageSubtag('eng'))
        Traceback (most recent call last):
            ...
        ValueError: Invalid language subtag 'eng'.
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

        Four-letter codes are reserved for future use. Five through eight
        letters allow registrations independent of ISO 639.

        Returns:
            True when the complete candidate matches the syntax in
                [RFC 5646 §2.2.1](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.1).
                Non-ASCII lookalikes fail before case conversion.

        Examples:
            >>> from rfc5646.subtag.language import LanguageSubtag
            >>> LanguageSubtag('Ko').is_well_formed
            True
            >>> LanguageSubtag('Ko').is_well_formed
            False
        """
        return _is_language_code(self.code)

    @property
    def is_valid(self) -> bool:
        """
        Check for a well-formed original identifier registered with IANA.

        Returns:
            True for registered codes, including deprecated identifiers and
                private-use assignments. ISO reference availability and the
                validity of surrounding subtags do not affect this result.

        Examples:
            >>> from rfc5646.subtag.language import LanguageSubtag
            >>> code = LanguageSubtag('eng')
            >>> code.is_well_formed, code.is_valid, code.reference.code
            (True, False, 'eng')
        """
        return _lookup_registration(self.code) is not None

    @property
    def canonical_code(self) -> str:
        """
        Follow preferred values and lowercase the resulting identifier.

        Only the IANA [Preferred-Value field](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.7)
        supplies replacements. Deprecation alone leaves the code unchanged.
        Rendering the [whole tag](https://www.rfc-editor.org/rfc/rfc5646#section-4.5)
        can also replace a complete registration or an extended language.

        Returns:
            The final lowercase replacement, or the lowercase input when
                malformed, unregistered or lacking a replacement.

        Raises:
            ValueError: A preferred-value chain contains a cycle.

        Examples:
            >>> from rfc5646.subtag.language import LANGUAGES
            >>> record = LANGUAGES['IW']
            >>> record.code, record.canonical_code, record.reference.code
            ('iw', 'he', 'iw')
        """
        if not self.is_well_formed:
            return self.code.lower()
        return _preferred_code(self.code, LANGUAGES).lower()

    def __str__(self) -> str:
        """
        Render the canonical code of a registered primary language.

        Returns:
            The [`canonical_code`][LanguageSubtag.canonical_code] after checking
                registration. A containing tag's `canonicalize` setting applies
                only when rendering that tag.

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

        Returns:
            The original registration's [Scope](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.11)
                or `'individual'` when omitted. Unregistered candidates return
                `None`, so all five scope predicates are false.
        """
        entry = _lookup_registration(self.code)
        if entry is None:
            return None
        return entry.scope or 'individual'

    @property
    def is_individual(self) -> bool:
        """
        Check whether IANA identifies an individual language.

        Returns:
            True for an individual language, including registrations with
                no explicit [Scope](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.11).
        """
        return self._scope == 'individual'

    @property
    def is_macrolanguage(self) -> bool:
        """
        Check whether IANA groups languages under this identifier.

        Returns:
            True for a macrolanguage such as `zh`. A member such as `yue` links
                to it through
                [`macrolanguage_subtag`][LanguageSubtag.macrolanguage_subtag].
        """
        return self._scope == 'macrolanguage'

    @property
    def is_collection(self) -> bool:
        """
        Check whether the registered identifier denotes a collection.

        Returns:
            True for IANA scope `collection`, such as `roa` for Romance languages.
        """
        return self._scope == 'collection'

    @property
    def is_special(self) -> bool:
        """
        Check whether the registration has a special purpose.

        Returns:
            True for `mis` (uncoded), `mul` (multiple), `und` (undetermined)
                and `zxx` (no linguistic content) in the bundled registry.
        """
        return self._scope == 'special'

    @property
    def is_private_use(self) -> bool:
        """
        Check whether IANA reserves this language for private use.

        Returns:
            True for the 520 identifiers from `qaa` through `qtz`. These
                occupy the primary language position. A tag beginning with
                `x-` has no primary language. See
                [RFC 5646 §4.6](https://www.rfc-editor.org/rfc/rfc5646#section-4.6).
        """
        return self._scope == 'private-use'

    @property
    def macrolanguage_subtag(self) -> LanguageSubtag | None:
        """
        Return the shared IANA macrolanguage record, if one is listed.

        Follow the original [Macrolanguage field](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.10)
        independently of ISO 639-3 membership and extended language prefixes.

        Returns:
            The linked record in `LANGUAGES`, or `None` when the candidate
                is unregistered or the link is absent or unresolved.

        Examples:
            >>> from rfc5646.subtag.language import LANGUAGES
            >>> cantonese = LANGUAGES['yue']
            >>> cantonese.macrolanguage, cantonese.is_individual
            ('zh', True)
            >>> cantonese.macrolanguage_subtag is LANGUAGES['zh']
            True
            >>> LANGUAGES['zh'].is_macrolanguage
            True
        """
        entry = _lookup_registration(self.code)
        if entry is None or entry.macrolanguage is None:
            return None
        return LANGUAGES.get(entry.macrolanguage)

    def suppresses_script(self, code: str) -> bool:
        """
        Compare a script with the original language's Suppress-Script field.

        [RFC 5646 §3.1.9](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.9)
        identifies the usual script for a language. During canonical rendering,
        [`LanguageTag`][rfc5646.subtag.iana.LanguageTag] checks the final
        language after replacements and keeps the script if removing it would
        invalidate the tag, for example by breaking a variant prefix.

        Args:
            code: Script identifier in any ASCII letter case.

        Returns:
            True for a case-insensitive match. An unregistered language,
                absent default or non-ASCII script returns False.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('en-Latn-US')
            >>> tag.language.suppresses_script('lAtN')
            True
            >>> str(tag), tag.script.code
            ('en-US', 'Latn')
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

        Lookup is lazy and independent of [`is_valid`][LanguageSubtag.is_valid].
        For two letters, search ISO 639-1 assignments and then retirements.
        For three letters, search ISO 639-2, ISO 639-3 and ISO 639-5 assignments
        in that order, then ISO 639-2 and ISO 639-3 retirements. Skip aliases
        whose record has a different code. The supplemental
        [`ISO639SupplementalLanguage`][ISO639SupplementalLanguage] for `asw`
        is the last fallback.

        Returns:
            The first exact assignment, retirement or supplemental record.

        Raises:
            ValueError: The identifier is malformed or has no exact record.

        Examples:
            >>> from rfc5646.subtag.language import LanguageSubtag
            >>> LanguageSubtag('IW').reference.code
            'iw'
            >>> LanguageSubtag('ger').reference
            Traceback (most recent call last):
                ...
            ValueError: No ISO 639 language record for ger.
        """
        return _resolve_reference(self.code)


LANGUAGES = RegistryCollection(_load_bundled_registry, LanguageSubtag)
