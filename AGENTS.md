# AGENTS.md

## Project Overview

This project is the standalone `rfc5646` Python library.

## Project Structure

### High-level

- By default, follow established Python conventions.
- Otherwise, follow existing project conventions unless they conflict with
  these instructions.
- Prioritize readability, maintainability, security, testability, and
  simplicity.

### Layout

Use the following project structure as the architectural convention:

```text
rfc5646/
├── AGENTS.md
├── CHANGELOG.markdown
├── README.markdown
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── src/
    ├── rfc5646/
    │   ├── __init__.py
    │   ├── README.markdown
    │   ├── common/
    │   │   ├── __init__.py
    │   │   └── ...
    │   ├── tests/
    │   │   ├── __init__.py
    │   │   └── ...
```

### Source Code Organization

Keep all Python files under `src/`. The core package and bundled data
live in `src/rfc5646/`.

### Tests

- Tests must be stored under `src/`.
    - Do not create a top-level `tests/` directory outside `src/`.
- Place tests alongside the code they exercise.
- Place project-level tests in `src/rfc5646/tests/`.
- Name test modules using the `test_*.py` convention.
- Organize tests by the component being tested.
- Keep tests independent, deterministic, and repeatable.
- Write tests for all new code; set a goal of 100% test coverage.

## Python Coding Standards

### General Conventions

- Follow PEP 8.
- Use descriptive names for variables, functions, classes, and modules.
- Prefer explicit, readable code over clever or unnecessarily compact
  implementations.
- Keep functions and classes focused on a single responsibility.
- Avoid unnecessary abstractions and premature optimization.
- Prefer composition over inheritance when appropriate.
- Use context managers when working with resources.
- Avoid global mutable state.
- Avoid mutable default arguments.

### Conditional Expressions

Use explicit `if` statements outside comprehensions and generator expressions.
Putting the condition first makes it easier to see when each branch runs.

Avoid ternary expressions like this one.

```python
return LANGUAGES.get(code) if _is_language_code(code) else None
```

Prefer a default value followed by an explicit condition.

```python
language = None
if _is_language_code(code):
    language = LANGUAGES.get(code)
return language
```

Use `if` and `else` when each branch computes a value.

```python
if _is_language_code(code):
    language = LANGUAGES.get(code)
else:
    language = LANGUAGES.get_default(code)
```

Ternary expressions are allowed inside list, dictionary, and set
comprehensions and generator expressions when they improve readability.
Ordinary comprehension filters are also allowed.

```python
codes = [part.lower() if part.isascii() else part for part in prefix]
```

### Naming Conventions

- Use `snake_case` for functions, methods, variables, and modules,
  `PascalCase` for classes and enums, and `UPPER_SNAKE_CASE` for constants
  and enum members.
- Prefer `verb_noun` names for functions and methods that perform an
  operation, such as `prepare_release_metadata`, `validate_distributions`,
  and `reconcile_releases`. Use verbs that describe the actual operation.
- Prefer predicate names for boolean functions and variables, such as
  `is_release_published`, `has_pending_changes`, and `can_merge`.
  Use `is_`, `has_`, `can_`, or another appropriate predicate form.
- Use descriptive nouns or noun phrases for values and data structures,
  such as `submission_context`, `working_tree_version`, and `ReleaseTransition`.
- Qualify constants by what they represent, such as `PRODUCTION_BRANCH`,
  `HOTFIX_BRANCH_PREFIX`, and `CHANGELOG_PATH`.
- Use consistent terminology and grammatical forms for related identifiers.
  Prefer explicit names over ambiguous verbs such as `prepare`, `publish`,
  or `validate` when the object of the operation is unclear.
- Preserve established public interfaces and conventional Python names
  when applying these preferences.

### Collection Formatting

- Write non-empty collection literals across multiple lines, with one item
  per line and the closing delimiter on its own line. Include a trailing
  comma after the final item where the syntax supports it.
- Write empty collections on a single line.
- Apply the same layout to TOML arrays. Use standard TOML tables for
  non-empty mappings so each entry can be on its own line.

### Libaries

- Use standard library functionality whenever practical.
- Use `pathlib` instead of `os.path` for filesystem operations where practical.

#### Imports

Import only a single object from each from/import statement.

Examples:

```python
from rest_framework.decorators import api_view
from rest_framework.decorators import germission_classes
```

### String Quoting

Use the following quoting conventions consistently:

- Use single quotes (`'`) for ordinary strings.
- Use double quotes (`"`) for f-strings.
- Use double quotes for other interpolated strings.
- Use double quotes when necessary to avoid escaping embedded single quotes.
- Use triple-quoted strings for docstrings.

