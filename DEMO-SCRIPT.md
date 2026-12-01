# Demo video script — ForkTrial (for Ash to record, max 3 minutes)

Record after the live deployment is up. Screen-record the deployed app;
no face cam needed. Speak in your own words; the lines below are a guide,
not a teleprompter.

## 0:00–0:20 — The problem

"When you run coding agents in parallel, you get three different fixes for
one bug. Somebody has to decide which one ships — and right now that decision
is a human reading diffs, or an LLM judge giving its opinion. Both reward
the patch that looks right."

## 0:20–0:50 — The system

"ForkTrial is a multi-agent orchestrator. A planner splits a real GitHub
issue into three different fix strategies. Three fork agents each write a
patch. Then a probe runner executes the project's own tests against every
fork in an isolated git worktree — the failing tests, a regression sample,
and a live-probe check that proves the test can actually catch the bug.
A deterministic judge scores the forks on that evidence alone and picks the
winner — or abstains when nothing earns it. The judge never reads the patch."

## 0:50–1:50 — Live demo (on the deployed app)

1. Open the deployed app. Show the pilot summary table: [READ THE NUMBERS
   OFF experiments/pilot/results.json — judge pick accuracy, resolve rate
   vs the first-fork and random baselines, total spend].
2. Open one task where the judge picked correctly. Point at the fork table:
   three strategies, three scores, the winner's failing tests all green.
3. Open one task where the judge abstained. Say why: no fork passed all
   failing tests, so it refused to guess — "that refusal is the feature."
4. Show the verdict receipt JSON for one run (evidence per probe).

## 1:50–2:30 — Why it matters

"Forks are cheap now; judgment is the bottleneck. ForkTrial turns parallel
agents from a merging problem into a measured commit gate — and every number
on this page comes from a recorded run on real SWE-bench Verified issues,
not a slide."

## 2:30–3:00 — Close

"Code and paper draft are on GitHub, link below. The live deployment is
running the same pilot you just saw."

## B-roll / shots list

- Deployed app home page (summary table)
- One picked task card, fork scores visible
- One abstained task card
- Verdict receipt JSON (scroll slowly)
- Repo README (brief, 3 seconds)
