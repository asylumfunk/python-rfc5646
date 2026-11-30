"""
Expose read-only, code-indexed script collections from reference files.
"""

from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from functools import cached_property
from typing import Generic
from typing import TypeVar

from django_media_tracker.apps.locales.common import (
    REFERENCE_DIRECTORY as REFERENCE_DIRECTORY,
)

ScriptT = TypeVar('ScriptT')


class ScriptCollection(Mapping[str, ScriptT], Generic[ScriptT]):
    """
    Load a script snapshot on first access and look up codes case-insensitively.
    """

    def __init__(self, load: Callable[[], Mapping[str, ScriptT]]) -> None:
        """
        Defer reading the snapshot until the collection is used.
        """
        self._load = load

    @cached_property
    def _scripts(self) -> Mapping[str, ScriptT]:
        return self._load()

    def __getitem__(self, code: str) -> ScriptT:
        """
        Fetch a script by its alphabetic code.
        """
        return self._scripts[code.title()]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over script codes in snapshot order.
        """
        return iter(self._scripts)

    def __len__(self) -> int:
        """
        Return the number of scripts in the snapshot.
        """
        return len(self._scripts)
