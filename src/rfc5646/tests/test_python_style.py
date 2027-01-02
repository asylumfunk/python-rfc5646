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


class TernaryVisitor(ast.NodeVisitor):
    """
    Collect ternary expressions outside comprehensions and generators.

    Attributes:
        violations: Prohibited conditional expressions in traversal order.
    """

    def __init__(self) -> None:
        """
        Start with an empty collection of violations.
        """
        self.violations: list[ast.IfExp] = []

    def generic_visit(self, node: ast.AST) -> None:
        """
        Skip exempt subtrees and check all other nodes for nested ternaries.

        Args:
            node: Current node in the Python syntax tree.
        """
        if isinstance(
            node,
            (
                ast.ListComp,
                ast.DictComp,
                ast.SetComp,
                ast.GeneratorExp,
            ),
        ):
            return
        if isinstance(node, ast.IfExp):
            self.violations.append(node)
        super().generic_visit(node)


class TernaryVisitorTests(TestCase):
    """
    Verify the boundaries of the comprehension and generator exceptions.
    """

    def test_permitted_contexts(self) -> None:
        """
        Allow conditional statements, filters and ternaries in exempt subtrees.
        """
        for source in (
            'if ready:\n    result = x\nelse:\n    result = y',
            '[x for x in items if x]',
            '[x if x else 0 for x in items]',
            '{x: x if x else 0 for x in items}',
            '{x if x else 0 for x in items}',
            '(x if x else 0 for x in items)',
            '[[x if x else 0 for x in row] for row in rows]',
        ):
            with self.subTest(source=source):
                visitor = TernaryVisitor()
                visitor.visit(ast.parse(source))
                self.assertEqual(visitor.violations, [])

    def test_prohibited_contexts(self) -> None:
        """
        Detect ternaries in ordinary expressions, including after a comprehension.
        """
        for source in (
            'result = x if ready else y',
            'def choose():\n    return x if ready else y',
            'choose(x if ready else y)',
            'lambda: x if ready else y',
            'f"{x if ready else y}"',
            'choose([x for x in items], x if ready else y)',
        ):
            with self.subTest(source=source):
                visitor = TernaryVisitor()
                visitor.visit(ast.parse(source))
                self.assertEqual(len(visitor.violations), 1)

    def test_ternary_surrounding_comprehension(self) -> None:
        """
        Report only the outer conditional when its first branch is a comprehension.
        """
        tree = ast.parse('[x if x else 0 for x in items] if ready else []', mode='eval')
        visitor = TernaryVisitor()
        visitor.visit(tree)
        self.assertEqual(
            visitor.violations,
            [
                tree.body,
            ],
        )

    def test_nested_ternaries(self) -> None:
        """
        Preserve both source locations when a branch contains another ternary.
        """
        visitor = TernaryVisitor()
        visitor.visit(ast.parse('a if b else (c if d else e)'))
        self.assertEqual(
            [node.col_offset for node in visitor.violations],
            [
                0,
                13,
            ],
        )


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

    def test_ternaries_stay_inside_comprehensions_and_generators(self) -> None:
        """
        Report every prohibited ternary with a one-based line and column.
        """
        violations: list[str] = []
        for filename, tree in iter_python_modules():
            visitor = TernaryVisitor()
            visitor.visit(tree)
            for node in visitor.violations:
                violations.append(f'{filename}:{node.lineno}:{node.col_offset + 1}')

        if violations:
            self.fail(
                f'Use explicit conditionals at {len(violations)} locations:\n'
                + '\n'.join(violations)
            )
