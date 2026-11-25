"""
Combine ISO and CLDR records by their shared alphabetic script code.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import fields

from django_media_tracker.apps.locales.data.scripts import ScriptCollection
from django_media_tracker.apps.locales.data.scripts import iso15924
from django_media_tracker.apps.locales.data.scripts import unicode_cldr

ISO_FIELDS = frozenset(field.name for field in fields(iso15924.ISO15924Script))
CLDR_FIELDS = frozenset(field.name for field in fields(unicode_cldr.UnicodeCLDRScript))


@dataclass(frozen=True, slots=True)
class Script:
    """
    Proxy the attributes of a script's ISO and CLDR records.
    """

    code: str
    iso15924: iso15924.ISO15924Script | None
    unicode_cldr: unicode_cldr.UnicodeCLDRScript | None

    @property
    def name(self) -> str | None:
        """
        Prefer the ISO English name and fall back to the CLDR name.
        """
        if self.iso15924 is not None:
            return self.iso15924.name_en
        return self.unicode_cldr.name if self.unicode_cldr is not None else None

    def __getattr__(self, name: str) -> object:
        """
        Delegate known fields and return None when their source has no record.
        """
        if name in ISO_FIELDS:
            return getattr(self.iso15924, name, None)
        if name in CLDR_FIELDS:
            return getattr(self.unicode_cldr, name, None)
        raise AttributeError(name)


def combine_scripts(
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


SCRIPTS = ScriptCollection(combine_scripts)
