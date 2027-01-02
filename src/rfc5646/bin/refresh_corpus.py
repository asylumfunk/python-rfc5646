"""
Export language tags from HTML, CLDR, or Firefox.

TODO: BigQuery access for the full HTTP Archive export
"""

import argparse
import csv
import json
from collections import Counter
from datetime import date
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path

from rfc5646.subtag import iana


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
                if tag == 'html' and name == 'lang':
                    field = 'html.lang'
                else:
                    field = name
                self.counts[field, value] += 1


def export_html(path: Path, output: Path, *, source: str, capture_date: date) -> None:
    """
    Export observations with project validation results and registry provenance.
    """
    declarations = LanguageDeclarations()
    declarations.feed(path.read_text(encoding='utf-8'))
    declarations.close()
    _export_counts(
        declarations.counts, output, source=source, capture_date=capture_date
    )


def export_locale_list(
    path: Path, output: Path, *, dataset: str, source: str, capture_date: date
) -> None:
    """
    Export CLDR availableLocales JSON or Firefox's one-code-per-line locale list.
    """
    contents = path.read_text(encoding='utf-8-sig')
    if dataset == 'cldr':
        try:
            locales = json.loads(contents)['availableLocales']['full']
        except (ValueError, TypeError, KeyError) as error:
            raise ValueError(f'{path}: expected CLDR availableLocales.full.') from error
        if not isinstance(locales, list) or not all(
            isinstance(locale, str) and locale for locale in locales
        ):
            raise ValueError(f'{path}: expected an array of CLDR locale strings.')
    elif dataset == 'firefox':
        locales = [
            line
            for line in map(str.strip, contents.splitlines())
            if line and not line.startswith('#')
        ]
    else:
        raise ValueError(f'Unknown locale dataset: {dataset!r}.')
    if not locales:
        raise ValueError(f'{path}: no {dataset} locales found.')
    counts = Counter((f'{dataset}.locale', locale) for locale in locales)
    _export_counts(counts, output, source=source, capture_date=capture_date)


def _export_counts(
    counts: Counter[tuple[str, str]], output: Path, *, source: str, capture_date: date
) -> None:
    registry_digest = sha256(iana.BUNDLED_REGISTRY_PATH.read_bytes()).hexdigest()
    registry_date, _ = iana.read_registry_snapshot(iana.BUNDLED_REGISTRY_PATH)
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
        for (field, value), count in sorted(counts.items()):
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
    Read one saved source and write its corpus CSV.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--format', choices=('html', 'cldr', 'firefox'), default='html')
    parser.add_argument('--source', required=True)
    parser.add_argument('--capture-date', required=True, type=date.fromisoformat)
    args = parser.parse_args()
    if args.format == 'html':
        export_html(
            args.input, args.output, source=args.source, capture_date=args.capture_date
        )
    else:
        export_locale_list(
            args.input,
            args.output,
            dataset=args.format,
            source=args.source,
            capture_date=args.capture_date,
        )


if __name__ == '__main__':
    main()
