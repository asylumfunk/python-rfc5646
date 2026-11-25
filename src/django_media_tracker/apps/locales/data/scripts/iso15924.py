"""
Represent scripts in the synced ISO 15924 code list.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.data.scripts import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.scripts import ScriptCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'scripts_iso-15924.json'


@dataclass(frozen=True, slots=True)
class ISO15924Script:
    """
    Store the attributes published for one ISO 15924 script code.
    """

    code: str
    numeric: str
    name_en: str
    name_fr: str
    property_value_alias: str
    unicode_version: str
    date: str


def load_scripts(path: Path = DEFAULT_PATH) -> dict[str, ISO15924Script]:
    """
    Read the synced ISO 15924 JSON and index all scripts by alphabetic code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['scripts']
    scripts: dict[str, ISO15924Script] = {}
    for record in records:
        script = ISO15924Script(**record)
        if script.code in scripts:
            raise ValueError(f'Duplicate ISO 15924 script code: {script.code}')
        scripts[script.code] = script
    return scripts


SCRIPTS = ScriptCollection(load_scripts)
