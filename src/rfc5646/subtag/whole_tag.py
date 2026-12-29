"""
Expose IANA records for complete language tags.

[RFC 5646 §2.2.8](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.8)
distinguishes grandfathered tags from redundant registrations that can
also be interpreted as ordinary sequences of subtags. Both collections
index complete identifiers without regard to ASCII case on first use.

The grandfathered productions in
[RFC 5646 §2.1](https://www.rfc-editor.org/rfc/rfc5646#section-2.1)
are fixed. Checking them requires no registry access. Use
[`GrandfatheredTag`][GrandfatheredTag] or [`RedundantTag`][RedundantTag]
to check a candidate against a particular grammar. Use
[`get_whole_tag`][get_whole_tag] to find either kind of registration.
[`LanguageTag.whole_tag`][rfc5646.subtag.iana.LanguageTag.whole_tag]
exposes the same shared record.

[Canonicalization](https://www.rfc-editor.org/rfc/rfc5646#section-4.5)
follows the complete tag's preferred values before processing individual
subtags. Each replacement is parsed afresh and can change the components.
Rendering raises `ValueError` for invalid input, invalid replacements and
cycles. A deprecated registration can still be valid.

Attributes:
    _REGULAR_TAGS: Lowercase identifiers in the regular production.
    _IRREGULAR_TAGS: Lowercase identifiers in the irregular production.
    GRANDFATHERED: Read-only mapping of complete codes to grandfathered records.
    REDUNDANT: Read-only mapping of complete codes to redundant records.
"""

from dataclasses import dataclass
from datetime import date

from rfc5646.subtag._langtag import parse_langtag
from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import RegistryEntry
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag.private_use import PrivateUseCollection

_REGULAR_TAGS = frozenset(
    (
        'art-lojban',
        'cel-gaulish',
        'no-bok',
        'no-nyn',
        'zh-guoyu',
        'zh-hakka',
        'zh-min',
        'zh-min-nan',
        'zh-xiang',
    )
)
_IRREGULAR_TAGS = frozenset(
    (
        'en-gb-oed',
        'i-ami',
        'i-bnn',
        'i-default',
        'i-enochian',
        'i-hak',
        'i-klingon',
        'i-lux',
        'i-mingo',
        'i-navajo',
        'i-pwn',
        'i-tao',
        'i-tay',
        'i-tsu',
        'sgn-be-fr',
        'sgn-be-nl',
        'sgn-ch-de',
    )
)


@dataclass(frozen=True, slots=True)
class WholeTag(RegistryEntry):
    """
    Represent an immutable whole-tag candidate or registry record.

    Construct a [`GrandfatheredTag`][GrandfatheredTag] or a
    [`RedundantTag`][RedundantTag] to preserve the supplied spelling
    without validation or registry access. Even malformed strings are
    accepted. Rendering uses the metadata from the shared record returned
    by [`get_whole_tag`][get_whole_tag].

    Attributes:
        type: Either `'grandfathered'` or `'redundant'`.
        code: Complete identifier in its original or registered spelling.
        tag: Alias for `code` using the registry's field name.
        is_well_formed: Whether the identifier matches its type's grammar.
        is_valid: Whether the identifier satisfies syntax and registry rules.
        descriptions: Descriptions in registry order, empty if unspecified.
        added: Registration date, if recorded.
        deprecated: Deprecation date, if any.
        preferred_value: Recommended replacement tag, if any.
        prefixes: Empty tuple for whole tags.
        suppress_script: Normally `None` for whole tags.
        macrolanguage: Normally `None` for whole tags.
        scope: Normally `None` for whole tags.
        comments: Additional registry notes.

    Examples:
        >>> from rfc5646.subtag import whole_tag
        >>> candidate = whole_tag.GrandfatheredTag('I-KLINGON')
        >>> candidate.tag, candidate.descriptions
        ('I-KLINGON', ())
        >>> record = whole_tag.get_whole_tag(candidate.code)
        >>> record.tag, record.preferred_value
        ('i-klingon', 'tlh')
        >>> str(candidate), str(record)
        ('tlh', 'tlh')
    """

    descriptions: tuple[str, ...] = ()
    added: date | None = None

    def __str__(self) -> str:
        """
        Render the canonical tag using the registered preferred values.

        Returns:
            The canonical identifier without changing the candidate's spelling.

        Raises:
            ValueError: The candidate or a replacement is invalid, or the
                preferred values form a cycle.
        """
        record = get_whole_tag(self.code)
        if record is None or not self.is_valid:
            raise ValueError(f"Invalid {self.type} tag: '{self.code}'.")
        return _render_canonical(record)

    @property
    def tag(self) -> str:
        """
        Return the identifier using the registry's `Tag` field name.

        Returns:
            The complete identifier with its stored casing and separators.
        """
        return self.code

    @property
    def is_well_formed(self) -> bool:
        """
        Check the identifier against its grammar without registry access.

        Returns:
            True if the complete identifier matches the concrete tag syntax.
        """
        raise NotImplementedError

    @property
    def is_valid(self) -> bool:
        """
        Check the identifier against the rules for its registration type.

        Returns:
            True if the tag satisfies syntax, registration and any applicable
                component requirements. Deprecation alone does not invalidate it.
        """
        raise NotImplementedError


