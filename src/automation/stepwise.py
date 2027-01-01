"""
Collect local issue context without changing the checkout or workflow records.

Plan headings establish order. Progress records supply status and optional
check metadata. Neither source establishes approval to execute a step.
"""

import argparse
import re
import subprocess
import tomllib
from collections.abc import Iterator
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

from automation import git


@dataclass
class Context:
    """
    Keep observations separate from discrepancies requiring manual review.

    Attributes:
        facts: Ordered lines for the issue, checkout and selected plan section.
        recovery: Reasons to inspect the original evidence before continuing.
    """

    facts: list[str] = field(default_factory=list)
    recovery: list[str] = field(default_factory=list)

    def render(self) -> str:
        """
        Return the human-readable report, including all recovery reasons.
        """
        lines = self.facts.copy()
        if self.recovery:
            lines.append('Recovery required')
            lines.extend(f'- {reason}' for reason in self.recovery)
        return '\n'.join(lines)


def _iter_plan_headings(text: str) -> Iterator[re.Match[str]]:
    """
    Find plan headings outside backtick and tilde code fences.

    Args:
        text: Complete Markdown plan.

    Yields:
        Heading matches with offsets into the original text so the section
        retains fenced examples. An unclosed fence extends to the end.
    """
    heading = re.compile(r'^(#{2,6}) +(.+)$', re.MULTILINE)
    fence = ''
    for line in re.finditer(r'^.*$', text, re.MULTILINE):
        marker = re.match(r' {0,3}(`{3,}|~{3,})(.*)', line[0])
        if marker:
            run, suffix = marker.groups()
            if fence:
                if run.startswith(fence) and not suffix.strip(' \t'):
                    fence = ''
            elif run[0] == '~' or '`' not in suffix:
                fence = run
        elif not fence:
            match = heading.match(text, line.start())
            if match:
                yield match


def read_plan(path: Path, context: Context, records: dict) -> dict[str, str]:
    """
    Extract step sections in document order and retain shared checks.

    Args:
        path: Local plan file.
        context: Report receiving shared checks and ambiguous headings.
        records: Executable IDs for distinguishing legacy group headings.

    Returns:
        Sections keyed by exact ID, without the trailing heading punctuation.
    """
    text = path.read_text(encoding='utf-8')
    sections = {}
    headings = list(_iter_plan_headings(text))
    pattern = re.compile(r'((?:[A-Z]\.\d+|\d+)(?:\.\d+)*(?:-fix-\d+)?)\.?(?: +|$)')
    for index, heading in enumerate(headings):
        title = heading[2]
        match = pattern.match(title)
        shared = title.lower().startswith(('shared checks', 'verification and review'))
        if not match and not shared:
            continue
        end = len(text)
        for other in headings[index + 1 :]:
            if len(other[1]) <= len(heading[1]) or pattern.match(other[2]):
                end = other.start()
                break
        section = text[heading.start() : end].strip()
        if shared:
            context.facts.append(section)
        elif match:
            key = match[1]
            if key in sections:
                context.recovery.append(f'Duplicate plan step {key}')
            else:
                sections[key] = section
    # Older plans use numbered group headings above executable children.
    for key in list(sections):
        if key not in records and any(
            child.startswith(f'{key}.') for child in sections
        ):
            del sections[key]
    if not sections:
        context.recovery.append('No step headings in plan.markdown')
    return sections


def describe_checkout(progress: dict, context: Context) -> None:
    """
    Compare local Git facts with the recorded branch and checkpoint.

    Args:
        progress: Parsed issue progress, possibly without a legacy checkpoint.
        context: Report receiving Git facts and continuity warnings.
    """
    branch = git.current_branch()
    revision = git.read_revision('rev-parse', 'HEAD')
    changes = git.read_text(
        '--no-optional-locks', 'status', '--short', '--untracked-files=all'
    ).rstrip('\n')
    expected = progress.get('branch')
    context.facts.append(f'Branch: {branch or "detached HEAD"} (recorded {expected})')
    context.facts.append(f'HEAD: {revision}')
    context.facts.append(f'Working tree: {changes or "clean"}')
    if not branch or branch != expected:
        context.recovery.append('Detached HEAD or branch mismatch')
    if git.has_unfinished_operation():
        context.recovery.append('Unfinished Git operation')
    checkpoint = progress.get('checkpoint')
    if not isinstance(checkpoint, dict) or not checkpoint.get('revision'):
        context.recovery.append(
            'Missing checkpoint. Confirm the last checkout manually'
        )
        return
    previous = checkpoint['revision']
    tree = checkpoint.get('working_tree')
    context.facts.append(f'Checkpoint: {previous} ({tree})')
    if previous != revision:
        context.recovery.append('HEAD changed. Check ancestry and intervening commits')
    if changes:
        context.facts.append('Inspect staged, unstaged and untracked changes manually')
    if not isinstance(tree, str) or not tree or bool(changes) != (tree != 'clean'):
        context.recovery.append(
            'Working tree differs from checkpoint or lacks evidence'
        )


