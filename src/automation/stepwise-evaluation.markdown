# Which stepwise tasks benefit from automation?

Keep [issue context collection](stepwise.py) optional and read-only. In the
live [#122](https://github.com/asylumfunk/python-rfc5646/issues/122) check,
the helper took one tool call where a manual lookup took two. It returned
2,486 bytes instead of 3,566, a 30% reduction. When the caller already knows
which sections and paths to inspect, a single shell batch can tie the call
count and finish faster.

## What we compared

At `fecb05d`, with H.2 active and a clean checkout, the first manual call
read HEAD, branch, working tree and progress. The second read shared checks
and H.2 and checked the H.1 log and draft paths. One invocation of
`PYTHONPATH=src .venv/bin/python -B -m automation.stepwise context 122`
reported the same active step, committed prerequisite, checkout, planned
files, full scope and review instructions. This comparison counts assistant
tool invocations, excluding measurement setup. It covers context collection
only. Reviewing diffs and deciding whether to proceed remain separate.

We also compared four disposable checkouts using the
[context test fixture](tests/test_stepwise.py) on Linux x86-64 with
Python 3.12.9 and Git 2.48.1. Each pair below gives **manual / helper**.
Bytes measure UTF-8 command output. Times are median milliseconds from
five warm runs after one initial run of each command.

| Case | Bytes | Wall time (ms) | Result checked against the records |
| --- | ---: | ---: | --- |
| Routine | 590 / 380 | 20.4 / 107.0 | Selected 4.10 after verified 4.2 and reported component scope |
| Legacy | 459 / 380 | 16.4 / 116.7 | Kept 4.10 and its prose prerequisite, flagged the missing checkpoint |
| Blocked | 592 / 497 | 19.3 / 123.8 | Showed 4.2 waiting for review with no next step |
| Conflicting | 589 / 520 | 15.5 / 122.7 | Showed the stale 4.2 pointer and flagged the conflict with pending work |

To repeat, start each case with a fresh `ContextTests.setUp()` fixture.
Use the original record for routine. For legacy remove the checkpoint,
dependencies and scope. For blocked set both the issue and 4.2 to blocked,
add the reason `waiting for review` and remove the next pointer. For the
conflict change only the next pointer to 4.2.

Run the manual batch first in each checkout. Read HEAD with `git rev-parse HEAD`,
run `git --no-optional-locks status --short --branch --untracked-files=all`,
read both progress and plan with one `cat`, then use two `test -f` checks
for the 4.2 log and draft. Compare with `context 12` using the same interpreter
and the absolute source directory on `PYTHONPATH`. Time shell launch through
output collection. Compare file bytes and modification times, including the
index, outside the timed interval.

Both approaches fit one batch per fixture lookup. The measurement harness
ran five explicit shell commands versus one per lookup, excluding child
processes. Manual reads succeeded in all cases. The helper returned zero
for routine and one for each recovery case. All 48 snapshots matched their
starting state. The manual batch leaves interpretation to the reader.
Times include Python startup and automated checks but exclude human or
model interpretation. These small fixtures and one live lookup cannot
establish token savings, end-to-end latency or typical recovery frequency.

## Decisions

| Operation | Decision | Evidence and tradeoff |
| --- | --- | --- |
| Progress validation | Adopt existing checks | The helper distinguished all four cases and surfaced the stale pointer without another read. Maintain these checks with the progress format. Keep prose dependencies and review decisions manual to avoid false approval. |
| Progress updates | Defer | H.1 verification and commit confirmation changed different fields. A writer could save repeated edits, but would need to preserve attribution, history and concurrent edits. We have no isolated editing times or error rate to justify that cost. |
| Verification capture | Defer | Eight Make runs contributed to a 37,667-byte H.1 log. During H.2 a reused logging command initially targeted the prior log. We restored its contents and moved the output. A recorder could prevent misrouting, but must handle redaction, partial runs, retries and exit status. Measure capture effort separately from test duration first. |
| Draft validation | Adopt existing checks | Git parsed three trailers and the release check confirmed a zero bump for the 435-byte H.1 draft. Together these checks took 6.8 ms warm median after imports. Keep checking the original prompt and spacing because Git normalizes trailers. A duplicate parser would add maintenance. |
| Draft generation | Reject automatic generation | H.1 needed a short explanation of observed behavior and an exact initiating prompt. A template saves typing but cannot establish review intent or distinguish a correction from a first draft. Retain the existing draft instructions. No separate authoring time was measured. |
| GitHub issue retrieval | Defer | Planning needed one successful API read after a failed network attempt. The local specification sufficed for both steps. Automatic retrieval could refresh stale text but adds network, credential and rate-limit handling. No recurring retrieval cost was established. |

For any future write capability, evaluate progress edits and log capture
as separate proposals. First measure time spent editing or recording,
retry counts and preservation failures across several issues. Require
explicit authorization and tests for interrupted writes and existing
evidence before enabling either operation. Keep the
[manual workflow](../../.agents/skills/stepwise-development/SKILL.md)
available on older revisions and whenever the evidence disagrees.
