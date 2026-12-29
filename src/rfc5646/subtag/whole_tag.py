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

from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import RegistryEntry
from rfc5646.subtag._registry import _load_bundled_registry


class WholeTag(RegistryEntry):
    """
    Represent a grandfathered or redundant tag as a single registry record.

    The identifier covers the entire tag. Fields specific to individual
    subtags retain their empty defaults.

    Attributes:
        type: Either `'grandfathered'` or `'redundant'`.
        code: Complete registered tag.
        tag: Alias for `code` using the registry's field name.
        descriptions: Descriptions in registry order.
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
        >>> whole_tag.GRANDFATHERED['I-KLINGON'].tag
        'i-klingon'
    """

    __slots__ = ()

    @property
    def tag(self) -> str:
        """
        Return the record's `Tag` value.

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
