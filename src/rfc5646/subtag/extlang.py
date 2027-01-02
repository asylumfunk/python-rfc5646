"""
Provide extended language records from the IANA Language Subtag Registry.

Attributes:
    EXTLANGS: Shared extended language registrations loaded on first use.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _Subtag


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
        if len(code) == 3 and code.isascii() and code.isalpha():
            entry = EXTLANGS.get(code)
            if entry is not None:
                return entry
        return cls(code)


EXTLANGS = RegistryCollection(_load_bundled_registry, ExtlangSubtag)
