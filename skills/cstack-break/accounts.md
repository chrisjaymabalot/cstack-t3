# Choosing review accounts

Run `cstack accounts` in the project checkout. The command affects only reviews and
votes. Keep the developer on the thread's selected account.

## User preferences

Default to primary for each provider. Apply only explicit preferences. From highest to
lowest precedence, use this run (the current branch's cstack record), today on this
machine (local calendar date), this project (all local worktrees), then primary.
An unqualified request applies to this run. Set preferences after the branch is created.

```sh
cstack accounts use claude secondary --run
cstack accounts use claude secondary --today
cstack accounts use claude secondary --project
cstack accounts use claude inherit --project
```

Use one command per requested provider. `inherit` removes a choice at that scope.
Check the effective selection after a change. If a higher priority choice conflicts,
explain it. Never substitute a different account to make a request work. A temporary
choice can expire between rounds. Respect the user's stated time limit.

## Machine bindings

The machine running the review owns `~/.config/cstack/accounts.json` (or
`$XDG_CONFIG_HOME/cstack/accounts.json`). Its keys are `claude`, `codex`, and `gemini`.
Each maps `primary` and optionally `secondary` to local T3 provider instance IDs.
For example, a machine with two Claude profiles might have:

```json
{"claude":{"primary":"claudeAgent","secondary":"claudeAgent_secondary"}}
```

Use the actual IDs from T3 for that machine. For an unmapped provider only, primary
can use the single native instance when exactly one exists. Include disabled instances
when checking for ambiguity. A secondary always needs a binding. If unclear, ask which
instance belongs to which role. Keep IDs on the machine, outside project source and PRs.
Never store credentials. A proxy-backed instance selects an endpoint. Its upstream
subscription cannot be inferred from T3's instance ID.

## Before delegation

1. Use the thread's `orchestrator_capabilities` result. Call once before the first
   delegation if needed. Recheck after a capability error or a user-named provider
   change. Use the same environment as the checkout.
2. Feed its structured JSON to `cstack accounts plan --record 1 review` on stdin, replacing
   `1` with the round number and `review` with `vote` for voters. Use a quoted heredoc.
   The input has a `providers` array. Preserve all native instances with `driverKind`,
   `providerInstanceId`, `canRunChildTask`, `canRunCrossProviderChildTask`, `omittedModels`
   and `models`. Models can be reduced to the configured IDs with their actual option
   IDs and values. Never invent a missing model or option. If a short catalog omits a
   requested model, search for its exact ID after the error. Merge results only into
   the same driver and instance, then retry the plan.
3. A failed plan blocks the whole batch. Explain which instance, model or option is
   unavailable and ask how to proceed. Never change accounts on an error or quota limit.
   If a run is in progress, compare against its last recorded targets. Resolve unexpected
   changes with the user before starting any agent.
4. Announce the chosen profiles and instance IDs once before the batch. Use each
   returned `target` verbatim in [launch.md](launch.md). The helper only plans launches.
   Follow the completion rules below for any failed task.

## Quota and completion

A plan reads `t3 usage limits` on the execution host. A matching local instance with
an exhausted common window checked within 15 minutes blocks the batch until the
reported reset or a newer reading. Ignore unrelated model caps. Missing, expired or
stale readings are unknown. Surface that warning and handle actual task failures.
A fresh plan is still required before a vote. Never redeem credits or change a login.

Follow T3's `next`. When a completion wakes you, use the delivered result or read the
finished task once if necessary. Do not poll. Before marking a batch complete, pass
a JSON object keyed by the reviewer names in [config.md](config.md) to
`cstack accounts check 1 review` on stdin (substitute the round and `vote` as needed).
For each name include the actual `status`, `providerInstanceId`, `model`, and
`executedModel` if available. Add `quotaHit: true` when the provider or T3 reports
a usage limit, exhausted quota or a wait until reset, even inside a completed turn.
This flag is your classification. An unexplained 429 alone does not prove exhaustion.
Check the reply content first. Mark an unusable reply with `unusable: true`.
Use `status: "not_started"` only if no child was created for that name. An omitted or
waiting task remains outstanding. Never send prompts, replies, or credentials to the helper.

On a limit before or during a batch, pause that launch. Record the round, phase, head,
affected name, task ID if present and known reset time in private `$STATE/pending.md`.
Keep completed replies and outstanding task IDs there for recovery. Tell the user which
instance is blocked and when it resets if known. Do not tally a partial vote or call a
partial review clean. Do not start a duplicate if T3 is waiting to resume the same task.
Follow T3's pending-task instructions and offer to wait or use a specific compatible
instance the user approves. Never silently change models or accounts.

Run `check` even on partial results. A failed check records which replies passed and
which tasks are still outstanding. On each later completion, check the new result.
Cancel a superseded live task and confirm termination before replacing it.

After the limit clears or the user explicitly changes the choice, repeat `plan --record`
with the same round and phase. Launch only the returned names. For an unchanged commit
and brief, the helper retains accepted replies and checks limits only for missing agents.
Pass the retried results to `check`. A vote always starts with a fresh plan for all three.
If the commit or brief changed, settle outstanding tasks and start a new review round.
Clear the private pending record after recovery.
