---
name: commit-drafting
description: >-
  Prepare a Conventional Commit message with Codex attribution and the
  initiating prompt. Use for standalone draft requests and after completing
  a requested issue step.
---

# Draft a commit message

Describe the actual change within the requested scope. Exclude unrelated
edits. Start with a concise, imperative `type(scope): summary` without a
final period. Use the issue's proposed subject if it still fits.

After a blank line, explain what changed and why. Use a short paragraph
for a focused change. For several distinct changes, consider a brief
introduction and a bulleted list. Group related changes and omit trivial
details. Wrap the body near 72 columns and indent bullet continuations.
Mark breaking changes with `!` before the subject's colon and explain
the compatibility impact in the body.

## Attribution

Use explicit user overrides for model and reasoning effort. Resolve each
remaining value from the effective Codex configuration using `model` and
`model_reasoning_effort`. Read only those settings from authorized sources.
Ask for missing or ambiguous values rather than guessing from past commits.

Leave one blank line before the final block. Preserve the order and spacing,
including two spaces after `Model:`. Replace the placeholders.

```text
Co-authored-by: Codex <noreply@openai.com>
Model:  <model>:<effort>
Prompt: <original instruction>
```

Preserve the initiating instruction's wording and punctuation. Allow
up to 68 characters after `Prompt: ` on the first line. Wrap continuation
text at 72 characters before adding the `  > ` prefix. Each complete
line may be up to 76 characters long.

Preserve meaningful line breaks and indentation. Use `  >` alone
for a blank line. If the prompt contains sensitive information, ask for
a safe replacement before including it.

## Deliver the draft

For an issue step, save the UTF-8 draft with a final newline at
`var/issues/<issue-number>/commits/<step>.txt`. Create the directory
as needed, preserve the full step ID (for example, `4.10.txt`) and
report the path. For a standalone request, return the message directly
unless the user specifies a destination.

For a pre-commit revision, update the same draft with the combined change,
retaining the initiating prompt and developer edits. For a correction
after commit, describe only the correction using its own prompt and the
next unused suffix, such as `4.10-fix-1.txt`. If an existing draft might
be overwritten unintentionally, ask before replacing it.