class GrandfatheredTag(WholeTag):
    """
    Represent a grandfathered language tag.

    The grammar lists nine regular and seventeen irregular identifiers.
    Unknown identifiers match neither production. Both kinds are treated
    as a unit by [`LanguageTag`][rfc5646.subtag.iana.LanguageTag], even
    when a regular identifier also matches the ordinary tag grammar.
    Without a preferred value, rendering preserves the registered spelling.

    Args:
        code: Complete identifier in the caller's original spelling.

    Attributes:
        code: Original identifier, also available as `tag`.
        is_well_formed: Whether either grandfathered production matches.
        is_valid: Whether the well-formed identifier appears in `GRANDFATHERED`.
        is_regular: Whether the identifier matches the regular production.
        is_irregular: Whether the identifier matches the irregular production.

    Examples:
        >>> from rfc5646.subtag.whole_tag import GrandfatheredTag
        >>> tag = GrandfatheredTag('ART-lojban')
        >>> tag.is_regular, tag.is_irregular, tag.is_valid
        (True, False, True)
        >>> old = GrandfatheredTag('en-GB-oed')
        >>> old.is_irregular, str(old)
        (True, 'en-GB-oxendict')
        >>> str(GrandfatheredTag('I-DEFAULT'))
        'i-default'
        >>> GrandfatheredTag('i-unknown').is_well_formed
        False
    """

    __slots__ = ()
    type = 'grandfathered'

    @property
    def is_regular(self) -> bool:
        """
        Return whether the complete identifier is a regular grandfathered tag.
        """
        return self.code.isascii() and self.code.lower() in _REGULAR_TAGS

    @property
    def is_irregular(self) -> bool:
        """
        Return whether the complete identifier is an irregular grandfathered tag.
        """
        return self.code.isascii() and self.code.lower() in _IRREGULAR_TAGS

    @property
    def is_well_formed(self) -> bool:
        """
        Return whether either fixed grandfathered production matches.
        """
        return self.is_regular or self.is_irregular

    @property
    def is_valid(self) -> bool:
        """
        Return whether the well-formed tag has a grandfathered registration.
        """
        return self.is_well_formed and self.code in GRANDFATHERED


