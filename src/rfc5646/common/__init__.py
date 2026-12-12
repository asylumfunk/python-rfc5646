"""
Provide shared paths for the bundled locale reference data.
"""

from pathlib import Path

REFERENCE_DIRECTORY = Path(__file__).resolve().parents[1] / 'data'
