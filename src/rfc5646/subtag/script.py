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

    @classmethod
    def _from_code(cls, code: str) -> 'ScriptSubtag':
        """
        Resolve an explicit script without following preferred values.

        Args:
            code: Script in its original spelling, including invalid input.

        Returns:
            The shared registry record or a candidate without metadata.
        """
        if _SCRIPT_PATTERN.fullmatch(code):
            entry = SCRIPTS.get(code)
            if entry is not None:
                return entry
        return cls(code, (), None)

    @property
    def is_well_formed(self) -> bool:
        """
        Check script syntax without consulting the registry.

        Returns:
            True for exactly four ASCII letters in any case.
        """
        return _SCRIPT_PATTERN.fullmatch(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Check script syntax and IANA registration.

        Returns:
            True for well-formed registered scripts, including private-use codes.
        """
        return self.is_well_formed and self.code in SCRIPTS

    @property
    def canonical_code(self) -> str:
        """
        Follow preferred values without requiring registration.

        Returns:
            The final replacement or original code in title case.

        Raises:
            ValueError: The preferred values form a cycle.
        """
        return preferred_script_code(self.code).title()

    def __str__(self) -> str:
        """
        Render a valid script independently of the enclosing language tag.

        Returns:
            The canonical script code, even if the tag suppresses it.

        Raises:
            ValueError: The script is invalid or preferred values form a cycle.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid script subtag {self.code!r}.')
        return self.canonical_code

    @property
    def reference(self) -> iso15924.ISO15924Script:
        """
        Resolve the original script without following IANA preferred values.

        Returns:
            The ISO 15924 record matching the code in any ASCII letter case.

        Raises:
            ValueError: The code is malformed or lacks an ISO 15924 record.
        """
        if self.is_well_formed:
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
        ValueError: An identifier contains non-ASCII characters, a range is
            reversed or codes overlap.
    """
    scripts: dict[str, RegistryRecord] = {}
    seen: set[str] = set()
    for code, fields in _load_bundled_registry().get('script', {}).items():
        # Range expansion lowercases its input, which can hide Unicode lookalikes.
        if not code.isascii():
            raise ValueError(
                f'{BUNDLED_REGISTRY_PATH}: non-ASCII script identifier {code!r}.'
            )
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
