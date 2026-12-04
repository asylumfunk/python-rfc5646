"""
Combine ISO and CLDR records by their shared alphabetic script code.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from django_media_tracker.apps.locales.script import iso15924
from django_media_tracker.apps.locales.script import unicode_cldr
from django_media_tracker.apps.locales.script.common import ScriptCollection


@dataclass(frozen=True, slots=True)
class Script:
    """
    Represent a script found in either the ISO or CLDR snapshot.
    """

    code: str
    _iso15924: iso15924.ISO15924Script | None
    _unicode_cldr: unicode_cldr.UnicodeCLDRScript | None

    @property
    def name(self) -> str | None:
        """
        Prefer the ISO English name and fall back to the CLDR name.
        """
        if self._iso15924 is not None:
            return self._iso15924.name
        return self._unicode_cldr.name if self._unicode_cldr is not None else None


def _combine_scripts(
    iso_scripts: Mapping[str, iso15924.ISO15924Script] = iso15924.SCRIPTS,
    cldr_scripts: Mapping[str, unicode_cldr.UnicodeCLDRScript] = unicode_cldr.SCRIPTS,
) -> dict[str, Script]:
    """
    Match sources by code and retain codes found in only one snapshot.
    """
    return {
        code: Script(code, iso_scripts.get(code), cldr_scripts.get(code))
        for code in sorted(iso_scripts.keys() | cldr_scripts.keys())
    }


SCRIPTS = ScriptCollection(_combine_scripts)
