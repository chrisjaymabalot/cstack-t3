# Launching adversaries and voters

Each one needs its own fresh agent, on the model and effort in [config.md](config.md), in its
own checkout of the exact commit under review. cstack always runs in a T3 Code thread, so
every model, Claude, Codex and Gemini alike, starts through T3.

Follow [accounts.md](accounts.md) for both adversaries and voters. Validate the whole batch
before launching anyone. Start each agent with `delegate_task`:

- `task`: the filled-in brief.
- `target`: the exact validated target for this reviewer, including its native provider
  instance, model and effort. Use Claude Code for Claude, Codex for GPT, and Google's
  Antigravity for Gemini only. Never select by model name alone.
- `isolation: "worktree"`, so it gets its own checkout of your current commit. Uncommitted
  edits stay out, which is why the change must be committed first.
- `role: "review"`, `mode: "async"`, and a new `clientRequestId` every time.

Start all agents returned by the plan together. Recovery plans list only pending retries. Then
wait for T3's notifications: do not poll with `task_status`, `sleep` or watchers. Every round
and every vote is a new `delegate_task`, never a message to an earlier child
(`t3_thread_send`). An agent you no longer need gets `task_cancel`.

## When a model cannot run

If `delegate_task` cannot run one of the configured models (the provider is disabled, or the
model is missing from `orchestrator_capabilities`), say so plainly and ask the user what to do.
Never skip a reviewer or switch models, providers, accounts or machines without the user’s
explicit direction. A quota or sign-in failure is a blocked launch, never a clean review.
