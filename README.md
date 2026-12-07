# ForkTrial — let the tests pick the winner when coding agents disagree

A multi-agent orchestrator for the Zyrelyx Global AI Hackathon (Round 1 Open
Global Sprint, Dec 1–31, 2026, extended). When several coding agents tackle the same
GitHub issue, ForkTrial spawns one fork agent per fix strategy, runs the
project's own tests against every fork in an isolated git worktree, and lets
a deterministic evidence judge pick the winner — or abstain when no fork
earns it. The judge never reads patch text beyond whether the diff is
empty, so a plausible-looking wrong patch cannot win on style.

## How it works

1. **Planner agent** (1 LLM call): reads a real GitHub issue and writes 3
   fix strategies that differ in approach.
2. **Fork worker agents** (3 LLM calls): each writes targeted edits for
   one strategy — FILE + ORIGINAL snippet copied exactly from the provided
   file contents + REPLACEMENT — from the issue + the most relevant source
   files (picked by local keyword overlap at the task's base commit — no
   model cost). Edits apply by exact string replacement; a unified diff is
   produced by `git diff` afterwards. (An earlier version asked for unified
   diffs directly; every smoke-test diff came back corrupt, so the format
   changed.) The edit parser tolerates formatting drift around the format
   (extra or missing code fences, bold labels, blank lines, CRLF) while
   preserving the snippets themselves verbatim.
3. **Probe runner** (no LLM): per fork, in an isolated worktree at the
   task's base commit, a 4-probe evidence battery —
   - P1: FAIL_TO_PASS tests with the patch applied
   - P2: PASS_TO_PASS sample (up to 10) with the patch applied
   - P3: live-probe check — the failing tests must fail WITHOUT the patch,
     or the probe is vacuous and the fork scores 0
   - P4: diff scope (files/lines changed); an empty diff marks a no-op
     fork, which scores 0 — tests passing under it were already passing
     unpatched
4. **Evidence judge** (deterministic, no LLM): scores forks on probe evidence
   only. A pick requires a perfect score from a fork with a non-empty
   diff: all failing tests pass, no regression. Otherwise it abstains
   with "no evidence".

## Measured results

Pilot: all 8 `psf/requests` tasks from SWE-bench Verified (500 real GitHub
issues, human-verified). Planner `qwen/qwen3-32b`, fork workers
`deepseek/deepseek-chat-v3.1` via OpenRouter. Full numbers in
`experiments/pilot/results.json`; the paper draft is in `paper/PAPER.md`.

> **Numbers below are filled in from the recorded pilot run. No number here
> is claimed without a run behind it.**

Pilot run, 2026-12-01 (8 tasks, 3 forks each, 24 forks):

- **Judge picked 2 of 8 tasks** (1142, 1921); both picks scored 100 — all
  failing tests pass, zero regressions among picks.
- **Judge pick accuracy 1.0** (2/2 picks correct) and **abstention
  correctness 1.0** (6/6 abstentions correct — no fork scored 100 on those
  tasks). ForkTrial matched the oracle ceiling: resolve rate **0.25**
  (2/8) vs first-fork baseline 0.125 (1/8) and random-pick 0.125.
- **Fork outcomes:** 14 of 24 applied cleanly; 9 produced no parseable
  edits (format drift); 1 failed on a snippet the model quoted from memory.
- **Cost:** $0.12219 for the pilot (mean $0.0153/task, mean wall 84.3 s/task).
  Total build spend stayed under the $0.30 run cap.
- **Harness limits (reported separately):** 1724 — the bug does not
  reproduce on this stack, so the probe is not live and every fork scores 0
  by rule; 2317 — best fork 87.5, matching the gold patch's own ceiling
  (one test hardcodes `https://httpbin.org/redirect/5` and cannot pass
  offline).
- **Day-2 hardening (2026-12-02, no new model run):** the no-op penalty
  and tolerant edit parser described above. Re-scoring the recorded pilot
  evidence with the penalty changes exactly one fork score — the 1766
  no-op fork, 83.3 → 0.0 — and no verdict or summary number (resolve rate
  stays 0.25). Parser recovery on the 9 format-drift forks is not
  re-measured; the parser is covered by unit tests instead.

## Run it yourself

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tests/test_forktrial.py        # unit tests (no model calls)

# Pilot data (already frozen in experiments/pilot/tasks.json) and repo:
git clone https://github.com/psf/requests.git repos/requests

# Test environment: Python 3.9 (period-correct for the 2020-2024 requests
# tasks; the old vendored urllib3 cannot import on 3.12):
uv python install 3.9
uv venv --python 3.9 .venv-test39
uv pip install --python .venv-test39/bin/python \
  "pytest<8" pytest-httpbin pytest-mock pytest-timeout \
  "urllib3<2" chardet idna certifi

# One task (uses the shared OpenRouter key; ~$0.015):
.venv/bin/python -m forktrial.cli run --instance-id psf__requests-1142 \
  --python .venv-test39/bin/python

# Full pilot (8 tasks, ~$0.12 of model spend):
.venv/bin/python -m forktrial.cli pilot --python .venv-test39/bin/python
```

## Web app

```bash
.venv/bin/uvicorn forktrial.app:app --host 0.0.0.0 --port 8000
```

Browse the recorded pilot runs at http://localhost:8000. No API key is
needed to view recorded runs. The web app starts no live runs; live runs
go through the CLI with `OPENROUTER_API_KEY` in the environment.

## Deploy (free tier)

- **Hugging Face Spaces** (Gradio SDK, free): create a Gradio Space and
  upload the four files in `hf-space/` (`README.md`, `app.py`,
  `requirements.txt`, `results.json`). Docker Spaces are paid-only, so do
  not pick the Docker SDK. Needs the owner's Hugging Face login.
- **Render free tier** (fallback): `render.yaml` is included (Docker,
  free plan, branch `main`, health check `/api/health`); the Dockerfile
  binds `$PORT` when the host sets it, else 7860. Needs the owner's
  Render login. No card is entered at any step, and no API key is set:
  both hosts serve recorded runs only.

## Project layout

- `forktrial/` — orchestrator, planner/worker agents, probe runner, judge,
  FastAPI app, CLI
- `tests/` — unit tests for the deterministic parts (22 tests, no model calls)
- `experiments/pilot/` — frozen task rows (`tasks.json`), run records and
  spend log (`results.json`)
- `paper/` — paper draft (`PAPER.md`, 6–8 page outline with results section)
- `web/` — single-page fork-tree UI
- `REAL-DATA-PLAN.md` — datasets, baselines, metrics, budget
- `NOVELTY-AND-NAME-CHECK.md` — prior art (incl. FixFork, ForkAudit,
  Taste-Bench, ForgeJudge) and the name check that rejected ForkSight,
  ForkLens, ForkProof, ForkProbe, and ForkJudge
- `SUBMISSION.md` — Devpost submission draft
- `DEMO-SCRIPT.md` — demo video script for the presenter

## Name note

"ForkTrial" was screened by web + GitHub search on 2026-12-01 (no exact-name
hits). That screening is not a legal trademark clearance; no USPTO or
trademark-register check has been run.

## License

MIT. SWE-bench Verified is MIT-licensed; `requests` is Apache 2.0.
Third-party components are credited in `REAL-DATA-PLAN.md` and in the paper.
