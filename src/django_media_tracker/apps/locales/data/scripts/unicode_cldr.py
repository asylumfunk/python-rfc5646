"""
Represent scripts in the synced Unicode CLDR Script Metadata CSV.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.data.scripts import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.scripts import ScriptCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'scripts_unicode-cldr-metadata.csv'


@dataclass(frozen=True, slots=True)
class UnicodeCLDRScript:
    """
    Store CLDR's script metadata, with unknown direction represented by None.
    """

    rank: str
    name: str
    code: str
    age: str
    size: str
    sample: str
    sample_code: str
    origin_country: str
    density: str
    likely_language: str
    language_code: str
    identifier_usage: str
    rtl: bool | None
    line_break_letters: bool | str
    shaping_required: bool | str
    input_method_editor: bool | str
    has_case: bool | str


def _parse_boolean(value: str) -> bool | str:
    return {
        'yes': True,
        'no': False,
    }.get(value.strip().lower(), value)


def load_scripts(path: Path = DEFAULT_PATH) -> dict[str, UnicodeCLDRScript]:
    """
    Read the official CSV, including all columns after its introductory row.
    """
    scripts: dict[str, UnicodeCLDRScript] = {}
    with path.open(encoding='utf-8-sig', newline='') as source:
        rows = csv.reader(source)
        header = next((row for row in rows if 'Script_Code' in row), None)
        if header is None:
            raise ValueError(f'No CLDR script metadata header in {path}.')
        for row in rows:
            if not any(row):
                continue
            record = dict(zip(header, row, strict=True))
            rtl = _parse_boolean(record['RTL?'])
            script = UnicodeCLDRScript(
                rank=record['WR'],
                name=record['Name'],
                code=record['Script_Code'],
                age=record['Age'],
                size=record['Size'],
                sample=record['Sample'],
                sample_code=record['Sample_Code'],
                origin_country=record['Origin Country'],
                density=record['~Density'],
                likely_language=record['Likely Language'],
                language_code=record['Lang_Code'],
                identifier_usage=record['ID Usage (UAX31)'],
                rtl=rtl if isinstance(rtl, bool) else None,
                line_break_letters=_parse_boolean(record['LB letters?']),
                shaping_required=_parse_boolean(record['Shaping Req?']),
                input_method_editor=_parse_boolean(record['IME?']),
                has_case=_parse_boolean(record['Has Case?']),
            )
            if not script.code or script.code in scripts:
                raise ValueError(
                    f'Missing or duplicate CLDR script code: {script.code!r}'
                )
            scripts[script.code] = script
    return scripts


SCRIPTS = ScriptCollection(load_scripts)
