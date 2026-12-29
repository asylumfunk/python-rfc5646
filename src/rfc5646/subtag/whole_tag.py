"""
Expose IANA records for complete language tags.

[RFC 5646 §2.2.8](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.8)
distinguishes grandfathered tags from redundant registrations that can
also be interpreted as ordinary sequences of subtags. Both collections
index complete identifiers without regard to ASCII case on first use.

Attributes:
    GRANDFATHERED: Shared collection of grandfathered registrations.
    REDUNDANT: Shared collection of redundant registrations.
"""

from dataclasses import dataclass
from datetime import date

from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import RegistryEntry
from rfc5646.subtag._registry import _load_bundled_registry


@dataclass(frozen=True, slots=True)
class WholeTag(RegistryEntry):
    """
    Represent an immutable whole-tag candidate or registry record.

    Construct `GrandfatheredTag(code)` or `RedundantTag(code)` to preserve
    the supplied spelling without validation or registry access. Use
    `get_whole_tag(code)` for the shared record and its metadata.

    Attributes:
        type: Either `'grandfathered'` or `'redundant'`.
        code: Complete identifier in its original or registered spelling.
        tag: Alias for `code` using the registry's field name.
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
    """

    descriptions: tuple[str, ...] = ()
    added: date | None = None

    @property
    def tag(self) -> str:
        """
        Return the identifier using the registry's `Tag` field name.

        Returns:
            The complete identifier with its stored casing and separators.
        """
        return self.code


class GrandfatheredTag(WholeTag):
    """
    Represent a grandfathered language tag.
    """

    __slots__ = ()
    type = 'grandfathered'


class RedundantTag(WholeTag):
    """
    Represent a redundant language tag.
    """

    __slots__ = ()
    type = 'redundant'


GRANDFATHERED = RegistryCollection(_load_bundled_registry, GrandfatheredTag)
REDUNDANT = RegistryCollection(_load_bundled_registry, RedundantTag)


def get_whole_tag(code: str) -> GrandfatheredTag | RedundantTag | None:
    """
    Look up a complete identifier without following preferred values.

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
    """
    if not code.isascii():
        return None
    return GRANDFATHERED.get(code) or REDUNDANT.get(code)
