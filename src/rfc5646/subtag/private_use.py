"""
Handle private use in complete language tags and explicit components.

Attributes:
    PRIVATE_USE_SYNTAX: Lowercase pattern for a private-use sequence,
        including its introducing singleton.
    PRIVATE_USE_TAG: Compiled pattern for a private-use-only tag.
"""

import re
from collections.abc import Sequence

PRIVATE_USE_SYNTAX = r'x(?:-[a-z0-9]{1,8})+'
PRIVATE_USE_TAG = re.compile(PRIVATE_USE_SYNTAX)


def build_private_use_suffix(codes: Sequence[str]) -> str:
    """
    Assemble the private-use suffix before validating the complete tag.

    Args:
        codes: Original spellings in tag order, excluding the singleton.

    Returns:
        The suffix including the leading hyphen, or an empty string
            when no codes were supplied.
    """
    return '-x-' + '-'.join(codes) if codes else ''


def has_private_use_boundaries(codes: Sequence[str]) -> bool:
    """
    Check that joining explicit codes preserves their boundaries.

    Args:
        codes: Original private-use arguments in tag order.

    Returns:
        True if each argument is nonempty and contains no hyphens.
            The tag grammar checks the remaining syntax.
    """
    return all(value and '-' not in value for value in codes)
