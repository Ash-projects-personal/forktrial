# ForkTrial — Real-Data Plan (Zyrelyx Round 1)

Project: ForkTrial (working name ForkSight in the radar queue; renamed after the
name check — see NOVELTY-AND-NAME-CHECK.md). A multi-agent orchestrator that
spawns parallel fork agents on a real GitHub issue, then lets an evidence judge
pick the winning fork by running executed probes — never by reading the code
and guessing.

## Real datasets (all public, no synthetic data anywhere)

1. **SWE-bench Verified** — `princeton-nlp/SWE-bench_Verified`, Hugging Face.
   - 500 tasks, human-verified subset of SWE-bench (Jimenez et al., 2024;
     verified by OpenAI annotators). Each task is a real GitHub issue + the
     real merged PR that fixed it, from 12 Python repos, with FAIL_TO_PASS and
     PASS_TO_PASS test lists. License: MIT (dataset repo).
   - Verified live 2026-12-01 via the Hugging Face datasets-server API:
     500 rows returned; repo counts: django 231, sympy 75, sphinx 44,
     matplotlib 34, scikit-learn 32, astropy 22, pydata/xarray 22,
     pytest-dev/pytest 19, pylint-dev/pylint 10, psf/requests 8,
     mwaskom/seaborn 2, pallets/flask 1.
   - Difficulty labels in the release: <15 min fix 194, 15 min–1 hour 261,
     1–4 hours 42, >4 hours 3.
2. **Pilot pool: all 8 `psf/requests` tasks** (the full set, not a cherry-picked
   subset): psf__requests-1142, -1724, -1766, -1921, -2317, -2931, -5414,
   -6028. `requests` is small, pure Python, and its test suite runs in
   seconds, so every probe result in the paper is reproducible on a laptop.
   The gold patch and test patch for each task come from the dataset itself;
   they are used ONLY as the oracle (to run the tests), never shown to the
   fork agents.
3. **Scale-up pool (if time allows before Dec 5):** the 19 pytest-dev/pytest
   tasks. Not promised; only reported if actually run.

## Real-life scenarios

- A maintainer receives a bug report on `requests` (e.g. a redirect loop, a
  header handling bug) and wants three different fix approaches tried in
  parallel, with the tests — not an LLM's opinion — deciding which one ships.
- A team running coding agents in parallel (Cursor background agents, etc.)
  needs a commit gate: which branch deserves to survive? ForkTrial is that
  gate, as a deployable service with a fork-tree view and a verdict receipt.

## System (what is built)

- **Planner agent** (1 LLM call): reads the issue, writes 3 distinct fix
  strategies that differ in approach, not wording.
- **Fork worker agents** (3 LLM calls, one per strategy): each writes a
  unified-diff patch for its strategy, given the issue + the most relevant
  source files (picked by local keyword overlap, no model cost).
- **Probe runner** (no LLM): per fork, in an isolated git worktree at the
  task's base commit — applies the dataset test patch, applies the fork
  patch, and runs a 4-probe evidence battery:
  - P1 failing-test probe: FAIL_TO_PASS tests with the patch applied.
  - P2 regression probe: a PASS_TO_PASS sample (up to 10) with the patch.
  - P3 live-probe check: FAIL_TO_PASS tests WITHOUT the patch must fail —
    proves the probe can actually catch the bug (a vacuous pass is scored 0).
  - P4 diff-scope probe: files/lines changed (static, from the diff).
- **Evidence judge** (deterministic, no LLM): scores each fork from probe
  evidence only. Pick the highest scorer; abstain with "no evidence" when no
  fork passes all FAIL_TO_PASS tests. The judge never reads patch text.
- **Web app**: fork-tree view, per-probe evidence, verdict receipt JSON.

## Baselines (measured, same tasks, same model)

- **B1 single-fork baseline**: fork 1 alone, no judge — resolve rate of
  taking the first strategy every time.
