"""
Provide language containment data from Unicode CLDR.
"""

import re
from pathlib import Path
from xml.etree import ElementTree

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language.common import LanguageCollection

CLDR_GROUPS_PATH = REFERENCE_DIRECTORY / 'language_unicode-cldr-groups.xml'


def parse_cldr_language_groups(
    contents: bytes, *, source: Path | str = 'Unicode CLDR language groups'
) -> dict[str, tuple[str, ...]]:
    """
    Index the published CLDR language containment rows by parent code.
    """
    try:
        root = ElementTree.fromstring(contents)
    except ElementTree.ParseError as error:
        raise ValueError(f'{source}: invalid CLDR language grouping XML.') from error
    groups = {}
    for element in root.findall('./languageGroups/languageGroup'):
        parent = element.get('parent', '')
        members = tuple((element.text or '').split())
        if not re.fullmatch(r'[a-z]{2,3}', parent) or not members:
            raise ValueError(f'{source}: invalid CLDR language group {parent!r}.')
        if parent in groups:
            raise ValueError(f'{source}: duplicate CLDR language group {parent!r}.')
        groups[parent] = members
    if not groups:
        raise ValueError(f'{source}: no CLDR language groups.')
    return groups


def _load_cldr_language_groups(
    path: Path = CLDR_GROUPS_PATH,
) -> dict[str, tuple[str, ...]]:
    """
    Read the bundled CLDR language containment snapshot.
    """
    return parse_cldr_language_groups(path.read_bytes(), source=path)


LANGUAGES = LanguageCollection(_load_cldr_language_groups)
