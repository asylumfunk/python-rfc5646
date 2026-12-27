"""
Link primary language subtags to exact ISO 639 assignments and retirements.

Attributes:
    _ASW: Supplemental assignment missing from the bundled ISO tables.
"""

from __future__ import annotations

from dataclasses import dataclass

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import _Subtag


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


class LanguageSubtag(_Subtag):
    """
    Represent a primary language subtag.
    """

    __slots__ = ()
    type = 'language'

    @property
    def language(
        self,
    ) -> (
        iso639_1.ISO6391Language
        | iso639_2.ISO6392Language
        | iso639_3.ISO6393Language
        | iso639_5.ISO6395LanguageGroup
        | iso639_1.ISO6391Retirement
        | iso639_2.ISO6392Retirement
        | iso639_3.ISO6393Retirement
        | ISO639SupplementalLanguage
    ):
        """
        Return the ISO 639 record for the original primary subtag.
        """
        code = self.code.lower()
        if len(code) == 2:
            sources = (
                iso639_1.LANGUAGES,
                iso639_1.RETIREMENTS,
            )
        elif len(code) == 3:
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
            record = source.get(code)
            if record is not None and record.code == code:
                return record
        if code == _ASW.code:
            return _ASW
        raise ValueError(f'No ISO 639 language record for {self.code}.')


def _validate_language(entry: LanguageSubtag) -> None:
    """
    Check the ISO reference while indexing a primary language record.

    Args:
        entry: Primary language record from the bundled registry.

    Raises:
        ValueError: If the original identifier has no exact ISO reference.
    """
    try:
        entry.language
    except ValueError as error:
        raise ValueError(f'{BUNDLED_REGISTRY_PATH}: {error}') from error
