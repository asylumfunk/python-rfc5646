"""
Represent languages and groups in the bundled ISO 639-2 snapshot.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import index_language_records
from django_media_tracker.apps.locales.language import iso639_3
from django_media_tracker.apps.locales.language import iso639_5

SNAPSHOT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2.txt'
DEFAULT_PATH = SNAPSHOT_PATH


@dataclass(frozen=True, slots=True)
class ISO6392Language:
    """
    Store an ISO 639-2 entry with its bibliographic and terminological codes.
    """

    _alpha2: str | None
    _alpha3b: str
    _alpha3t: str
    name: str

    @property
    def code(self) -> str:
        """
        Return the ISO 639-2 terminological code.
        """
        return self._alpha3t

    @property
    def group_type(self) -> iso639_5.LanguageGroupType | None:
        """
        Resolve the ISO 639-5 group classification for a matching macrolanguage.
        """
        language = iso639_3.LANGUAGES.get(self.code)
        if (
            language is None
            or language.scope is not iso639_3.LanguageScope.MACROLANGUAGE
        ):
            return None
        group = iso639_5.LANGUAGES.get(self.code)
        return group._iso639_2_group_type if group is not None else None


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6392Language]:
    """
    Read ISO 639-2 records from the publisher's pipe-delimited snapshot.
    """
    return parse_languages(path.read_text(encoding='utf-8-sig'), source=path)


def parse_languages(
    text: str, *, source: Path | str = 'ISO 639-2'
) -> dict[str, ISO6392Language]:
    """
    Parse and index the publisher's pipe-delimited code list.
    """
    rows = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        columns = line.split('|')
        if len(columns) != 5:
            raise ValueError(f'{source}: expected five columns on line {line_number}.')
        bibliographic, terminological, alpha2, name, _ = columns
        rows.append(
            {
                '_alpha2': alpha2 or None,
                '_alpha3b': bibliographic,
                '_alpha3t': terminological or bibliographic,
                'name': name,
            },
        )
    if not rows:
        raise ValueError(f'{source}: no ISO 639-2 language records.')
    return index_language_records(
        rows,
        ISO6392Language,
        '_alpha3t',
        source,
        alias_fields=('_alpha3b',),
    )


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language._alpha2,
        language._alpha3b,
    ),
)
