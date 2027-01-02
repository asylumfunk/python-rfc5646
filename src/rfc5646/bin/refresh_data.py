"""
Refresh the project's locale reference files.
"""

import csv
import html
import json
import re
from argparse import ArgumentParser
from collections.abc import Callable
from datetime import datetime
from datetime import timezone
from hashlib import sha256
from http.client import HTTPException
from os.path import relpath
from pathlib import Path
from tempfile import TemporaryDirectory

from rfc5646.refresh import data

README_PATH = Path(__file__).resolve().parents[3] / 'LICENSES' / 'README.markdown'
README_TABLE_START = '<!-- locale-data-sources:start -->'
README_TABLE_END = '<!-- locale-data-sources:end -->'


class SnapshotRefresh:
    """
    Save fresh copies of the locale reference datasets.
    """

    def run(
        self, options: dict[str, str | Path], *, report: Callable[[str], object]
    ) -> None:
        """
        Refresh each file independently and report any failures together.
        """
        paths = data.dataset_paths(options)
        destinations = {path.resolve() for path in paths.values()}
        if len(destinations) != len(paths):
            raise ValueError('Each locale dataset must have a distinct output path.')
        checksum_path = data.REFERENCE_DIRECTORY / data.SIL_CHECKSUMS_FILENAME
        if checksum_path.resolve() in destinations:
            raise ValueError('The SIL checksum manifest is reserved for the refresh.')

        fetch = data.DownloadCache()
        failures: list[str] = []
        changed_paths: set[Path] = set()
        sil_checksums: dict[str, str] = {}
        commit_dates: dict[str, str] = {}
        for dataset in data.DATASETS:
            destination = paths[dataset.name]
            try:
                contents = dataset.load(fetch)
                try:
                    existing_contents = destination.read_bytes()
                except FileNotFoundError:
                    existing_contents = None
                changed = existing_contents != contents
                if changed:
                    self._replace_file(destination, contents)
                    changed_paths.add(destination.resolve())
                if (
                    dataset.filename in data.SIL_SNAPSHOT_FILENAMES
                    and destination.resolve()
                    == (data.REFERENCE_DIRECTORY / dataset.filename).resolve()
                ):
                    sil_checksums[dataset.filename] = sha256(contents).hexdigest()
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
                if dataset.commit_history_url:
                    _, commit_dates[dataset.name] = data.github_file_revision(
                        fetch.contents[dataset.commit_history_url]
                    )
                if changed:
                    report(f'Saved {dataset.name} to {destination}')
                else:
                    report(f'Unchanged {dataset.name} at {destination}')

        if sil_checksums:
            try:
                self._update_sil_checksums(sil_checksums)
            except (OSError, ValueError) as error:
                failures.append(f'SIL checksums: {error}')

        try:
            if README_PATH.is_file():
                self._update_readme(
                    paths,
                    fetch.last_modified,
                    fetch.contents,
                    changed_paths,
                    commit_dates,
                )
        except (OSError, ValueError) as error:
            failures.append(f'licensing README: {error}')
        if failures:
            raise ValueError('\n'.join(failures))

    @staticmethod
    def _replace_file(destination: Path, contents: bytes) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=destination.parent) as directory:
            staged = Path(directory) / destination.name
            staged.write_bytes(contents)
            staged.replace(destination)

    def _update_sil_checksums(self, downloaded: dict[str, str]) -> None:
        path = data.REFERENCE_DIRECTORY / data.SIL_CHECKSUMS_FILENAME
        if path.exists():
            previous = path.read_bytes()
        else:
            previous = b'{}'
        checksums = json.loads(previous)
        if not isinstance(checksums, dict):
            raise ValueError('expected a JSON object of SIL checksums')
        checksums.update(downloaded)
        updated = (json.dumps(checksums, indent=2, sort_keys=True) + '\n').encode()
        if updated != previous:
            self._replace_file(path, updated)

    def _update_readme(
        self,
        paths: dict[str, Path],
        remote_dates: dict[str, str | None],
        source_contents: dict[str, bytes],
        changed_paths: set[Path],
        commit_dates: dict[str, str],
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

        statuses = {}
        sync_dates = {}
        previous_remote_dates = {}
        for row in readme[start:end].splitlines():
            columns = row.strip('| ').split(' | ')
            match = re.match(r'^\| \[([^\]]+)\]\(', row)
            if match and len(columns) == 8:
                statuses[match.group(1)] = columns[5]
                sync_dates[match.group(1)] = columns[7]
                previous_remote_dates[match.group(1)] = columns[6]

        notes = {
            filename: number
            for number, filename in re.findall(
                r'^\d+\. <a id="snapshot-note-(\d+)"></a>\[([^\]]+)\]',
                readme[end:],
                flags=re.MULTILINE,
            )
        }
        rows = [
            '| Bundled file | Data source | Format | Encoding | Snapshot | '
            'Status | Remote Date | Last Synced |',
            '| --- | --- | --- | --- | --- | --- | --- | --- |',
        ]
        datasets = sorted(
            data.DATASETS,
            key=lambda dataset: (
                dataset.filename not in notes,
                int(notes.get(dataset.filename, '0')),
                dataset.filename,
            ),
        )
        for dataset in datasets:
            path = paths[dataset.name]
            # The table describes the bundled snapshot; custom paths are used
            # only when no bundled copy exists (as in isolated command tests).
            bundled = data.REFERENCE_DIRECTORY / dataset.filename
            if bundled.exists():
                timestamp_path = bundled
            else:
                timestamp_path = path
            local_time = ''
            if timestamp_path.resolve() not in changed_paths:
                local_time = sync_dates.get(dataset.filename, '')
            if not local_time:
                local_time = self._local_timestamp(timestamp_path)
            modified = self._remote_date(
                dataset, remote_dates, source_contents, local_time
            )
            if dataset.commit_history_url:
                commit_date = None
                if timestamp_path.resolve() == path.resolve():
                    commit_date = commit_dates.get(dataset.name)
                modified = (
                    commit_date
                    or previous_remote_dates.get(dataset.filename)
                    or modified
                )
            file_format, encoding = dataset.format.rsplit(', ', 1)
            sources = ', '.join(
                f'[{html.escape(label)}]({url})' for label, url in dataset.sources
            )
            snapshot = dataset.snapshot
            if note := notes.get(dataset.filename):
                snapshot += f'<sup><a href="#snapshot-note-{note}">{note}</a></sup>'
            link = Path(relpath(bundled, README_PATH.parent)).as_posix()
            status = statuses.get(dataset.filename, 'Unverified')
            rows.append(
                f'| [{dataset.filename}]({link}) | {sources} | '
                f'{file_format} | {encoding} | {snapshot} | {status} | '
                f'{modified} | {local_time} |'
            )

        updated = f'{readme[:start]}\n\n' + '\n'.join(rows) + f'\n\n{readme[end:]}'
        if updated != readme:
            README_PATH.write_text(updated, encoding='utf-8')

    @staticmethod
    def _remote_date(
        dataset: data.Dataset,
        remote_dates: dict[str, str | None],
        source_contents: dict[str, bytes],
        local_date: str,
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
        if local_date:
            return f'{local_date}<a href="#remote-date-note">*</a>'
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


def main() -> None:
    """
    Refresh snapshot files from the command line.
    """
    parser = ArgumentParser(description=__doc__)
    data.add_path_arguments(parser, 'Output')
    try:
        SnapshotRefresh().run(vars(parser.parse_args()), report=print)
    except ValueError as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
