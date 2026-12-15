# Vote brief

Send this to each voter, word for word, with only the `<...>` fields filled in. Every voter gets
the identical text. Never say who found each finding, the round number, or anything about
earlier rounds: each voter judges the findings as if it were the first to see them.

List every blocker, should and overbuild left after triage, numbered `V1`, `V2`… Paste each
finding exactly as the adversary reported it. For a merged duplicate, paste the clearest
report.

If you think a finding is wrong, out of scope, or lower severity, add your objection under it,
with your strongest evidence: file:line references, test or command output. Leave it out when
you agree. Say it fairly, and do not describe the finding in weaker words than the adversary
used.

```text
You are voting on which findings from a code review must be fixed. You did not write the
change or the findings, and have no stake in either.

Rules: do not edit or commit tracked files, push, comment on GitHub, or start subagents. You
may run things and create scratch files in your own checkout.

Repository: <absolute path of your checkout>, at commit <head SHA>. If that path is not your
own checkout, create one with `git worktree add --detach <scratch dir> <head SHA>` and work
there.

The change: `git diff <base SHA> <head SHA>`

The goal of the change. This is the only standard:
<contents of goal.md, without the "Confirmed by the user" line>

The findings:

<for each finding:>
V<n>
<the finding block exactly as reported: SEVERITY, WHERE, CLAIM, HITS, REPRO, GOT, EXPECTED, FILES>
Developer's objection: <your objection with evidence, or "none">
<end of each finding>

For each finding, decide whether the goal needs it fixed. Rerun the repro, read the code, and
run anything else you need. Judge against the goal, not against your own preferences for how
the code should look.

- FIX: the case the goal is about does not work; or a normal user of the goal's case hits it
  with default settings, ordinary inputs, a normal network and ordinary timing; or it is a real
  security, privacy or data-loss bug, however rare; or, for an overbuild, the goal does not
  need the code and it should be removed.
- NIT: real, but it needs a specific race or ordering of events, a failure during another
  failure, non-default settings, a rare input, or a path outside the goal; or, for an
  overbuild, the goal does need the code.
- NOT REAL: the repro does not show what the finding claims, or the claim is wrong.

Reply in exactly this format, one block per finding:

VOTES: <count>
---
ITEM: V<n>
VOTE: FIX | NIT | NOT REAL
REASON: <one or two sentences, with the evidence you checked>
---
```

## Counting

A finding is fixed when a majority of the voters (2 of 3) vote FIX. Record the tally in the
finding's `vote` field as FIX/NIT/NOT REAL counts, such as `2/1/0`.
