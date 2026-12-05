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

1. Open the deployed app. Read the pilot summary off the page (source:
   experiments/pilot/results.json): judge pick accuracy 1.0 (2/2 picks),
   abstention correctness 1.0 (6/6), resolve rate 0.25 vs first-fork
   0.125 and random-pick 0.125, oracle ceiling 0.25, zero regressions
   among picks, pilot spend $0.12219, mean wall 84.3 s per task.
2. Open psf__requests-1142 (judge picked fork 2, score 100). Point at the
   fork table: three strategies, three scores, the winner's failing
   tests all green.
3. Open psf__requests-1766 (judge abstained, best real score 83.3; the
   empty-diff fork scores 0 under the no-op penalty). Say why: no fork
   passed all failing tests, so it refused to guess — "that refusal is
   the feature."
4. Show the verdict line / receipt JSON for one run (evidence per probe).
   On the Gradio Space it is the Verdict line at the top of the task
   view; on Render it is /api/runs/psf__requests-1142.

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
