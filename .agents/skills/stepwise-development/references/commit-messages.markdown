# Prepare a commit message

Review the step's actual diff and verification evidence before describing
the result. Keep unrelated changes out of the message. Follow the
[checkpoint procedure](../SKILL.md#execute-one-step) for every draft.

For a new draft, use saved values and sources from `progress.toml`. For
[missing fields](attribution.markdown#initialize-issue-attribution) or
[overrides and resets](attribution.markdown#apply-attribution-overrides-and-preserve-history),
resolve only the affected fields. When [regenerating a historical draft](attribution.markdown#regenerate-a-historical-draft),
use its original snapshot and ask for missing historical values.

## Choose the draft path

Use the full step ID, including every dot. Check Git history and existing
drafts before writing.

| Situation | Action |
|---|---|
| First draft | Save `<step>.txt`, for example `4.6.5.txt`. |
| Revision before commit | Update the same draft to describe the combined change. Retain the original prompt and preserve manual edits. Resolve any conflicting edits with the user. |
| Correction after commit | Preserve the historical draft. Save the correction alone in `<step>-fix-1.txt`, then `<step>-fix-2.txt` and so on. Use the next unused suffix and the prompt that requested the correction. |
| Verification only | Save the usual draft, set `commit_required = false` in the step record and state in the body what was verified and that no tracked commit is required. |

Never infer that a draft was committed from its presence on disk.

## Write the message

1. Start with a Conventional Commit subject, `type(scope): imperative summary`.
   Choose the type and scope from the actual change and repository history.
   Keep the subject concise and omit the final period.
2. Leave a blank line. Explain the change and why it matters in a short
   paragraph or bullets. Wrap body text near 72 columns and indent bullet
   continuations. Mention breaking changes when applicable.
3. Leave a blank line before the final trailer block. Use the order and
   spacing below. Put one space after `Co-authored-by:`, two after `Model:`
   and one after `Prompt:`. Join the step's effective model and effort with
   a colon. Replace the placeholders below.
4. Copy the user instruction that initiated the step verbatim, including
   punctuation and line breaks. Do not reflow it or add a final period.
   Keep the first line on the `Prompt:` line. Prefix each subsequent line
   with two spaces, `>` and a space, retaining original indentation. For
   each empty line use two spaces and `>` alone. End the file with a newline.

If the prompt contains sensitive information, keep it out of the draft
and ask for a safe replacement before saving.

```text
Co-authored-by: Codex <noreply@openai.com>
Model:  <model>:<effort>
Prompt: <original instruction>
```

[Single-line and multiline examples](examples.markdown#commit-drafts)

## Validate the saved draft

From the repository root, set `draft` to the actual saved path, including
any correction suffix. Use the same file for all three checks.

1. **Git trailers.** Run `git interpret-trailers --parse "$draft"`. Confirm
   Git recognizes `Co-authored-by`, `Model` and `Prompt` in that order,
   with all continuation lines belonging to the prompt. Check the output
   even when Git exits successfully.
2. **Original message.** Read the saved UTF-8 file directly. Git normalizes
   spacing and unfolds continuations. Compare the author, model and effort
   with the [required format](#write-the-message) and the step's attribution
   snapshot. Compare the prompt with the initiating instruction, including
   punctuation, indentation, blank lines and continuation prefixes. Check
   the final newline. Never replace the draft with parsed output.
3. **Release impact.** Determine the intended version change from the agreed
   scope and plan. Run the project check below on the entire message.
   A breaking-change footer can change the result even when the subject
   alone would produce no bump.

```sh
PYTHONPATH=src .venv/bin/python -B -c '
from pathlib import Path
import sys

from automation.release import commit_bump_level

message = Path(sys.argv[1]).read_text(encoding="utf-8")
print(commit_bump_level(message))
' "$draft"
```

Compare the printed level with the intended change. Levels `0`, `1`, `2`
and `3` mean no bump, patch, minor and major respectively. For example,
a workflow-only change can expect `0` and a package feature can expect `2`.

Record the expected and observed results with the step evidence. If a
check fails or disagrees, preserve the draft and user edits, report the
discrepancy and pause for review. Repeat all three checks after a revision.
Validation never authorizes staging or committing.
