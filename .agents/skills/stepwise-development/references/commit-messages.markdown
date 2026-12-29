# Prepare a commit message

After each completed step, save a UTF-8 text draft in the issue's local
`commits/` directory. Review the step's actual diff and verification evidence
before describing the result. Keep unrelated changes out of the message.
Drafting does not stage files, create a commit or authorize a push.

## Initialize issue attribution

When preparing an issue, resolve the two trailer fields independently.
Use any values the user supplied for the issue and retain existing issue
values and their sources. Consult configuration only for unresolved fields
during initialization or recovery. An explicit reset reloads defaults.

Prefer the effective Codex configuration if available. Otherwise follow
[Codex configuration precedence](https://learn.chatgpt.com/docs/config-file/config-basic#configuration-precedence)
for each key, highest applicable layer first.

1. Known CLI flags and `--config` overrides.
2. Trusted project `.codex/config.toml` files, closest directory first.
3. The [selected profile](https://learn.chatgpt.com/docs/config-file/config-advanced#profiles)
   (`<name>.config.toml` in the Codex home directory).
4. User `config.toml` in Codex home (`CODEX_HOME`, default `~/.codex`).
5. Workspace, system and built-in defaults when explicitly available.

Use only authorized sources. Read just `model` and `model_reasoning_effort`
from applicable layers. A selected profile can supply one field while
the other comes from a lower layer. Never assume a profile is active from
its filename. If an applicable layer is inaccessible or ambiguous, ask
about the affected fields rather than silently substituting lower defaults.

Ask once for any remaining missing or unusable fields. Keep known values.
Never guess from examples, prior commits, transcripts or the running model.
Do not emit configuration dumps, credentials, unrelated settings or raw
configuration errors in output, artifacts or logs.

Save the resolved fields in the issue's `progress.toml`. Map `model` to
`model` and `model_reasoning_effort` to `reasoning_effort`. Set each
corresponding source to `configuration` for a configured value or `user`
for a directly supplied answer. These fields describe commit attribution
and do not change the running model.

For example, if configuration supplies only the model and the user answers
the effort question with `medium`, the saved table looks like this.

```toml
[attribution]
model = 'gpt-6.3-astra'
model_source = 'configuration'
reasoning_effort = 'medium'
reasoning_effort_source = 'user'
```

## Apply attribution overrides and preserve history

On resumption, read `progress.toml`. Keep saved values and sources even if
local settings changed. A request to change attribution alone updates
metadata without advancing the workflow or changing the running model.

For each field of a new draft, use the first applicable value in this order.

1. The user's override for this exact step ID.
2. The user's new issue-wide setting.
3. The saved issue value and its source.
4. Codex configuration during initialization, reset or recovery of a missing
   value. Ask only for fields still unresolved.

### Update the issue defaults

- For “Use gpt-6.3-astra:high for this issue”, update both fields in
  `[attribution]` and set both sources to `user`.
- For “Set the reasoning effort to medium”, change only `reasoning_effort`
  and `reasoning_effort_source`. Apply the same rule to model-only requests.
- For “Reset attribution to the Codex configuration defaults”, repeat
  [initialization](#initialize-issue-attribution) for both fields without
  reusing the previous issue values. Resolve missing fields before replacing
  the defaults. Record each new source. Keep step-specific overrides and
  completed snapshots intact.

### Limit an override to one step

For “Use high reasoning effort for step 4.1 only”, persist the following
partial table so the instruction survives interruption.

```toml
[steps.'4.1'.attribution_override]
reasoning_effort = 'high'
reasoning_effort_source = 'user'
```

Apply only the specified fields to a copy of the issue defaults. If the
issue model came from configuration, the completed step might record:

```toml
[steps.'4.1'.attribution]
model = 'gpt-6.3-astra'
model_source = 'configuration'
reasoning_effort = 'high'
reasoning_effort_source = 'user'
```

Use that same snapshot for the draft and progress record, including for
verification-only steps. Remove the pending override once saved. Other
steps, including `4.10`, inherit their own applicable defaults.

### Regenerate a historical draft

Use the completed step's snapshot, including its original sources. Change
historical attribution only on explicit request and limit the change to
the specified fields and step. If the snapshot is incomplete, ask for
the missing historical information before regenerating the message.
Keep any later correction's attribution with its own draft record so it
cannot overwrite the original snapshot.

## Choose the draft path

Use the full step ID, including every dot. Check Git history and existing
drafts before writing.

| Situation | Action |
|---|---|
| First draft | Save `<step>.txt`, for example `4.6.5.txt`. |
| Revision before commit | Update the same draft to describe the combined change. Retain the original prompt and preserve manual edits. Resolve any conflicting edits with the user. |
| Correction after commit | Preserve the historical draft. Save the correction alone in `<step>-fix-1.txt`, then `<step>-fix-2.txt` and so on. Use the next unused suffix and the prompt that requested the correction. |
| Verification only | Save the usual draft, set `commit_required = false` in the step record and state in the body what was verified and that no tracked commit is required. |

Keep the draft path in the step report. Never infer that a draft was
committed from its presence on disk.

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
   a colon. The example values are illustrative.
4. Copy the user instruction that initiated the step verbatim, including
   punctuation and line breaks. Do not reflow it or add a final period.
   Keep the first line on the `Prompt:` line. Prefix each subsequent line
   with two spaces, `>` and a space, retaining original indentation. For
   each empty line use two spaces and `>` alone. End the file with a newline.

If the prompt contains sensitive information, keep it out of the draft
and ask for a safe replacement before saving.

### Single-line prompt

```text
test(style): detect ternaries outside comprehensions and generators

- Report each prohibited expression with its source location.
- Keep nested comprehensions and generator expressions exempt.

Co-authored-by: Codex <noreply@openai.com>
Model:  gpt-6.3-astra:medium
Prompt: Implement #105, step 3.
```

### Multiline prompt

```text
docs(region): consolidate region documentation

Keep the introduction short and link to the published API reference
for detailed lookup and rendering examples.

Co-authored-by: Codex <noreply@openai.com>
Model:  gpt-6.3-astra:medium
Prompt: Refactor the region documentation.
  >
  > Keep the introduction short.
  > Link to the API reference.
```

## Validate the saved draft

Run `git interpret-trailers --parse` with the draft path as its argument.
Confirm Git recognizes the three trailers in order and treats continuation
lines as part of the prompt. Git normalizes spacing and unfolds continuation
lines when parsing. Check the original file separately for exact spacing,
blank lines and prompt fidelity. Never replace the draft with parsed output.