def check_evidence(root: Path, key: str, step: dict, context: Context) -> None:
    """
    Check completion evidence without reading log or draft contents.

    Args:
        root: Issue directory.
        key: Exact step ID.
        step: Selected or prerequisite progress record.
        context: Report receiving missing evidence.
    """
    if step.get('status') not in ('verified', 'committed'):
        return
    verification = step.get('verification')
    if not isinstance(verification, dict):
        verification = {}
    for folder, name in (
        ('verification', verification.get('log')),
        ('commits', step.get('draft')),
    ):
        if (
            not isinstance(name, str)
            or Path(name).parent != Path(folder)
            or not (root / name).is_file()
        ):
            context.recovery.append(f'{key} missing or invalid {folder} evidence')
    if step['status'] == 'committed' and not step.get('commit'):
        context.recovery.append(f'{key} missing commit')


def describe_step(
    root: Path, sections: dict[str, str], steps: dict, key: str, context: Context
) -> None:
    """
    Show one exact step, its neighbors and recorded prerequisite evidence.

    Args:
        root: Issue directory.
        sections: Plan sections in written order.
        steps: Progress tables keyed by ID.
        key: Requested or recorded ID.
        context: Report receiving step facts and recovery reasons.
    """
    if key not in sections or key not in steps:
        context.recovery.append(f'Unknown or incomplete step {key}')
        return
    order = list(sections)
    index = order.index(key)
    step = steps[key]
    context.facts.append(f'Selected: {key} ({step.get("status")})')
    if index:
        previous = order[index - 1]
        prior = steps.get(previous, {})
        context.facts.append(f'Previous: {previous} ({prior.get("status")})')
        if prior.get('status') not in ('verified', 'committed', 'skipped'):
            context.recovery.append(f'Earlier step {previous} incomplete')
    if index + 1 < len(order):
        context.facts.append(f'Following in plan: {order[index + 1]}')
    check_evidence(root, key, step, context)
    for name in ('profile', 'scope', 'files', 'tests'):
        if name not in step:
            continue
        value = step[name]
        if name in ('files', 'tests'):
            valid = isinstance(value, list) and all(isinstance(v, str) for v in value)
        else:
            valid = isinstance(value, str) and bool(value)
        if valid:
            context.facts.append(f'Planned {name}: {value}')
        else:
            context.recovery.append(f'Invalid {name} for {key}')
    verification = step.get('verification', {})
    if isinstance(verification, dict):
        for name in ('profile', 'scope', 'log'):
            if name in verification:
                context.facts.append(f'Recorded {name}: {verification[name]}')
    else:
        context.recovery.append(f'Invalid verification for {key}')
    dependencies = step.get('depends_on')
    if dependencies is None:
        context.facts.append('Prerequisites: check plan text manually')
        if index:
            check_evidence(root, previous, prior, context)
    elif not isinstance(dependencies, list):
        context.recovery.append(f'Invalid depends_on for {key}')
    else:
        for dependency in dependencies:
            if not isinstance(dependency, str) or dependency not in order[:index]:
                context.recovery.append(
                    f'Unknown or out-of-order prerequisite {dependency}'
                )
                continue
            record = steps.get(dependency, {})
            status = record.get('status')
            context.facts.append(f'Prerequisite: {dependency} ({status})')
            if status not in ('verified', 'committed'):
                context.recovery.append(f'Unmet prerequisite {dependency}')
            check_evidence(root, dependency, record, context)
    context.facts.append(sections[key])


