"""
Verify credentials and permissions for publication workflows.
"""

import re
from pathlib import Path
from unittest import TestCase


class WorkflowTests(TestCase):
    """
    Check publication job configuration.
    """

    def test_release_workflows_request_named_branches(self) -> None:
        """
        Opt into integration setup in CI and pin nominations to the event SHA.
        """
        workflows = Path(__file__).resolve().parents[3] / '.github/workflows'
        for filename, command in (
            ('version.yml', 'make release.prs.submit'),
            ('publish.yml', 'make release.prs.submit'),
            ('merge.yml', 'make pr.merge'),
        ):
            with self.subTest(filename=filename):
                workflow = (workflows / filename).read_text()
                setup = workflow.split("CI_RELEASE_BRANCHES: 'true'", 1)[1]
                self.assertIn(command, setup.split('      - ', 1)[0])
        version = (workflows / 'version.yml').read_text()
        self.assertIn('git switch --no-track -c release/prepare "$GITHUB_SHA"', version)
        self.assertNotIn('git checkout --detach', version)
        self.assertEqual(
            version.count('EXPECTED_HEAD: ${{ steps.eligibility.outputs.head }}'), 2
        )

    def test_github_release_notes_use_checkout_automation(self) -> None:
        """
        Load the release notes helper from the checkout during publication.
        """
        workflows = Path(__file__).resolve().parents[3] / '.github/workflows'
        workflow = (workflows / 'publish.yml').read_text()
        self.assertIn(
            "PYTHONPATH=src python -B -c 'import os; "
            'from automation.release import release_notes',
            workflow,
        )

    def test_github_release_title_uses_version_tag(self) -> None:
        """
        Set the release title explicitly while publishing changelog notes.
        """
        workflows = Path(__file__).resolve().parents[3] / '.github/workflows'
        workflow = (workflows / 'publish.yml').read_text()
        self.assertIn(
            'gh release create "$RELEASE_TAG" --verify-tag --title "$RELEASE_TAG" '
            '--notes-file "$RUNNER_TEMP/release-notes.md"',
            workflow,
        )

    def test_publication_credentials(self) -> None:
        """
        Require MERGE_TOKEN and read-only built-in permissions in both jobs.
        """
        workflows = Path(__file__).resolve().parents[3] / '.github/workflows'
        for filename, job, step in (
            ('publish.yml', 'release', 'Create GitHub Release'),
            ('refresh-data.yml', 'refresh', 'Publish snapshot changes'),
        ):
            with self.subTest(filename=filename):
                workflow = (workflows / filename).read_text()
                job_definition = workflow.split(f'\n  {job}:\n', 1)[1]
                job_definition = re.split(r'\n  \S', job_definition, maxsplit=1)[0]
                self.assertIn(
                    '    permissions:\n      contents: read\n    steps:\n',
                    job_definition,
                )
                self.assertIn(
                    '      - uses: actions/checkout@v6\n'
                    '        with:\n          persist-credentials: false\n',
                    job_definition,
                )
                self.assertIn(
                    f'      - name: {step}\n'
                    '        env:\n'
                    '          GH_TOKEN: ${{ secrets.MERGE_TOKEN }}\n',
                    job_definition,
                )
