"""
Refresh the project's locale reference files.
"""

import csv
import html
import re
from argparse import ArgumentParser
from datetime import datetime
from datetime import timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from django_media_tracker.apps.locales import sync_files
from django_media_tracker.apps.locales.sync_files import DATASETS

README_PATH = Path(__file__).resolve().parents[2] / 'README.markdown'
README_TABLE_START = '<!-- locale-data-sources:start -->'
README_TABLE_END = '<!-- locale-data-sources:end -->'


class Command(BaseCommand):
    """
    Save fresh copies of the locale reference datasets.
    """

    help = 'Download country, language, script, and IANA registry files.'
    requires_system_checks = []

    def add_arguments(self, parser: ArgumentParser) -> None:
        """
        Allow each destination to be overridden independently.
        """
        sync_files.add_path_arguments(parser, 'Output')

    def handle(self, *args: object, **options: str | Path) -> None:
        """
        Refresh each file independently and report any failures together.
        """
        paths = sync_files.dataset_paths(options)
        if len({path.resolve() for path in paths.values()}) != len(paths):
            raise CommandError('Each locale dataset must have a distinct output path.')

        fetch = sync_files.DownloadCache()
        failures: list[str] = []
        for dataset in DATASETS:
            destination = paths[dataset.name]
            try:
                contents = dataset.load(fetch)
                try:
                    existing_contents = destination.read_bytes()
                except FileNotFoundError:
                    existing_contents = None
                if existing_contents == contents:
                    self.stdout.write(f'Unchanged {dataset.name} at {destination}')
                    continue
                destination.parent.mkdir(parents=True, exist_ok=True)
                with TemporaryDirectory(dir=destination.parent) as directory:
                    staged = Path(directory) / destination.name
                    staged.write_bytes(contents)
                    staged.replace(destination)
            except (
                OSError,
                HTTPException,
                ValueError,
                KeyError,
                TypeError,
                csv.Error,
            ) as error:
                failures.append(f'{dataset.name}: {error}')
            else:
                self.stdout.write(f'Saved {dataset.name} to {destination}')

        try:
            self._update_readme(paths, fetch.last_modified, fetch.contents)
        except (OSError, ValueError) as error:
            failures.append(f'locales README: {error}')
        if failures:
            raise CommandError('\n'.join(failures))

    def _update_readme(
        self,
        paths: dict[str, Path],
        remote_dates: dict[str, str | None],
        source_contents: dict[str, bytes],
    ) -> None:
        """
        Regenerate the marked data-source table from the dataset registry.
        """
        readme = README_PATH.read_text(encoding='utf-8')
        if readme.count(README_TABLE_START) != 1 or readme.count(README_TABLE_END) != 1:
            raise ValueError('expected one pair of locale data-source markers')
        start = readme.index(README_TABLE_START) + len(README_TABLE_START)
        end = readme.index(README_TABLE_END)
        if start > end:
            raise ValueError('locale data-source markers are out of order')

        rows = [
            '| Data source | Bundled file | Format | Encoding | Snapshot | '
            'Remote Date | Last Synced |',
            '| --- | --- | --- | --- | --- | --- | --- |',
        ]
        for dataset in DATASETS:
            path = paths[dataset.name]
            # The table describes the bundled snapshot; custom paths are used
            # only when no bundled copy exists (as in isolated command tests).
            bundled = sync_files.REFERENCE_DIRECTORY / dataset.filename
            timestamp_path = bundled if bundled.exists() else path
            modified = self._remote_date(
                dataset, remote_dates, source_contents, timestamp_path
            )
            local_time = self._local_timestamp(timestamp_path)
            file_format, encoding = dataset.format.rsplit(', ', 1)
            sources = ', '.join(
                f'[{html.escape(label)}]({url})' for label, url in dataset.sources
            )
            snapshot = dataset.snapshot
            if dataset.note_number is not None:
                snapshot = (
                    'Derived<sup><a href="#derived-snapshot-note-'
                    f'{dataset.note_number}">{dataset.note_number}</a></sup>'
                )
            rows.append(
                f'| {sources} | '
                f'[{dataset.filename}](data/{dataset.filename}) | '
                f'{file_format} | {encoding} | {snapshot} | '
                f'{modified} | {local_time} |'
            )

        license_path = sync_files.REFERENCE_DIRECTORY / 'unicode-license.txt'
        if license_path.exists():
            local_time = self._local_timestamp(license_path)
            rows.append(
                '| [Unicode data license](https://www.unicode.org/license.txt) | '
                '[unicode-license.txt](data/unicode-license.txt) | '
                'Plain text | UTF-8 | Copy<a href="#unicode-license-note">†</a> | '
                f'2026-01-05 | {local_time} |'
            )

        updated = f'{readme[:start]}\n\n' + '\n'.join(rows) + f'\n\n{readme[end:]}'
        if updated != readme:
            README_PATH.write_text(updated, encoding='utf-8')

    @staticmethod
    def _remote_date(
        dataset: sync_files.Dataset,
        remote_dates: dict[str, str | None],
        source_contents: dict[str, bytes],
        path: Path,
    ) -> str:
        """
        Return the earliest known source date or a marked local fallback.
        """
        dates = []
        for _, url in dataset.sources:
            date = remote_dates.get(url)
            if date:
                dates.append(date[:10])
            contents = source_contents.get(url)
            if contents and dataset.embedded_date_pattern:
                match = re.search(
                    dataset.embedded_date_pattern,
                    contents.decode('utf-8-sig', errors='replace'),
                )
                if match:
                    dates.append(match.group(1))
        if dates:
            return min(dates)
        if path.exists():
            timestamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            return f'{timestamp:%Y-%m-%d}<a href="#remote-date-note">*</a>'
        return ''

    @staticmethod
    def _local_timestamp(path: Path) -> str:
        """
        Format a snapshot's local write date in UTC.
        """
        try:
            timestamp = path.stat().st_mtime
        except FileNotFoundError:
            return ''
        timestamp_utc = datetime.fromtimestamp(timestamp, timezone.utc)
        return f'{timestamp_utc:%Y-%m-%d}'
