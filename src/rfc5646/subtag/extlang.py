"""
Inspect, validate and render RFC 5646 extended language subtags.

An [extended language](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.2)
consists of three ASCII letters immediately following a two- or three-letter
primary language. The grammar reserves two additional positions permanently.
A tag using either position is invalid.

Use [`LanguageTag.extlang`][rfc5646.subtag.iana.LanguageTag.extlang] to inspect
the original component, or construct an [`ExtlangSubtag`][ExtlangSubtag] to
check a candidate independently. Three checks answer different questions.

* [`is_well_formed`][ExtlangSubtag.is_well_formed] checks syntax without
  loading data.
* [`is_valid`][ExtlangSubtag.is_valid] checks the bundled IANA extended
  language registry. Every extended language also has a primary language
  registration under the same code. Many primary languages have no extended
  language registration.
* [`matches_prefix`][ExtlangSubtag.matches_prefix] compares the original
  primary code with the single registered prefix. The library requires
  a match for [`LanguageTag.is_valid`][rfc5646.subtag.iana.LanguageTag.is_valid].

The lazy [`RegistryCollection`][rfc5646.subtag._registry.RegistryCollection]
is shared by `iana.EXTLANGS` and every
[`IanaSubtagRegistry`][rfc5646.subtag.iana.IanaSubtagRegistry]. Only
[`reference`][ExtlangSubtag.reference] needs the ISO 639 datasets.

Attributes:
    EXTLANG_SYNTAX: One extended language in the lowercase tag grammar.
    _EXTLANG_PATTERN: Case-insensitive ASCII matcher for a single code.
    EXTLANGS: Read-only mapping from ASCII codes to shared registrations.
        Lookup ignores case and raises `KeyError` for unknown codes.
        Iteration yields identifiers in registry order.

Examples:
    >>> from rfc5646.subtag.extlang import EXTLANGS
    >>> from rfc5646.subtag.iana import LanguageTag
    >>> tag = LanguageTag('ZH-CmN')
    >>> tag.extlang is EXTLANGS['cmn']
    True
    >>> tag.language.code, tag.extlang.code, str(tag)
    ('zh', 'cmn', 'cmn')
    >>> tag.canonicalize = False
    >>> str(tag), str(tag.extlang)
    ('zh-cmn', 'cmn')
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

    Constructing `ExtlangSubtag(code)` preserves the supplied spelling without
    loading the registry. Use `EXTLANGS[code]` for the shared immutable record
    and its metadata. Both forms consult the registration for prefix checks,
    relationship lookups and promotion. Missing scalar fields are `None`
    and missing repeated fields are empty tuples.

    Attributes:
        type: Registry record type, always `'extlang'`.
        code: Original candidate spelling or registered identifier.
        subtag: Alias for `code`.
        descriptions: Registry descriptions, empty for a candidate.
        added: Registration date, or `None` for a candidate.
        deprecated: Deprecation date, if any. Deprecated codes remain valid.
        preferred_value: The registration's own code in the primary language role.
        prefixes: One primary language code on a registration, empty on a candidate.
        suppress_script: Script normally omitted, if specified.
        macrolanguage: IANA macrolanguage code, if listed.
        scope: Explicit IANA classification, if supplied.
        comments: Registry notes in source order.
        prefix: Required primary language record, if registered.
        language_subtag: Primary registration for the original code, if any.
        macrolanguage_subtag: Linked IANA macrolanguage record, if any.
        reference: Exact ISO 639 record for the original identifier.
        is_well_formed: Whether the code consists of three ASCII letters.
        is_valid: Whether IANA registers the code as an extended language.
        canonical_code: Lowercase identifier after language promotion.

    Examples:
        >>> from rfc5646.subtag.extlang import EXTLANGS
        >>> from rfc5646.subtag.extlang import ExtlangSubtag
        >>> candidate = ExtlangSubtag('CmN')
        >>> candidate.code, candidate.prefixes, candidate.prefix.code
        ('CmN', (), 'zh')
        >>> EXTLANGS['CmN'].prefixes
        ('zh',)
        >>> ExtlangSubtag('cm1').is_well_formed
        False
        >>> primary_only = ExtlangSubtag('aaa')
        >>> primary_only.is_well_formed, primary_only.is_valid
        (True, False)
        >>> primary_only.language_subtag.code
        'aaa'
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

        Use [`matches_prefix`][ExtlangSubtag.matches_prefix] to check compatibility
        with a primary language. Availability of an ISO 639 reference has no
        bearing on registration.

        Returns:
            True for registered identifiers, including deprecated ones.
        """
        return _lookup_registration(self.code) is not None

    @property
    def prefix(self) -> LanguageSubtag | None:
        """
        Resolve the required primary language for this extended language.

        The [`LanguageSubtag`][rfc5646.subtag.language.LanguageSubtag] comes
        from the original registration's `Prefix` field. It can differ from
        the primary language supplied in an invalid tag.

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

        [RFC 5646 §3.1.8](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.8)
        recommends matching a registered prefix. The library enforces this
        recommendation for extended languages and variants even though
        [§2.2.9](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9)
        omits prefix matching from the formal validity criteria.

        Args:
            code: Original primary language in any ASCII letter case.

        Returns:
            True only when a registered prefix matches the entire ASCII code
                without regard to case. An unregistered candidate returns False.

        Examples:
            >>> from rfc5646.subtag.extlang import EXTLANGS
            >>> mandarin = EXTLANGS['cmn']
            >>> mandarin.matches_prefix('Zh'), mandarin.matches_prefix('en')
            (True, False)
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

        This lookup uses the same code as the extended language, even when
        the primary record has a different preferred value.

        Returns:
            The shared primary record even without an extended language
                registration, or `None` for malformed or unknown identifiers.

        Examples:
            >>> from rfc5646.subtag.extlang import EXTLANGS
            >>> from rfc5646.subtag.language import LANGUAGES
            >>> EXTLANGS['ajp'].language_subtag is LANGUAGES['ajp']
            True
            >>> EXTLANGS['ajp'].language_subtag.preferred_value
            'apc'
        """
        if self.is_well_formed:
            return language._lookup_registration(self.code)
        return None

    @property
    def macrolanguage_subtag(self) -> LanguageSubtag | None:
        """
        Follow the IANA Macrolanguage field independently of the prefix.

        Only an explicit [Macrolanguage field](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.10)
        on the extended language record supplies this link. ISO 639-3
        membership and the primary registration are separate sources.

        Returns:
            The shared primary record or `None` for an absent or unresolved link.

        Examples:
            >>> from rfc5646.subtag.extlang import EXTLANGS
            >>> EXTLANGS['cmn'].macrolanguage_subtag.code
            'zh'
            >>> asl = EXTLANGS['ase']
            >>> asl.prefix.code, asl.macrolanguage_subtag is None
            ('sgn', True)
        """
        entry = _lookup_registration(self.code)
        if entry is None or entry.macrolanguage is None:
            return None
        return language._lookup_registration(entry.macrolanguage)

    @property
    def reference(self) -> LanguageReference:
        """
        Look up the original identifier independently of IANA registration.

        This property uses the same `LanguageReference` resolution as
        [`LanguageSubtag.reference`][rfc5646.subtag.language.LanguageSubtag.reference].
        It searches active ISO 639-2, -3 and -5 assignments, then ISO 639-2
        and -3 retirements, then the supplemental assignment for `asw`.
        A lookup alias is insufficient unless the record's own code matches.

        Returns:
            The exact ISO 639 assignment, retirement or supplemental record.

        Raises:
            ValueError: The identifier is malformed or lacks an exact record.

        Examples:
            >>> from rfc5646.subtag.extlang import ExtlangSubtag
            >>> english = ExtlangSubtag('ENG')
            >>> english.is_valid, english.reference.code
            (False, 'eng')
            >>> ExtlangSubtag('ajp').reference.code
            'ajp'
            >>> ExtlangSubtag('ger').reference
            Traceback (most recent call last):
                ...
            ValueError: No ISO 639 language record for ger.
        """
        if not self.is_well_formed:
            raise ValueError(f"Invalid extended language subtag '{self.code}'.")
        return language._resolve_reference(self.code)

    @property
    def canonical_code(self) -> str:
        """
        Promote a registered extended language to the primary position.

        During [canonicalization](https://www.rfc-editor.org/rfc/rfc5646#section-4.5),
        the extended language's identical `Preferred-Value` moves its code to
        the primary position. Further replacements follow primary language
        records. The original tag must pass prefix validation first, and
        whole-tag replacements take precedence over component promotion.

        Returns:
            The canonical primary language or the lowercase input for a
                malformed or unregistered candidate.

        Raises:
            ValueError: A preferred value is invalid or forms a cycle.

        Examples:
            >>> from rfc5646.subtag.extlang import EXTLANGS
            >>> entry = EXTLANGS['ajp']
            >>> entry.preferred_value, entry.canonical_code, entry.reference.code
            ('ajp', 'apc', 'ajp')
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

        Unlike [`canonical_code`][ExtlangSubtag.canonical_code], `str()` requires
        a registered code. The containing tag's `canonicalize` preference affects
        only rendering of that tag.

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
