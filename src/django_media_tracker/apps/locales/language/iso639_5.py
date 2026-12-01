"""
Represent language groups and families in the bundled ISO 639-5 snapshot.
"""

import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language.common import LanguageCollection
from django_media_tracker.apps.locales.language.common import index_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-5.json'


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


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6395LanguageGroup]:
    """
    Read groups by alpha-3 code and keep the first line of each footnote.
    """
    snapshot = json.loads(path.read_text(encoding='utf-8'))
    group_types = {
        '': None,
        'language group': LanguageGroupType.LANGUAGE_GROUP,
        'remainder group': LanguageGroupType.REMAINDER_GROUP,
    }
    footnotes = {
        note_id.rsplit('-', 1)[-1].lower(): next(iter(text.splitlines()), '')
        for note_id, text in snapshot.get('notes', {}).items()
    }
    rows = (
        {
            '_alpha3': record['alpha3'],
            'name': record['name_en'],
            '_iso639_2_group_type': group_types[
                record['iso_639_2'].partition('\n')[0].strip()
            ],
            '_hierarchy': record['hierarchy'],
            '_notes': footnotes[letter.lower()]
            if (letter := record['notes'].strip())
            else '',
        }
        for record in snapshot['languages']
    )
    return index_language_records(rows, ISO6395LanguageGroup, '_alpha3', path)


LANGUAGES = LanguageCollection(load_languages)
