"""
Provide extended language records from the IANA Language Subtag Registry.

Attributes:
    EXTLANGS: Shared extended language registrations loaded on first use.
"""

from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _Subtag


class ExtlangSubtag(_Subtag):
    """
    Represent an extended language subtag.
    """

    __slots__ = ()
    type = 'extlang'


EXTLANGS = RegistryCollection(_load_bundled_registry, ExtlangSubtag)