- **B2 random-pick baseline**: expected resolve rate of picking a fork at
  random, computed exactly from the per-fork pass/fail matrix (no extra
  model calls).
- **B3 oracle ceiling**: tasks where at least one fork passed (the best any
  picker could do on this fork set).

## Metrics (exact definitions)

- **Judge pick accuracy**: fraction of tasks where the judge's pick is a fork
  whose FAIL_TO_PASS tests all pass, among tasks where at least one fork
  passes. (The judge's job is picking, not fixing.)
- **Abstention correctness**: fraction of tasks with no passing fork where
  the judge abstained instead of picking.
- **Resolve rate**: tasks where the picked fork passes all FAIL_TO_PASS and
  breaks no sampled PASS_TO_PASS, over all 8 tasks. Reported for ForkTrial,
  B1, and B2.
- **Regression rate**: picked forks that break a sampled PASS_TO_PASS test.
- **Cost per task** (USD, from OpenRouter usage on every call) and **wall
  time per task** (seconds, measured).

## Model and budget

- Model: planner `qwen/qwen3-32b` ($0.08/$0.28 per 1M in/out tokens);
  fork workers `deepseek/deepseek-chat-v3.1` ($0.25/$0.95 per 1M in/out).
  Workers use the stronger model because the qwen smoke test (2026-12-01)
  showed it generating patches from its memory of the modern `requests`
  layout (`src/`, type annotations) instead of the provided old file
  contents, so all three patches failed to apply.
- OpenRouter key balance at run start: $0.53004561 remaining of a $10 limit
  (usage $9.46995439). Run cap for this build: $0.30.
- Pilot estimate: 8 tasks x (1 planner + 3 worker) calls; planner ~$0.0006,
  workers ~$0.004 each = ~$0.013/task, ~$0.10 for the pilot.
  MEASURED 2026-12-01: pilot total $0.12219, mean $0.0153/task, mean wall
  84.3 s/task. Total build spend (pilot + 5 smoke tests) ~$0.19, under the
  $0.30 run cap.
- Every call goes through the approved OpenRouter helper
  (`~/workspace/custom-connectors/custom.openrouter/bin/openrouter.py chat`),
  which carries the credential; no key ever enters code, logs, or files.
- Spend is logged per call in `experiments/pilot/spend-log.json`.

## What is NOT claimed

- No claim that ForkTrial beats frontier coding agents. The measured claim is
  narrow: on 8 real `requests` tasks, an evidence judge picks the passing
  fork more reliably than first-fork and random baselines.
- No synthetic data is used as evidence. The only model-generated text in the
  experiment is the fork patches themselves, which are the thing being
  measured.
- The gold patch is never shown to any agent and never used to score
  anything except as the test oracle (the dataset's own test patch).

## Probe environment

- Tests run under Python 3.9 (period-correct for the 2020-2024 `requests`
  tasks; the old vendored urllib3 cannot import on 3.12) with pytest 7.4,
  pytest-httpbin, pytest-mock, pytest-timeout, urllib3<2, chardet, idna,
  certifi.
- The old test suite builds its URLs from the `HTTPBIN_URL` env var
  (default: the public httpbin.org). The probe runner starts a local
  threaded httpbin server (`forktrial/httpbin_server.py`) and points
  `HTTPBIN_URL` at it, exactly as the official SWE-bench harness does.
  Without this, the httpbin tests hit the public internet and hang behind
  the egress proxy (found 2026-12-01: the multipart POST test hung for
  400s; standalone the same POST against a local server answers in
  milliseconds).
- Harness validation: `experiments/pilot/goldcheck.py` confirms every
  task's FAIL_TO_PASS tests fail unpatched (P3 live) and pass with the
  dataset gold patch applied.

## Reproduction

- `experiments/pilot/run_pilot.py` re-runs the whole pilot from
  `experiments/pilot/tasks.json` (frozen dataset rows) and writes
  `experiments/pilot/results.json` + `spend-log.json`.
- `README.md` lists the exact commands, Python version, and dependency pins.
