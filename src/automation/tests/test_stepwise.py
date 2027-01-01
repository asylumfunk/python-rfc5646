"""
Exercise issue context collection against disposable Git checkouts.
"""

import subprocess
from contextlib import chdir
from contextlib import redirect_stderr
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from automation import git
from automation import stepwise


class ContextTests(TestCase):
    """
    Compare reports with known plan, progress and Git state.

    Attributes:
        root: Disposable issue directory.
        progress: Current workflow fixture as TOML text.
        plan: Ordered plan with a non-executable group.
    """

    def setUp(self) -> None:
        """
        Create a clean checkout with one pending and one verified step.
        """
        self.enterContext(chdir(self.enterContext(TemporaryDirectory())))
        git.run_bytes('init', '-q', '-b', 'work')
        Path('.gitignore').write_text('/var/\n', encoding='utf-8')
        git.run_bytes('add', '.gitignore')
        git.run_bytes(
            '-c',
            'user.name=Test',
            '-c',
            'user.email=test@example.com',
            'commit',
            '-qm',
            'baseline',
        )
        self.root = Path('var/issues/12')
        for folder in ('verification', 'commits'):
            (self.root / folder).mkdir(parents=True)
        (self.root / 'verification/4.2.log').touch()
        (self.root / 'commits/4.2.txt').touch()
        self.plan = """## Shared checks
Run the suite.
### 4. Group
#### 4.2. First
##### Verification
Legacy verification instructions.
#### 4.10 — Second
Requires 4.2.
"""
        self.progress = f"""issue = 12
branch = 'work'
status = 'awaiting-review'
current_step = '4.2'
next_step = '4.10'
[checkpoint]
revision = '{git.read_revision('rev-parse', 'HEAD')}'
working_tree = 'clean'
[steps.'4.2']
status = 'verified'
draft = 'commits/4.2.txt'
[steps.'4.2'.verification]
profile = 'unit'
log = 'verification/4.2.log'
[steps.'4.10']
status = 'pending'
depends_on = ['4.2']
scope = 'component'
"""
        self.write_progress(self.progress)
        (self.root / 'plan.markdown').write_text(self.plan, encoding='utf-8')

    def write_progress(self, text: str) -> None:
        """
        Replace the disposable record with the supplied TOML text.

        Args:
            text: Valid or intentionally broken fixture.
        """
        (self.root / 'progress.toml').write_text(text, encoding='utf-8')

    def snapshot(self) -> dict[Path, tuple[bytes, int]]:
        """
        Return contents and modification times, including Git's index.
        """
        return {
            path: (path.read_bytes(), path.stat().st_mtime_ns)
            for path in Path.cwd().rglob('*')
            if path.is_file()
        }

    def test_clean_context(self) -> None:
        """
        Report the next step with its evidence without touching any file.
        """
        before = self.snapshot()
        output = StringIO()
        with redirect_stdout(output):
            result = stepwise.main(['context', '12'])
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(result, 0)
        for fact in (
            'Working tree: clean',
            'Selected: 4.10 (pending)',
            'Previous: 4.2 (verified)',
            'Prerequisite: 4.2 (verified)',
            'Planned scope: component',
            'Run the suite.',
            'Requires 4.2.',
        ):
            self.assertIn(fact, output.getvalue())
        self.assertNotIn('Legacy verification', output.getvalue())

    def test_fenced_headings_preserve_step_instructions(self) -> None:
        """
        Retain a Markdown example and the review instructions after it.
        """
        example = """```markdown
## Example
```
Verify the result and stop for review."""
        plan = self.plan.replace('Legacy verification instructions.', example)
        (self.root / 'plan.markdown').write_text(plan, encoding='utf-8')
        before = self.snapshot()
        context = stepwise.collect_context(12, '4.2')
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(context.recovery)
        self.assertIn(example, context.render())
        self.assertIn('Following in plan: 4.10', context.render())
        self.assertNotIn('Requires 4.2.', context.render())

    def test_fence_boundaries_in_shared_checks(self) -> None:
        """
        Ignore apparent steps and shared checks until a matching closer.
        """
        path = self.root / 'plan.markdown'
        markers = {
            '`': '~',
            '~': '`',
        }
        for marker, other in markers.items():
            with self.subTest(marker=marker):
                example = f"""   {marker * 4}markdown
{marker * 3}
## 9. Short closer
{other * 4}
## Shared checks
{marker * 4} trailing text
#### 4.2. Duplicate
    {marker * 4}
## Still fenced
  {marker * 5}\t
Run the suite."""
                plan = self.plan.replace('Run the suite.', example)
                path.write_text(plan, encoding='utf-8')
                context = stepwise.collect_context(12)
                self.assertFalse(context.recovery)
                self.assertIn(example, context.render())
                self.assertIn('Selected: 4.10 (pending)', context.render())
                self.assertEqual(context.render().count('## Shared checks'), 2)

    def test_unclosed_fence_continues_to_end(self) -> None:
        """
        Keep apparent later headings inside an unfinished example.
        """
        example = '~~~\n## Example\n#### 5. Still code'
        path = self.root / 'plan.markdown'
        path.write_text(self.plan + example, encoding='utf-8')
        context = stepwise.collect_context(12)
        self.assertFalse(context.recovery)
        self.assertTrue(context.render().endswith(example))

    def test_invalid_fence_openers_leave_headings_visible(self) -> None:
        """
        Reject excessive indentation, short runs and backticks in backtick info.
        """
        path = self.root / 'plan.markdown'
        for line in ('    ~~~', '``', '```lang`name'):
            with self.subTest(line=line):
                path.write_text(line + '\n' + self.plan, encoding='utf-8')
                context = stepwise.collect_context(12)
                self.assertFalse(context.recovery)
                self.assertIn('Selected: 4.10 (pending)', context.render())

    def test_legacy_exact_selection(self) -> None:
        """
        Preserve exact IDs and prose checks when a checkpoint is absent.
        """
        self.write_progress(
            self.progress.split('[checkpoint]')[0]
            + self.progress[self.progress.index('[steps.') :]
        )
        before = self.snapshot()
        output = StringIO()
        with redirect_stdout(output):
            result = stepwise.main(['context', '12', '--step', '4.2'])
        self.assertEqual(result, 1)
        self.assertEqual(self.snapshot(), before)
        self.assertIn('Missing checkpoint', output.getvalue())
        self.assertIn('Legacy verification', output.getvalue())
        self.assertIn('Recorded profile: unit', output.getvalue())
        self.assertIn('Following in plan: 4.10', output.getvalue())
        self.assertNotIn('Requires 4.2.', output.getvalue())
        for key in ('4', '4.1', '4.20'):
            with self.subTest(key=key):
                report = stepwise.collect_context(12, key).render()
                self.assertIn('Unknown or incomplete step', report)
                self.assertNotIn('Selected:', report)

    def test_missing_or_malformed_records(self) -> None:
        """
        Surface incomplete evidence and malformed types without repairs.
        """
        self.assertIn('Missing', stepwise.collect_context(13).render())
        self.assertFalse(Path('var/issues/13').exists())
        for text in (
            'broken [',
            'steps = [1]',
            self.progress.replace("current_step = '4.2'", 'current_step = []'),
            self.progress.replace("['4.2']", '[[]]'),
            self.progress.replace("scope = 'component'", 'scope = 42'),
            self.progress.replace("['4.2']", 'false'),
            self.progress.replace("['4.2']", "['missing']"),
            self.progress.replace("['4.2']", "['4.10']"),
            self.progress.replace("next_step = '4.10'", "next_step = '4.2'"),
            self.progress.replace("next_step = '4.10'", ''),
            self.progress.replace('issue = 12', 'issue = 13'),
            self.progress.replace("status = 'pending'", "status = 'unknown'"),
        ):
            with self.subTest(text=text):
                self.write_progress(text)
                before = self.snapshot()
                self.assertTrue(stepwise.collect_context(12).recovery)
                self.assertEqual(self.snapshot(), before)

    def test_conflicting_plan(self) -> None:
        """
        Flag duplicates and ordering differences without renumbering IDs.
        """
        path = self.root / 'plan.markdown'
        path.write_text('## 4.10. First\n## 4.2. Next\n## 4.2. Again\n')
        report = stepwise.collect_context(12).render()
        self.assertIn('Duplicate plan step 4.2', report)
        self.assertIn('order disagree', report)
        self.assertIn('out-of-order prerequisite', report)

    def test_blocked_and_missing_evidence(self) -> None:
        """
        Preserve blocker details and identify absent prerequisite evidence.
        """
        (self.root / 'verification/4.2.log').unlink()
        (self.root / 'commits/4.2.txt').unlink()
        report = stepwise.collect_context(12).render()
        self.assertIn('verification evidence', report)
        self.assertIn('commits evidence', report)
        self.write_progress(
            self.progress.replace('awaiting-review', 'blocked')
            .replace("next_step = '4.10'", '')
            .replace("'verified'", "'blocked'\nreason = 'waiting for review'")
        )
        report = stepwise.collect_context(12, '4.10').render()
        self.assertIn('waiting for review', report)
        self.assertIn('Unmet prerequisite 4.2', report)

    def test_dirty_checkout(self) -> None:
        """
        Include index, working tree and untracked paths without refreshing Git.
        """
        Path('added').touch()
        git.run_bytes('add', 'added')
        Path('.gitignore').write_text('/var/\n/ignored/\n')
        Path('untracked').touch()
        before = self.snapshot()
        report = stepwise.collect_context(12).render()
        self.assertEqual(self.snapshot(), before)
        self.assertIn('A  added', report)
        self.assertIn(' M .gitignore', report)
        self.assertIn('?? untracked', report)
        self.assertIn('Working tree differs', report)

    def test_detached_and_changed_revision(self) -> None:
        """
        Report diverging branch and revision independently.
        """
        git.run_bytes('checkout', '-q', '--detach')
        self.write_progress(
            self.progress.replace(git.read_revision('rev-parse', 'HEAD'), 'old')
        )
        report = stepwise.collect_context(12).render()
        self.assertIn('detached HEAD', report)
        self.assertIn('HEAD changed', report)

    def test_active_and_failed_steps(self) -> None:
        """
        Select interrupted work and report recorded failures without advancing.
        """
        for status in ('in-progress', 'verification-failed'):
            with self.subTest(status=status):
                self.write_progress(
                    self.progress.replace('awaiting-review', status)
                    .replace("next_step = '4.10'", '')
                    .replace("'verified'", f"'{status}'")
                )
                report = stepwise.collect_context(12)
                self.assertIn(f'Selected: 4.2 ({status})', report.render())
                self.assertEqual(bool(report.recovery), status == 'verification-failed')

    def test_legacy_plan_prerequisite(self) -> None:
        """
        Preserve prose prerequisites without assuming that review occurred.
        """
        self.write_progress(self.progress.replace("depends_on = ['4.2']", ''))
        report = stepwise.collect_context(12).render()
        self.assertIn('Prerequisites: check plan text manually', report)
        self.assertIn('Requires 4.2.', report)

    def test_git_failure(self) -> None:
        """
        Retain local facts if a Git query fails.
        """
        with patch.object(
            git, 'current_branch', side_effect=subprocess.CalledProcessError(1, 'git')
        ):
            report = stepwise.collect_context(12).render()
        self.assertIn('Cannot establish Git checkout', report)
        self.assertIn('Selected: 4.10', report)

    def test_invalid_issue(self) -> None:
        """
        Reject nonpositive and nonnumeric issue IDs at the CLI boundary.
        """
        for value in ('0', '-1', '../other'):
            with (
                self.subTest(value=value),
                redirect_stderr(StringIO()),
                self.assertRaises(SystemExit) as error,
            ):
                stepwise.main(['context', value])
            self.assertEqual(error.exception.code, 2)
