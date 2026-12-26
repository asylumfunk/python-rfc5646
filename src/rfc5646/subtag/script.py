"""
Load IANA script subtags and link them to ISO 15924 records.
"""

import re

from rfc5646.common.codes import expand_alpha_range
from rfc5646.script import iso15924
from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import Registry
from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import RegistryRecord
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag

SCRIPT_SYNTAX = r'[a-z]{4}'
_SCRIPT_PATTERN = re.compile(SCRIPT_SYNTAX, re.ASCII | re.IGNORECASE)


class ScriptSubtag(_Subtag):
    """
    Represent a script subtag.
    """

    __slots__ = ()
    type = 'script'

    @property
    def reference(self) -> iso15924.ISO15924Script:
        """
        Resolve the original script without following IANA preferred values.

        Returns:
            The ISO 15924 record matching the code in any ASCII letter case.

        Raises:
            ValueError: The code is malformed or lacks an ISO 15924 record.
        """
        if _SCRIPT_PATTERN.fullmatch(self.code):
            record = iso15924.SCRIPTS.get(self.code)
            if record is not None:
                return record
        raise ValueError(f'script subtag {self.code} has no ISO 15924 record.')


def _load_scripts() -> Registry:
    """
    Expand private-use ranges and reject overlapping IANA script codes.

    Returns:
        A registry containing individual script codes and their metadata.

    Raises:
        ValueError: A range is reversed or codes overlap.
    """
    scripts: dict[str, RegistryRecord] = {}
    seen: set[str] = set()
    for code, fields in _load_bundled_registry().get('script', {}).items():
        for expanded in expand_alpha_range(code, width=4):
            entry_code = expanded.title() if expanded != code else code
            key = entry_code.lower()
            if key in seen:
                raise ValueError(
                    f'{BUNDLED_REGISTRY_PATH}: duplicate script registry record '
                    f'{entry_code}.'
                )
            seen.add(key)
            entry = fields
            if entry_code != code:
                entry = dict(
                    fields,
                    Subtag=[
                        entry_code,
                    ],
                )
            scripts[entry_code] = entry
    return {
        'script': scripts,
    }


def _validate_script(entry: ScriptSubtag) -> None:
    """
    Verify the ISO 15924 link before caching a bundled script.

    Args:
        entry: Individual script record from the IANA snapshot.

    Raises:
        ValueError: The script cannot be resolved, including the source path.
    """
    try:
        entry.reference
    except ValueError as error:
        raise ValueError(f'{BUNDLED_REGISTRY_PATH}: {error}') from error


SCRIPTS = RegistryCollection(_load_scripts, ScriptSubtag, validate=_validate_script)


def preferred_script_code(code: str) -> str:
    """
    Follow IANA preferred values for a script.

    Args:
        code: Script code in any ASCII letter case.

    Returns:
        The final replacement in registry spelling, or the input unchanged
            when there is no replacement.

    Raises:
        ValueError: The preferred values form a cycle.
    """
    return _preferred_code(code, SCRIPTS)
