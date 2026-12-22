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

    def test_publication_credentials(self) -> None:
        """
        Require MERGE_TOKEN and read-only built-in permissions in both jobs.
        """
        workflows = Path(__file__).resolve().parents[2] / '.github/workflows'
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
