"""
Load IANA script subtags and link them to ISO 15924 records.
"""

from rfc5646.common.codes import expand_alpha_range
from rfc5646.script import iso15924
from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import Registry
from rfc5646.subtag._registry import RegistryRecord
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _Subtag


class ScriptSubtag(_Subtag):
    """
    Represent a script subtag.
    """

    __slots__ = ()
    type = 'script'

    @property
    def iso_script(self) -> iso15924.ISO15924Script:
        """
        Return the ISO 15924 record for this subtag.
        """
        return iso15924.SCRIPTS[self.subtag]


def _load_scripts() -> Registry:
    """
    Expand private-use ranges and check the resulting IANA script records.

    Returns:
        A registry containing individual script codes and their metadata.

    Raises:
        ValueError: A range is reversed, codes overlap or a script has no
            corresponding ISO 15924 record.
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
            if entry_code not in iso15924.SCRIPTS:
                raise ValueError(
                    f'{BUNDLED_REGISTRY_PATH}: script subtag {entry_code} '
                    'has no ISO 15924 record.'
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
