---
title: ForkTrial
emoji: "\U0001F500"
colorFrom: blue
colorTo: green
sdk: gradio
app_file: app.py
pinned: false
license: mit
---

# ForkTrial — let the tests pick the winner when coding agents disagree

Recorded-pilot viewer for ForkTrial, a multi-agent orchestrator that spawns
parallel fix agents on a real GitHub issue and lets executed test evidence —
not an LLM's opinion — pick the winning fork, or abstain.

Measured on SWE-bench Verified (all 8 psf/requests tasks): judge pick
accuracy 1.0, abstention correctness 1.0, resolve rate 0.25 matching the
oracle ceiling vs 0.125 first-fork and random-pick baselines, zero
regressions among picks, pilot spend $0.12219.

Full source, paper draft, and run records:
https://github.com/Ash-projects-personal/forktrial
