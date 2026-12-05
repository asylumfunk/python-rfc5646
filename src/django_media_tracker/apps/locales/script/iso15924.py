"""
Represent scripts in the synced ISO 15924 code list.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common.codes import expand_alpha_range
from django_media_tracker.apps.locales.script.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.script.common import ScriptCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'scripts_iso-15924.txt'


@dataclass(frozen=True, slots=True)
class ISO15924Script:
    """
    Store the attributes published for one ISO 15924 script code.
    """

    code: str
    _numeric: str
    name: str
    _property_value_alias: str
    _unicode_version: str
    _date: str


def load_scripts(path: Path = DEFAULT_PATH) -> dict[str, ISO15924Script]:
    """
    Load scripts by alphabetic code and fill gaps in the private-use range.
    """
    scripts = parse_scripts(path.read_text(encoding='utf-8-sig'), source=path)
    for numeric, suffix in enumerate(expand_alpha_range('aa..bx', width=2), start=900):
        code = f'Qa{suffix}'
        if code not in scripts:
            scripts[code] = ISO15924Script(
                code=code,
                _numeric=str(numeric),
                name='Reserved for private use',
                _property_value_alias='',
                _unicode_version='',
                _date='2004-05-29',
            )
    return scripts


def parse_scripts(
    text: str, *, source: Path | str = 'ISO 15924'
) -> dict[str, ISO15924Script]:
    """
    Parse the publisher's semicolon-delimited list and skip comment lines.
    """
    scripts: dict[str, ISO15924Script] = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or line.startswith('#'):
            continue
        columns = line.split(';')
        if len(columns) != 7 or not columns[0]:
            raise ValueError(
                f'{source}: invalid ISO 15924 record on line {line_number}.'
            )
        code, numeric, name, _, alias, version, date = columns
        script = ISO15924Script(code, numeric, name, alias, version, date)
        if script.code in scripts:
            raise ValueError(f'Duplicate ISO 15924 script code: {script.code}')
        scripts[script.code] = script
    if not scripts:
        raise ValueError(f'{source}: no ISO 15924 script records.')
    return scripts


SCRIPTS = ScriptCollection(load_scripts)
