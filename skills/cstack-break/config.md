# cstack-break config

Edit this file to change models. Use the model ids that T3 Code's `orchestrator_capabilities`
lists.

## Adversaries

All of them run in every round, whoever is developing. The name is what the record and the PR
show.

| Name | Provider | Model | Effort |
| --- | --- | --- | --- |
| Opus | Claude | `claude-opus-5-5` | high |
| Astra | Codex | `gpt-6.3-astra` | medium |
| Neon | Antigravity | `gemini-4-neon` | medium |

## Voters

One voter per adversary above, on the same model and effort, fresh for every vote. The name is
what the record shows in `voters`.

## Effort option names

T3 Code's `delegate_task` takes effort under the option id the model lists in
`orchestrator_capabilities`: `effort` for Claude models, `reasoningEffort` for Codex models,
`thought_level` for Antigravity (Gemini) models.