Examples:

```python
name = 'media_tracker'
message = f"Processing {name}"

query = 'SELECT * FROM media'
description = "The user's media collection"

def get_message(username: str) -> str:
    return f"Welcome, {username}!"
```

Configure formatting and linting tools to respect these conventions.

### Type Hints

- Use type hints for function parameters and return values.
- Use appropriate types for class attributes and public APIs.
- Prefer precise types over `Any`.
- Use modern Python typing syntax when supported by the configured Python
  version.
- Avoid unnecessary type complexity.

### Error Handling

- Handle exceptions explicitly.
- Avoid bare `except` clauses.
- Avoid silently swallowing exceptions.
    - Raise meaningful exceptions when appropriate.
- Avoid using exceptions for ordinary control flow.
- Never expose internal exception details to API consumers.

### Documentation

- Keep API documentation alongside the implementation in Google-style
  docstrings. Document modules, classes, functions and methods, including
  private helpers, constructors, properties and special methods.
- Document non-obvious behavior and architectural decisions.
    - Link to external documentation sources when relevant.
- Prefer comments that explain why something is necessary rather than restating
  what the code does.

#### Docstrings

- Use triple double quotes.
- Put docstring opening and closing double quotes on their own lines.
    - Start the summary on the line after the opening quotes.
- Keep wrapped lines in the summary and ordinary paragraphs aligned with
  the first line of the paragraph.
- Separate the summary, descriptive paragraphs and Google-style sections
  with blank lines. Put each section heading on its own line.
    - Indent each entry four spaces from its section heading.
    - When an entry wraps, indent every continuation line an additional
      four spaces from the entry's first line. Align the next entry with
      the first line of the previous entry.
    - Preserve Python indentation and expected output in doctest examples.
- Ruff checks the quotes and summary placement for multiline docstrings.
- The test suite also checks for single-line docstrings in Python
  files listed by Git.

##### Content and sections

Explain the module's purpose, how its main objects work together and any
important distinctions, such as syntax versus registry validity. Link to
specific RFC sections when they define the behavior. Describe each class's
responsibilities and any ordering, lookup or validation rules callers need.

Use the following sections where applicable. Rely on type annotations for
types and describe the meaning of each value in prose.

- `Attributes:` lists module constants in the module docstring and instance
  or class attributes in the class docstring. Include relevant inherited
  fields, properties and private state. Explain absent or empty values.
- `Args:` describes parameters by name, including expected casing,
  normalization and ordering. Omit `self` and `cls`.
- `Returns:` explains the result, including what a predicate tests and how
  empty or invalid input affects the result.
- `Raises:` names each meaningful exception and the condition that triggers it.
- `Examples:` shows practical usage in the class docstring. Add focused
  function or method examples when they clarify behavior. Use executable
  doctest prompts with imports and expected output. Include invalid or
  boundary cases when they help distinguish related behaviors.

The following example shows how to wrap paragraphs and section entries.

```python
"""
Check a sequence of variant subtags.

This check considers syntax and uniqueness. It does not consult the
registry or check the preceding language subtags.

Args:
    codes: Variant subtags in tag order, preserving the original
        spelling of each code.

Returns:
    True if every code is well formed and the codes are unique
        when compared without regard to letter case.
"""
```

##### Cross-references and verification

- Use MkDocs' scoped cross-references for API objects with rendered targets.
  Use a code-formatted label and the shortest unambiguous target, such as
  `` [`VariantSubtag`][VariantSubtag] `` or
  `` [`matches_prefix`][VariantSubtag.matches_prefix] ``.
- Qualify the target when linking across modules, for example
  `` [`LanguageTag.variants`][rfc5646.subtag.iana.LanguageTag.variants] ``.
  Use inline code for names without a rendered target.
- Run `make docs.build` for a strict MkDocs build. Inspect the rendered API
  headings, sections, examples and links. Execute doctest examples separately
  against the bundled data where applicable.

## Shell Scripting

- Write new shell scripts for POSIX `sh` by default.
    - Use `#!/bin/sh` for executable scripts and avoid shell-specific
      extensions.

## Settings

- Keep environment-specific configuration out of source code.
- Read secrets and sensitive configuration from environment variables.
- Never commit passwords, API keys, tokens, or credentials.
- Avoid hardcoding environment-specific URLs, paths, and credentials.

## Dependency Management and Packaging

Use pip for dependency installation and management.

Use `pyproject.toml` as the primary project configuration and packaging file.

