---
name: cstack-break
description: Use when the user says "cstack-break", or when another cstack skill reaches its break step.
---

# cstack-break

You are the developer. Fresh adversaries, one from each model family in
[config.md](config.md), try to break the change. Fresh voters, one from each family, then
decide which proven findings are worth fixing. You fix only what they vote to fix. A new set of
fresh adversaries, who know nothing about earlier rounds, then gets the identical brief. The
loop ends when a round has nothing voted to fix.

| Role | Memory | Job |
| --- | --- | --- |
| Developer (you, the main thread) | Keeps context | Reruns every repro, fixes, keeps the record |
| Adversaries (all in config.md) | Fresh every round | Break the change and prove each finding |
| Voters (all in config.md) | Fresh every vote | Decide which findings the goal needs fixed |

You never judge your own work alone. A finding that reproduces goes to the vote. You may not
drop it, downgrade it, or call it out of scope on your own: put your objection in the vote.

The vote exists so the loop spends rounds only on what at least two model families agree
matters. A should that one reviewer reads generously, such as a rare race or a non-default
setting, would otherwise force a fix and another full round.

## Before round 1

1. **Goal.** Find the state folder ([record.md](record.md)). If `$STATE/goal.md` is missing, run
   the goal step in [goal.md](goal.md) first, including waiting for the user's OK.
2. **Scope.** Run `git fetch origin`. The base is `git merge-base HEAD origin/<default branch>`,
   or the PR's base branch if a PR exists. With no remote, use the local default branch. The
   change is base to `HEAD`. Leave unrelated work
   out: do not stash or discard it. If unrelated changes are mixed into the same files, ask the
   user.
3. **Checks.** Run the checks the repo's CI runs for the touched code (typecheck, lint, tests).
   Fix failures first. Never send adversaries code that fails its own checks.
4. **Commit.** Commit everything in the change, so adversaries can check out one exact commit.
   Do not push during the loop.

## A round

1. **Record.** Append the round to `rounds.tsv` with the head SHA and diff size. Fill in
   `adversaries` once all have replied, and `voters` if a vote ran.
2. **Launch.** Resolve [review accounts](accounts.md) before starting any agent.
   Launch all adversaries at the same time, fresh, with the brief in
   [adversary.md](adversary.md). [launch.md](launch.md) says how. Change no code while they
   run.
3. **Collect** every reply. Follow [quota and completion](accounts.md#quota-and-completion)
   before accepting the batch. Pause on quota or authentication failures. For an ordinary
   terminal failure or unusable reply, retry that reviewer with the same brief and account.
   Never count a failed adversary as a clean result.
4. **Triage.** Log each finding in `findings.tsv` first, then:
   - **Merge duplicates.** Findings with the same cause become one row, with `by` naming
     every adversary that reported it.
   - **Filter repeats.** A finding the vote turned down in an earlier round is `filtered`,
     naming the earlier id. Only voted-down findings are filtered. A finding you fixed earlier
     that is back is new: log it with `reopens` set.
   - **Reproduce** every blocker, should and nit in your own checkout, using the repro and
     files the adversary gave. A finding that does not reproduce is `dropped`.
   - **Nit:** `noted`. You may fix a nit that changes no behavior (a comment, a name, a doc)
     and mark it `fixed`. Never change behavior for a nit. List the rest as follow-ups.
   - **Concern:** `noted`. If it is about security, auth, data loss or permissions, try to
     reproduce it yourself. If it reproduces, log it as a should and it goes to the vote. If
     not, mark it `escalated`, so it is flagged at the top of the PR. The loop does not wait
     for it.
5. **Vote.** If no blocker, should or overbuild is left, skip this step: the round is clean.
   Otherwise repeat the [account check](accounts.md) for the vote. Launch all voters at the
   same time, fresh, with the brief in [vote.md](vote.md),
   listing every blocker, should and overbuild left after triage. Apply the same
   completion and retry rules as step 3. Require all votes. Record each finding's tally in
   `vote`. Fix a finding with a majority of FIX votes (2 of 3). Mark others `voted-down`.
6. **Fix** each finding voted FIX with the smallest change that makes the repro pass: remove
   the code for an overbuild. Add the repro as a test when the repo has a test setup. One
   commit per finding, with its id in the commit message, then `fixed` (or `removed`) with the
   commit. Never change behavior for a voted-down finding: it goes in the PR as a follow-up.
7. **Check your fixes.** Run the checks again after fixing. If a fix grew the diff, look for a
   smaller one before the next round.
8. **Decide.** The loop is done when this round had nothing voted FIX and you changed no
   behavior code in it. Otherwise start the next round, unless the stop below applies.

Each round, ask yourself whether your fixes are creating the next round's findings. If they
are, make smaller fixes. `scripts/report` notes stall signals (a fix that did not hold, fixed
findings that stop dropping, a diff that keeps growing).

### Stop after 10 rounds

When a run of the loop reaches 10 rounds and the 10th still had something voted FIX, stop and
ask the user with the harness's question tool (`AskUserQuestion` in Claude Code,
`request_user_input` in Codex). Count from the first round of this run, because round numbers
continue across post-PR runs. Put in the question the round count, the stall signals from
`scripts/report`, and what the last few rounds fixed. Offer:

- **Keep going** (recommended unless the stall signals show the fixes chasing themselves): run
  more rounds, and ask again after 10 more.
- **Stop here:** write `stopped` to `$STATE/stopped` and end the loop. The last round's fixes
  stay unreviewed, and the PR section says so.

This is the only time the loop stops for the user, apart from the last-resort cases in the
other files (a model that cannot run, unrelated changes in the same files).

## When the loop is done

Run `scripts/report check` from this skill's folder and fix everything it lists. Then:

- Called from `cstack-build` or `cstack-fix`: go back to that skill's next step.
- Called by the user on its own: show the `scripts/report` output and stop. Do not open a PR
  unless the user asks for one or says "full stop" or "full send".

## Post-PR rounds

`full-stop` calls this after the PR is open, when babysitting changed the code. It says which
kind:

- **`post-pr-small`**: exactly one round with all adversaries, and a vote if one is needed.
  Fill in the brief's "Focus" line with the previous reviewed head, which is the last `head`
  in `rounds.tsv`. Fix what is voted FIX, as in step 6, with no second round.
- **`post-pr-full`**: the normal loop over the whole change, until a round is clean.

Round numbers continue from the existing record. Afterwards `full-stop` refreshes the PR
section.
