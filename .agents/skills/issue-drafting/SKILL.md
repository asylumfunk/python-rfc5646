---
name: issue-drafting
description: >-
  Draft or refine a GitHub issue into independently reviewable implementation
  steps. Use when writing the issue, not when executing a step.
---

# Draft a GitHub issue

Write a concise title and Markdown body for review. The issue itself is
the implementation plan. Drafting alone authorizes neither publication
nor implementation.

Start with the intended outcome. Include relevant background, constraints
and compatibility commitments. Check affected code and tests so the
proposal reflects current behavior.

Order steps so each delivers a coherent change a developer can review
in one commit. Keep related tests and documentation with the change.
A small issue may need only one step.

Give each step a stable heading such as `### 2.1 Update registry lookups`.
Preserve IDs when revising an issue so existing references keep working.
State shared requirements once. Provide enough context to implement a
step directly from its description and those shared requirements.

For each step, cover the following in as much detail as the work warrants.

- Propose a Conventional Commit subject.
- Describe the change, its boundaries and any specific dependency it needs.
- Define observable acceptance criteria, including important failure cases.
- Identify checks that demonstrate the expected behavior.

Avoid repeating repository instructions or splitting a change into
separate steps for routine editing, testing and documentation.
