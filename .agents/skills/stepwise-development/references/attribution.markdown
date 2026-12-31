# Commit attribution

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
