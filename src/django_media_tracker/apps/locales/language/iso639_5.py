"""
Represent language groups and families in the bundled ISO 639-5 snapshot.
"""

import csv
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import iso639_3
from django_media_tracker.apps.locales.language import unicode_cldr
from django_media_tracker.apps.locales.language.common import LanguageCollection
from django_media_tracker.apps.locales.language.common import index_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-5.csv'

# CLDR omits these two ISO groups. The Library of Congress lists the Bihari
# languages as narrower subject headings, and Glottolog groups Armenian
# varieties under Armenic. The ISO hierarchy supplies the children of crp.
# https://www.loc.gov/aba/publications/Archived-LCSH39/B.pdf#page=202
# https://glottolog.org/resource/languoid/id/arme1241
_SUPPLEMENTAL_MEMBERS = {
    'bih': (
        'anp',  # Angika
        'bho',  # Bhojpuri
        'kyw',  # Kudmali
        'mag',  # Magahi
        'mai',  # Maithili
        'tdb',  # Panchpargania
        'vjk',  # Bajjika
    ),
    'hyx': (
        'axm',  # Middle Armenian
        'hye',  # Armenian
        'hyw',  # Western Armenian
        'xcl',  # Classical Armenian
    ),
}


class LanguageGroupType(StrEnum):
    """
    Identify the group classifications used by ISO 639-2.
    """

    LANGUAGE_GROUP = 'L'
    REMAINDER_GROUP = 'R'


@dataclass(frozen=True, slots=True)
class ISO6395LanguageGroup:
    """
    Store a language group or family and its published hierarchy and footnote.
    """

    _alpha3: str
    name: str
    _iso639_2_group_type: LanguageGroupType | None
    _hierarchy: str
    _notes: str

    @property
    def code(self) -> str:
        """
        Return the ISO 639-5 alpha-3 code.
        """
        return self._alpha3

    @property
    def parent(self) -> 'ISO6395LanguageGroup | None':
        """
        Resolve the last ancestor in the published hierarchy path.
        """
        ancestors = self._hierarchy.split(' : ')
        # The published path ends with this group's own code.
        if ancestors[-1] == self.code:
            ancestors.pop()
        return LANGUAGES.get(ancestors[-1]) if ancestors else None

    @property
    def children(self) -> 'tuple[ISO6395LanguageGroup, ...]':
        """
        Return this group's immediate children in snapshot order.
        """
        return tuple(group for group in LANGUAGES.values() if group.parent == self)

    @property
    def members(self) -> tuple[iso639_3.ISO6393Language, ...]:
        """
        Enumerate known individual ISO 639-3 members by code.
        """
        pending = [self.code]
        seen: set[str] = set()
        members: dict[str, iso639_3.ISO6393Language] = {}
        while pending:
            code = pending.pop()
            if code in seen:
                continue
            seen.add(code)

            if (group := LANGUAGES.get(code)) is not None:
                pending.extend(child.code for child in group.children)
            # Use the ISO hierarchy for relationships between ISO group codes.
            pending.extend(
                member
                for member in unicode_cldr.LANGUAGES.get(
                    code, _SUPPLEMENTAL_MEMBERS.get(code, ())
                )
                if member not in LANGUAGES
            )

            if (language := iso639_3.LANGUAGES.get(code)) is not None:
                if language._scope is iso639_3.LanguageScope.INDIVIDUAL:
                    members[language.code] = language
                elif language._scope is iso639_3.LanguageScope.MACROLANGUAGE:
                    pending.extend(member.code for member in language.members)
        return tuple(members[code] for code in sorted(members))


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6395LanguageGroup]:
    """
    Read groups by alpha-3 code and keep the first line of each footnote.
    """
    with path.open(encoding='utf-8', newline='') as source:
        records = list(csv.DictReader(source))
    group_types = {
        '': None,
        'language group': LanguageGroupType.LANGUAGE_GROUP,
        'remainder group': LanguageGroupType.REMAINDER_GROUP,
    }
    rows = (
        {
            '_alpha3': record['alpha3'],
            'name': record['name_en'],
            '_iso639_2_group_type': group_types[
                record['iso_639_2'].partition('\n')[0].strip()
            ],
            '_hierarchy': record['hierarchy'],
            '_notes': next(iter(record['footnote'].splitlines()), ''),
        }
        for record in records
    )
    return index_language_records(rows, ISO6395LanguageGroup, '_alpha3', path)


LANGUAGES = LanguageCollection(load_languages)
