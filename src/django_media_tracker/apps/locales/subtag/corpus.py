"""
Extract observed language declarations from a saved HTML response.
"""

import argparse
import csv
from collections import Counter
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path

from django_media_tracker.apps.locales.subtag import iana


class LanguageDeclarations(HTMLParser):
    """
    Count literal language declarations by attribute and value.
    """

    def __init__(self) -> None:
        """
        Initialize an empty observation counter.
        """
        super().__init__()
        self.counts: Counter[tuple[str, str]] = Counter()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """
        Record attribute values without normalizing case or whitespace.
        """
        for name, value in attrs:
            if name in ('lang', 'xml:lang', 'hreflang') and value is not None:
                field = 'html.lang' if tag == 'html' and name == 'lang' else name
                self.counts[field, value] += 1


def export_html(path: Path, output: Path, *, source: str, capture_date: date) -> None:
    """
    Export observations with project validation results and registry provenance.
    """
    declarations = LanguageDeclarations()
    declarations.feed(path.read_text(encoding='utf-8'))
    declarations.close()
    registry_digest = sha256(iana.DEFAULT_PATH.read_bytes()).hexdigest()
    registry_date, _ = iana.read_registry_snapshot(iana.DEFAULT_PATH)
    with output.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                'observed',
                'source',
                'capture_date',
                'field',
                'count',
                'project_status',
                'canonical',
                'registry_date',
                'registry_sha256',
            )
        )
        for (field, value), count in sorted(declarations.counts.items()):
            tag = iana.LanguageTag(value)
            status = 'invalid'
            canonical = ''
            if tag.is_valid:
                status = 'valid'
                try:
                    canonical = str(tag)
                except ValueError:
                    status = 'canonicalization_error'
            writer.writerow(
                (
                    value,
                    source,
                    capture_date,
                    field,
                    count,
                    status,
                    canonical,
                    registry_date,
                    registry_digest,
                )
            )


def main() -> None:
    """
    Read one saved UTF-8 HTML capture and write its corpus CSV.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('html', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--source', required=True)
    parser.add_argument('--capture-date', required=True, type=date.fromisoformat)
    args = parser.parse_args()
    export_html(
        args.html, args.output, source=args.source, capture_date=args.capture_date
    )


if __name__ == '__main__':
    main()
