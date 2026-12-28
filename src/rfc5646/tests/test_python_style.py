"""
Check project-specific Python style conventions across source and test files.
"""

import ast
import subprocess
from collections.abc import Iterator
from pathlib import Path
from unittest import TestCase


def iter_python_modules() -> Iterator[tuple[str, ast.Module]]:
    """
    Parse tracked and non-ignored untracked Python files under `src/`.

    Yields:
        Each existing file's repository-relative name and syntax tree.
    """
    project_root = Path(__file__).resolve().parents[3]
    files = subprocess.check_output(
        [
            'git',
            'ls-files',
            '-z',
            '--cached',
            '--others',
            '--exclude-standard',
            '--',
            'src/**/*.py',
            'src/*.py',
        ],
        cwd=project_root,
        text=True,
    )
    for filename in files.split('\0'):
        if not filename:
            continue
        path = project_root / filename
        if not path.is_file():
            # The index can still list files moved in the working tree.
            continue
        tree = ast.parse(path.read_bytes(), filename=filename)
        yield filename, tree


class PythonStyleTests(TestCase):
    """
    Check Python conventions that Ruff leaves unchecked.
    """

    def test_docstrings_span_multiple_lines(self) -> None:
        """
        Reject docstrings written on one physical line.
        """
        violations: list[str] = []
        for filename, tree in iter_python_modules():
            for node in ast.walk(tree):
                if (
                    not isinstance(
                        node,
                        (
                            ast.Module,
                            ast.ClassDef,
                            ast.FunctionDef,
                            ast.AsyncFunctionDef,
                        ),
                    )
                    or ast.get_docstring(node, clean=False) is None
                ):
                    continue
                docstring = node.body[0]
                if docstring.lineno == docstring.end_lineno:
                    violations.append(f'{filename}:{docstring.lineno}')

        self.assertEqual(violations, [], 'Docstrings must span multiple lines.')
