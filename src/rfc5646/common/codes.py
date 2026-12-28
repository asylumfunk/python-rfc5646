"""
Expand alphabetic code ranges from locale reference tables.
"""

from collections.abc import Iterator
from itertools import product
from string import ascii_lowercase


def expand_alpha_range(code: str, *, width: int) -> Iterator[str]:
    """
    Yield each code in an inclusive range, or the original code for a singleton.

    Args:
        code: A single identifier or two alphabetic endpoints separated
            by `..` or `-`.
        width: Required number of ASCII letters in each endpoint.

    Yields:
        The unchanged singleton or each expanded code in alphabetic order.
        Uppercase ranges yield uppercase codes, otherwise lowercase.

    Raises:
        ValueError: A range has malformed or reversed endpoints.
    """
    delimiter = '-'
    if '..' in code:
        delimiter = '..'
    first, separator, last = code.partition(delimiter)
    if not separator:
        yield code
        return

    # Lowercasing first would turn the Kelvin sign into an ASCII letter.
    for endpoint in (
        first,
        last,
    ):
        if len(endpoint) != width or not endpoint.isascii() or not endpoint.isalpha():
            raise ValueError(f'Invalid alphabetic code range: {code}.')
    first, last = first.lower(), last.lower()
    if first > last:
        raise ValueError(f'Reversed alphabetic code range: {code}.')
    for letters in product(ascii_lowercase, repeat=width):
        candidate = ''.join(letters)
        if first <= candidate <= last:
            if code.isupper():
                candidate = candidate.upper()
            yield candidate