Use setuptools as the build backend.

Do not introduce alternative dependency managers such as Poetry, Pipenv, or uv.

### pyproject.toml

- Use PEP 621 project metadata.
- Configure setuptools through `pyproject.toml`.
- Configure package discovery to use `src/`.
- Declare runtime dependencies in the `[project]` section.
- Declare development dependencies using optional dependency groups.
- Keep tool configuration in `pyproject.toml` where supported.
- Avoid `setup.py` and `setup.cfg` unless required for compatibility with a
  specific tool or feature.

Example configuration:

```toml
[build-system]
requires = [
    'setuptools>=68',
]
build-backend = 'setuptools.build_meta'

[project]
name = 'rfc5646'
version = '0.1.0'
description = 'Language tags and locale reference data for Python'
requires-python = '>=3.11'
dependencies = []

[project.optional-dependencies]
dev = [
    'pytest',
    'coverage',
    'ruff',
    'mypy',
]

[tool.setuptools.package-dir]
'' = 'src'

[tool.setuptools.packages.find]
where = [
    'src',
]
include = [
    'rfc5646*',
]
```

Adjust dependency versions to the project's supported Python versions.

### pip Usage

- Use a virtual environment for development.
- Never install project dependencies globally.
- Use pip to install, update, and uninstall dependencies.
- Keep runtime and development dependencies logically separated.
- Avoid unnecessary dependencies.
- Review dependency changes before introducing them.

The root Makefile must provide `make venv` to create `./.venv` if needed
and `make venv.install` to install `requirements-dev.txt` into it. Set
`PYTHON` in the Makefile to the virtual environment's interpreter and use
`$(PYTHON)` in every recipe that runs Python or Python-based tools. The
`venv` recipe uses a bootstrap interpreter to create the environment.

If requirements files are used, maintain them consistently with the
dependencies declared in `pyproject.toml`.

### Packaging

- Use setuptools for building distributions.
- Ensure package discovery is restricted to the `src/` layout.
- Do not include tests or unrelated files in runtime distributions unless
  explicitly required.
- Include necessary package data when applicable.
- Verify that builds produce valid wheels and source distributions.

## Testing Strategy

- Use Python's unittest framework.
- Place tests alongside the code they exercise.
- Use descriptive test names that explain the expected behavior.
- Test both successful and unsuccessful execution paths.
- Test business logic independently where practical.
- Test model validation and database constraints.
- Test authentication and authorization.
- Avoid tests that depend on external services.
- Use mocks or fakes to isolate external dependencies.
- Do not introduce unnecessary test fixtures or complex test infrastructure.

Run `make test` from the repository root for the full workflow. The root
`Makefile` must provide a phony `test` target that runs the following phony
targets in order.

1. `make test.format` applies the project's formatting conventions to the codebase.
2. `make test.lint` runs all configured lint checks.
3. `make test.python` runs all configured Python test suites.

Keep each target runnable on its own and update the corresponding target when
adding a formatter, linter, or Python test suite.

### Pull request checks

- Use GitHub Actions with the `pull_request` event to run the full test
  workflow on pull requests.
- Keep workflow steps focused on checking out code and provisioning the
  OS and Python. Use `make venv.install` and `make test` for project
  setup and checks. Give the test suite local defaults in the Makefile.
- Test every combination of supported Python minor versions and Linux
  releases. Use maintained stable Python releases supported by both the
  project. Include Debian stable and Debian LTS
  releases, plus Ubuntu releases in standard support, including interim
  releases. Update the matrix as support changes.

## Code Quality and Formatting

Use Ruff for linting and formatting.

Configure Ruff in `pyproject.toml`.

- Follow PEP 8.
- Enforce the project's single-quote convention where supported.
- Use double quotes for f-strings and interpolated strings.
- Remove unused imports and variables.
- Avoid suppressing linting rules without justification.
- Use type checking where practical.
- Maintain meaningful test coverage.

Run lint checks with `make test.lint` and apply formatting with
`make test.format`.

Ensure the formatter configuration preserves the project's quoting conventions.

Note that Ruff's formatter cannot enforce different quote styles based on
whether a string is interpolated. Review f-strings and other interpolated
strings to ensure they use double quotes.

## Logging

- Use Python's standard `logging` module.
- Never use `print()` for application logging.
- Include useful contextual information in log messages.
- Never log passwords, authentication tokens, or other sensitive information.

## Git and Repository Hygiene

- Use the `.markdown` extension for Markdown files, such as
  `README.markdown`. Keep a different extension when a specification
  requires it, as with `AGENTS.md`.
