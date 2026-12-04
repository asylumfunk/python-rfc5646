"""
Represent scripts in the synced Unicode CLDR Script Metadata CSV.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from django_media_tracker.apps.locales.script.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.script.common import ScriptCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'scripts_unicode-cldr-metadata.csv'


@dataclass(frozen=True, slots=True)
class UnicodeCLDRScript:
    """
    Store CLDR's script metadata, with unrecognized flags represented by None.
    """

    _rank: str
    name: str
    code: str
    _age: str
    _size: str
    _sample: str
    _sample_code: str
    _origin_country: str
    _density: str
    _likely_language: str
    _language_code: str
    _identifier_usage: str
    _rtl: bool | None
    _line_break_letters: bool | None
    _shaping_required: bool | Literal['min'] | None
    _input_method_editor: bool | None
    _has_case: bool | None


def _parse_boolean(value: str) -> bool | None:
    return {
        'yes': True,
        'no': False,
    }.get(value.strip().lower())


def _load_scripts(path: Path = DEFAULT_PATH) -> dict[str, UnicodeCLDRScript]:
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
            shaping_required = record['Shaping Req?'].strip().lower()
            if shaping_required != 'min':
                shaping_required = _parse_boolean(shaping_required)
            script = UnicodeCLDRScript(
                _rank=record['WR'],
                name=record['Name'],
                code=record['Script_Code'],
                _age=record['Age'],
                _size=record['Size'],
                _sample=record['Sample'],
                _sample_code=record['Sample_Code'],
                _origin_country=record['Origin Country'],
                _density=record['~Density'],
                _likely_language=record['Likely Language'],
                _language_code=record['Lang_Code'],
                _identifier_usage=record['ID Usage (UAX31)'],
                _rtl=_parse_boolean(record['RTL?']),
                _line_break_letters=_parse_boolean(record['LB letters?']),
                _shaping_required=shaping_required,
                _input_method_editor=_parse_boolean(record['IME?']),
                _has_case=_parse_boolean(record['Has Case?']),
            )
            if not script.code or script.code in scripts:
                raise ValueError(
                    f'Missing or duplicate CLDR script code: {script.code!r}'
                )
            scripts[script.code] = script
    return scripts


SCRIPTS = ScriptCollection(_load_scripts)