class RedundantTag(WholeTag):
    """
    Represent a candidate for a redundant whole-tag registration.

    An ordinary language tag can be valid without being registered as a
    complete identifier. A redundant registration also requires valid
    individual components. Deprecation and script suppression do not
    determine whether an identifier is registered.

    Args:
        code: Complete identifier in the caller's original spelling.

    Attributes:
        code: Original identifier, also available as `tag`.
        is_well_formed: Whether the identifier matches the `langtag` production.
        is_valid: Whether the tag is in `REDUNDANT` and its components are valid.

    Examples:
        >>> from rfc5646.subtag.iana import LanguageTag
        >>> from rfc5646.subtag.whole_tag import RedundantTag
        >>> tag = RedundantTag('en-US')
        >>> tag.is_well_formed, tag.is_valid
        (True, False)
        >>> LanguageTag(tag.code).is_valid
        True
        >>> RedundantTag('zh-Hant').is_valid
        True
        >>> str(RedundantTag('bs-Latn'))
        'bs'
    """

    __slots__ = ()
    type = 'redundant'

    @property
    def is_well_formed(self) -> bool:
        """
        Check only the ordinary `langtag` production of RFC 5646 §2.1.

        Returns:
            True for a complete ASCII match, without consulting any registry.
                Private-use-only tags and irregular grandfathered tags fail.
        """
        return parse_langtag(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Require both an exact redundant registration and valid components.

        Returns:
            True if the original spelling identifies a registered redundant
                tag whose components are valid in their respective positions.
        """
        parts = parse_langtag(self.code)
        return parts is not None and self.code in REDUNDANT and parts.is_valid


GRANDFATHERED = RegistryCollection(_load_bundled_registry, GrandfatheredTag)
REDUNDANT = RegistryCollection(_load_bundled_registry, RedundantTag)


def get_whole_tag(code: str) -> GrandfatheredTag | RedundantTag | None:
    """
    Look up a complete identifier without following preferred values.

    Private-use-only identifiers skip both indexes. The fixed grandfathered
    grammar determines which index to consult for other identifiers.

    Args:
        code: Complete tag in any ASCII letter case.

    Returns:
        The shared grandfathered or redundant record, or `None` for
            non-ASCII input or an identifier without an exact registration.

    Examples:
        >>> from rfc5646.subtag.whole_tag import get_whole_tag
        >>> get_whole_tag('zH-hANT').tag
        'zh-Hant'
        >>> get_whole_tag('zh-Hant-x-example') is None
        True
        >>> get_whole_tag('i-Klingon') is None
        True
    """
    if not code.isascii():
        return None
    key = code.lower()
    if key == 'x' or key.startswith('x-'):
        return None
    if key in _REGULAR_TAGS or key in _IRREGULAR_TAGS:
        return GRANDFATHERED.get(key)
    return REDUNDANT.get(key)


def _render_canonical(record: WholeTag) -> str:
    """
    Resolve complete registrations before canonicalizing individual components.

    Each replacement must be valid before another replacement can supersede it.
    See [RFC 5646 §4.5](https://www.rfc-editor.org/rfc/rfc5646#section-4.5).

    Args:
        record: Shared registration for the validated original identifier.

    Returns:
        The final grandfathered spelling, private-use sequence or canonical
            ordinary tag.

    Raises:
        ValueError: A preferred value is invalid or the chain revisits a tag.
    """
    seen: set[str] = set()
    while record.preferred_value is not None:
        key = record.code.lower()
        if key in seen:
            raise ValueError('IANA Preferred-Value cycle.')
        seen.add(key)
        target = record.preferred_value
        if target.startswith('x-') or target.startswith('X-'):
            return str(PrivateUseCollection._from_sequence(target))
        replacement = get_whole_tag(target)
        if replacement is None:
            parts = parse_langtag(target)
            if parts is None or not parts.is_valid:
                raise ValueError(f"Invalid preferred language tag: '{target}'.")
            return parts.render_canonical()
        if not replacement.is_valid:
            raise ValueError(f"Invalid preferred language tag: '{target}'.")
        record = replacement

    if isinstance(record, GrandfatheredTag):
        return record.code
    parts = parse_langtag(record.code)
    if parts is None:
        raise ValueError(f"Invalid redundant tag: '{record.code}'.")
    return parts.render_canonical()