- Update references when renaming Markdown files, including paths in
  packaging metadata.

- Keep changes focused and logically organized.
- Avoid unrelated refactoring.
- Do not commit generated files, caches, virtual environments, or secrets.
- Review changes for accidental debugging statements and credentials.
- Keep documentation synchronized with application behavior.

### Changelog

- Maintain `CHANGELOG.markdown` at the repository root and
  `.github/workflows/CHANGELOG.markdown` using
  [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
  [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
- Use the root changelog for package changes and the workflows changelog
  for development and delivery changes. Always record version-bumping
  commits in the root, including breaking changes in subjects or footers.
- For other commits, use the workflows changelog for type `ci` or an exact
  scope of `ci`, `agents`, `skill`, `dev`, `test`, `style`, `make` or `venv`.
  Record all remaining commits in the root. For example, `build(test)`
  describes test infrastructure and `test(whole-tag)` covers library behavior.
- Synchronize release versions, dates and comparison links in both files,
  including releases with empty notes. Generate release notes and tag
  annotations exclusively from the root changelog.
- Record notable changes since the latest release tag under `Unreleased`.
  Group entries under applicable headings such as `Added`, `Changed`, and
  `Fixed`.
- At release time, move those entries into a section headed by the version
  and its publication date (`YYYY-MM-DD`). Keep releases in reverse
  chronological order below `Unreleased`.
- Link `Unreleased` to the comparison from the latest release tag to `HEAD`.
  Link each version to its release page or to the comparison with the
  previous release tag.

### .gitignore Protection — Critical

The `.gitignore` file defines files and directories that must be treated as
inaccessible.

**Never read or write ignored files outside the exceptions below.**

The repository-root `.venv` may be created, updated, and used for project
development commands and dependency installation.

The repository-root `var/` directory may be created, read, and written
for project development. Keep it and its contents ignored and never
commit them to source control.

This prohibition includes:

- Reading their contents.
- Modifying or overwriting them.
- Creating files at ignored paths.
- Deleting or renaming them.
- Searching or scanning their contents.
- Using them as input to scripts or tools.
- Including their contents in generated reports or summaries.

Before accessing an existing file or directory:

1. Check whether its path is excluded by `.gitignore`.
2. If it is excluded, access it only if one of the exceptions above applies.
3. Do not attempt to circumvent ignore rules using alternative commands,
scripts, or tools.
4. If a requested task requires accessing an ignored file, stop and explain the
conflict.

Treat nested `.gitignore` files and applicable ignore patterns as
authoritative.

Do not use commands that recursively inspect the entire repository without
respecting ignore rules.

When listing files, prefer commands that honor Git ignore rules, such as:

```bash
git ls-files
```

For untracked files, use:

```bash
git ls-files --others --exclude-standard
```

Do not use `git clean` or other destructive cleanup commands.

## AI Agent Workflow

When working on this project:

1. Read this `AGENTS.md` before making changes.
1. Inspect the repository structure while respecting `.gitignore`.
1. Read relevant source files and tests before modifying them.
1. Keep all Python code under `src/`.
1. Place tests alongside the code they test.
1. Follow established Python conventions.
1. Use pip and setuptools for dependency management and packaging.
1. Update or create tests for behavioral changes.
1. Update documentation when changing application behavior or configuration.
1. Run relevant tests and quality checks after making changes.
1. Follow the ignored-file protection and its documented exceptions.
1. Report any tests or checks that could not be executed.

When implementing a feature, prefer the smallest maintainable change that
satisfies the requirements.

When requirements are ambiguous, inspect existing conventions and choose the
implementation most consistent with the project architecture.

Do not introduce new frameworks, dependencies, architectural patterns, or
abstractions without a clear justification.

### Step-by-step issue development

Use [`$stepwise-development`](.agents/skills/stepwise-development/SKILL.md)
to plan a GitHub issue or work through an issue plan. Examples include
`Plan #110`, `Implement #110, step 6.3` and `Continue #110`. Resolve short
requests against the active issue. Ask when the issue is ambiguous.
An incidental issue mention or a request for a step-by-step explanation
alone does not activate this workflow.

Load only the references needed for the request. Keep local artifacts in
`var/issues/<issue-number>/`. Execute one requested step, run its relevant
checks and stop for review. Run `make test` at finalization. Use
`make test.format FORMAT_CHECK_ONLY=1` to check formatting without edits.
Save a commit draft after each completed step. Obtain separate authorization
before staging, committing or making remote changes.