def check_progress(
    progress: dict, steps: dict, sections: dict[str, str], context: Context
) -> None:
    """
    Compare workflow pointers and step states against the agreed order.

    Args:
        progress: Issue fields and pointers.
        steps: Progress records keyed by step ID.
        sections: Plan sections in written order.
        context: Report receiving conflicts and blockers.
    """
    status = progress.get('status')
    current = progress.get('current_step')
    following = progress.get('next_step')
    pending = []
    for key in sections:
        record = steps.get(key, {})
        state = record.get('status')
        if state == 'pending':
            pending.append(key)
        elif state in ('blocked', 'verification-failed', 'in-progress'):
            if state != 'in-progress' or current != key:
                reason = record.get('reason', 'inspect manually')
                context.recovery.append(f'{key} {state}: {reason}')
            if following is not None or current != key or status != state:
                context.recovery.append(f'Conflicting active step {key}')
        elif state not in ('verified', 'committed', 'skipped'):
            context.recovery.append(f'Invalid status for {key}')
    if current is not None and (not isinstance(current, str) or current not in steps):
        context.recovery.append('Invalid current_step')
    elif current is not None and (
        status == 'pending' or steps[current].get('status') == 'pending'
    ):
        context.recovery.append('current_step conflicts with pending status')
    if following is not None and (not pending or pending[0] != following):
        context.recovery.append('next_step disagrees with first pending step')
    if status == 'awaiting-review' and current is None:
        context.recovery.append('Missing current_step for review')
    if status in ('pending', 'awaiting-review', 'verified'):
        if pending and not following:
            context.recovery.append('Missing next_step')
        if status == 'verified' and pending:
            context.recovery.append('Verified issue has pending steps')
    elif status not in ('blocked', 'verification-failed', 'in-progress'):
        context.recovery.append('Missing or invalid issue status')
    elif not isinstance(current, str) or steps.get(current, {}).get('status') != status:
        context.recovery.append('Current step conflicts with issue status')


def collect_context(issue: int, step: str | None = None) -> Context:
    """
    Collect facts from the repository root without selecting work for the user.

    Args:
        issue: Local issue number.
        step: Exact ID or None to inspect the recorded next or current step.

    Returns:
        Available facts and any reasons to use manual recovery.
    """
    root = Path('var/issues') / str(issue)
    context = Context()
    try:
        progress = tomllib.loads((root / 'progress.toml').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        context.recovery.append('Missing, unreadable or malformed progress.toml')
        progress = {}
    status = progress.get('status')
    current = progress.get('current_step')
    following = progress.get('next_step')
    context.facts.append(f'Issue #{issue}: {status or "unknown"}')
    context.facts.append(f'Current: {current or "-"}  Next: {following or "-"}')
    if progress.get('issue') != issue:
        context.recovery.append('Missing or mismatched issue number')
    try:
        describe_checkout(progress, context)
    except (OSError, UnicodeError, subprocess.CalledProcessError):
        context.recovery.append('Cannot establish Git checkout')
    steps = progress.get('steps')
    if not isinstance(steps, dict) or not all(
        isinstance(s, dict) for s in steps.values()
    ):
        context.recovery.append('Missing or invalid step tables')
        steps = {}
    try:
        sections = read_plan(root / 'plan.markdown', context, steps)
    except (OSError, UnicodeError):
        context.recovery.append('Missing or unreadable plan.markdown')
        return context
    if not steps:
        context.recovery.append('No recorded steps')
        return context
    if list(steps) != list(sections):
        context.recovery.append('Plan and progress step IDs or order disagree')
    check_progress(progress, steps, sections, context)
    if step is None:
        step = following or current
    if isinstance(step, str):
        describe_step(root, sections, steps, step, context)
    else:
        context.recovery.append('Missing or invalid step selection')
    return context


def main(argv: list[str] | None = None) -> int:
    """
    Print issue context from the repository root.

    Args:
        argv: Command arguments, defaulting to the process arguments.

    Returns:
        One for recovery, zero for a report without known discrepancies.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('context',))
    parser.add_argument('issue', type=int)
    parser.add_argument('--step')
    args = parser.parse_args(argv)
    if args.issue <= 0:
        parser.error('issue must be positive')
    context = collect_context(args.issue, args.step)
    print(context.render())
    return int(bool(context.recovery))


if __name__ == '__main__':
    raise SystemExit(main())
