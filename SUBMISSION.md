# Devpost submission draft — Zyrelyx Global AI Hackathon (DO NOT SUBMIT YET)

Submission happens after the parent review. Deadline: Dec 31, 2026, 10:15 AM EST (extended from Dec 7;
verified on the official Devpost page Dec 6, 2026). Manage page:
https://devpost.com/submit-to/32231-zyrelyx-global-ai-hackathon/manage/submissions

## Title

ForkTrial — Let the Tests Pick the Winner When Coding Agents Disagree

## Tagline

A multi-agent orchestrator that spawns parallel fix agents on a real GitHub
issue and lets executed test evidence — not an LLM's opinion — pick the
winning fork.

## Description (draft)

Coding agents are now run in parallel: one issue, several agents, several
candidate fixes. The missing piece is the commit decision — which branch
deserves to survive. Today that decision is made by reading diffs or asking
an LLM judge for its opinion, and both fail the same way: the judge rewards
the patch that looks right.

ForkTrial is a multi-agent system that fixes that. A planner agent
splits a real GitHub issue into three distinct fix strategies. Three fork
agents each write a patch for one strategy. A probe runner executes the
project's own tests against every fork in an isolated git worktree — failing
tests, a regression sample, a live-probe check that catches vacuous passes,
and a diff-scope probe. A deterministic evidence judge scores each fork on
that executed evidence alone and picks the winner, or abstains when no fork
earns it; a no-op fork (empty diff) scores 0 and can never be picked. The
judge never reads patch text beyond whether the diff is empty.

Measured on SWE-bench Verified: the judge picked 2 of 8 tasks and abstained
on 6; pick accuracy 1.0 (2/2 picks correct) and abstention correctness 1.0
(6/6 correct). ForkTrial's resolve rate was 0.25 (2/8), matching the oracle
ceiling and doubling the first-fork baseline (0.125) and random pick (0.125),
with zero regressions among picks. Pilot model spend $0.12219 (mean $0.0153
per task, mean wall 84.3 s per task). The pilot covers all 8 psf/requests
tasks; every number in the repo comes from a recorded run, and the run
records ship with the code.

## Links (TO FILL)

- Live deployment: [TO FILL — HF Spaces or Render URL once deployed]
- Source code: https://github.com/Ash-projects-personal/forktrial
- Demo video: [TO FILL — Ash records; script in DEMO-SCRIPT.md]

## Built with

Python, FastAPI, qwen/qwen3-32b planner + deepseek/deepseek-chat-v3.1 fork
workers (OpenRouter), SWE-bench Verified, git worktrees, pytest.

## Submission checklist (Devpost requirements, verified Dec 1, 2026)

- [ ] Live deployment link (deployment pending — see DEPLOYMENT-NOTE.md)
- [x] Source code link: https://github.com/Ash-projects-personal/forktrial (public, pushed 2026-12-03)
- [ ] Technical walkthrough video (Ash records; script ready)
- [x] Day-2 hardening (2026-12-02): no-op penalty (empty diff scores 0,
      judge never picks a no-op fork) and tolerant edit parser; unit
      tests 22/22 passing, no model spend. Re-scoring the recorded pilot
      evidence changed one fork score (1766 no-op, 83.3 → 0.0) and no
      verdict or summary number
- [x] All core code written during the Dec 1–31 sprint window (extended) (yes — this repo
      was created Dec 1, 2026; third-party components credited in README)
- [x] Solo entry, registered Nov 30 on Devpost (confirm on the Devpost form)
