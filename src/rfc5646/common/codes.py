"""
Expand alphabetic code ranges from locale reference tables.
"""

import re
from collections.abc import Iterator
from itertools import product
from string import ascii_lowercase


def expand_alpha_range(code: str, *, width: int) -> Iterator[str]:
    """
    Yield each code in an inclusive range, or the original code for a singleton.
    """
    bounds = re.fullmatch(
        rf'([a-z]{{{width}}})(?:\.\.|-)([a-z]{{{width}}})', code.lower()
    )
    if bounds is None:
        yield code
        return

    first, last = bounds.groups()
    if first > last:
        raise ValueError(f'Reversed alphabetic code range: {code}.')
    for letters in product(ascii_lowercase, repeat=width):
        candidate = ''.join(letters)
        if first <= candidate <= last:
            yield candidate.upper() if code.isupper() else candidate
