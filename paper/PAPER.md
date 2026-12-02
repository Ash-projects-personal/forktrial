# ForkTrial — Paper Outline (6–8 pages, draft to be filled with measured numbers)

Working title: **ForkTrial: Letting the Tests Pick the Winner When Coding
Agents Disagree**

## 1. Introduction (1 page)

- Coding agents are now run in parallel: one issue, several agents, several
  candidate fixes. The missing piece is the commit decision — which branch
  deserves to survive.
- Today that decision is made by reading diffs or by asking an LLM judge for
  its opinion. Both fail the same way: the judge rewards the patch that
  *looks* right.
- ForkTrial's claim: the judge should earn its pick by running executed
  probes. A fork wins only when the project's own tests say it fixes the bug
  and breaks nothing else.
- Contributions: (a) a deployable multi-agent orchestrator — planner, parallel
  fork workers, deterministic evidence judge; (b) a 4-probe evidence battery
  including a live-probe check that catches vacuous passes; (c) measured
  results on 8 real `psf/requests` issues from SWE-bench Verified.

## 2. Related work (1 page)

- **Fork judging as a benchmark.** Taste-Bench (Pan et al., arXiv:2609.25804,
  Oct 2026): 502 fork-choice questions mined from agent rollouts; best model
  59.7%. ForkAudit (NeurIPS 2026 submission): evaluates whether one extra
  quarantined observation improves a meta-agent's pre-commit branch choice
  (+6.3 pp mean). Both are *evaluations of* fork judgment; ForkTrial is the
  *runtime system* that performs it, with probes as the mechanism.
- **Three candidates, tests decide.** FixFork (Devpost, Oct 2026): asks one
  model for three divergent fix hypotheses for a user-supplied failing test
  and keeps the patch the test accepts. Closest prior product. Difference:
  FixFork judges on a single user-supplied test with no strategy planning,
  no regression check, no abstention, and no measurement; ForkTrial plans
  distinct strategies, runs a 4-probe battery (failing tests, regression
  sample, live-probe check, diff scope), abstains when nothing earns a pick,
  and reports judge accuracy on a fixed public task set.
- **Execution as judge.** ForgeJudge (PyPI, May 2026): a single-agent solver
  with a deterministic execution harness and a hand-built 18-task golden set.
  Difference: ForgeJudge grades one agent's patch offline; ForkTrial
  orchestrates several agents live and picks between them.
- **Branch management for agents.** Branching (HN, Nov 2026) syncs and merges
  parallel agents' edits; `forked` (forked.run, Nov 2026) versions agent
  state with git-like branches. Both manage branches; neither judges them.
  BranchGlass (Vento Systems, Nov 2026) judges agent-built versions by
  screenshot and visual diff — for UI work, where ForkTrial's executed-test
  probes do not apply.
- **What is not claimed.** The fork-judging problem is active research (see
  above). ForkTrial's novelty is the shipped evidence-first runtime judge +
  probe battery + abstention, measured on SWE-bench Verified — not the idea
  that forks can be judged.

## 3. System design (1.5 pages)

- Architecture diagram: issue -> Planner -> 3 Fork Workers (parallel) ->
  Probe Runner (isolated git worktrees) -> Evidence Judge -> verdict receipt.
- Planner: one LLM call, 3 strategies that differ in approach.
- Fork workers: one LLM call each; input = issue + top-5 source files by
  local keyword overlap; output = unified diff. No worker sees another
  worker's patch or the gold patch.
- Probe battery (P1–P4), per fork, in an isolated worktree at base_commit:
  P1 FAIL_TO_PASS with patch; P2 PASS_TO_PASS sample (<=10) with patch;
  P3 FAIL_TO_PASS without patch (live-probe check); P4 diff scope.
- Evidence judge: deterministic scoring from probe results only (no LLM).
  Score 100 = all FAIL_TO_PASS pass + no regression. Partial credit by
  fraction passing. Abstain below the all-pass bar. A no-op fork (empty
  diff) scores 0 regardless of test outcomes, since tests passing under
  it were already passing unpatched. Judge never reads patch text beyond
  whether the diff is empty, so a plausible-looking wrong patch cannot
  win on style.
- Deployment: FastAPI service + fork-tree UI; recorded pilot runs served
  without an API key; live runs need `OPENROUTER_API_KEY`.

## 4. Experiment (1 page)

- Data: SWE-bench Verified (500 tasks, 12 repos, MIT); pilot = all 8
  `psf/requests` tasks, listed by instance_id. No cherry-picking: the whole
  requests slice.
- Model: planner `qwen/qwen3-32b`, fork workers `deepseek/deepseek-chat-v3.1`
  via OpenRouter ($0.08/$0.28 and $0.25/$0.95 per 1M in/out tokens).
  Workers use the stronger model because the qwen smoke test (2026-12-01)
  showed it writing patches from its memory of the modern `requests`
  layout instead of the file contents it was given. The switch was made
  after two qwen smoke runs (all 6 forks corrupt) and one deepseek smoke
  run that still failed on diff format, which is why workers write targeted
  edits (FILE / ORIGINAL / REPLACEMENT) instead of unified diffs.
- Baselines: B1 first-fork, B2 random-pick (exact expectation from the
  pass/fail matrix), B3 oracle ceiling (any fork passes).
- Metrics: judge pick accuracy, abstention correctness, resolve rate,
  regression rate, cost/task, wall time/task. Definitions in REAL-DATA-PLAN.md.
- Threats: 8 tasks is a small pilot (requests slice is all that fits a
  laptop-scale probe run in the sprint); qwen3-32b is a mid-size model, so
  absolute resolve rates are low and the measured claim is about *picking*,
  not fixing; PASS_TO_PASS is sampled (<=10) to keep probe time down.

## 5. Results (1.5 pages)

Pilot run: 2026-12-01, all 8 `psf/requests` tasks, 3 forks each (24 forks).
Planner `qwen/qwen3-32b`, fork workers `deepseek/deepseek-chat-v3.1`.
Full per-fork records in `experiments/pilot/results.json` (one record per
task: strategies, edits, diff, probe evidence, spend, wall time).

Table 1 — per-task fork scores (0–100; 100 = all FAIL_TO_PASS pass, no
regression) and the judge's verdict. P3 live = the failing tests actually
fail unpatched; when P3 is not live the fork scores 0 by rule.

| task | fork-0 | fork-1 | fork-2 | P3 live | verdict |
|---|---|---|---|---|---|
| 1142 | 0.0 | **100.0** | 100.0 | yes | pick fork-1 |
| 1724 | 0.0 | 0.0 | 0.0 | no | abstain |
| 1766 | 0.0 | 83.3 | 83.3 | yes | abstain |
| 1921 | **100.0** | 0.0 | 0.0 | yes | pick fork-0 |
| 2317 | 0.0 | 87.5 | 0.0 | yes | abstain |
| 2931 | 50.0 | 0.0 | 50.0 | yes | abstain |
| 5414 | 0.0 | 0.0 | 0.0 | yes | abstain |
| 6028 | 0.0 | 0.0 | 0.0 | yes | abstain |

Table 2 — judge and baseline outcomes (n = 8 tasks).

| metric | ForkTrial | B1 first-fork | B2 random-pick | B3 oracle |
|---|---|---|---|---|
| resolve rate (picked fork passes all FAIL_TO_PASS, no regression) | 0.25 (2/8) | 0.125 (1/8) | 0.125 (expected) | 0.25 (2/8) |
| judge pick accuracy (picks that were correct) | 1.0 (2/2) | — | — | — |
| abstention correctness (abstains where no fork scored 100) | 1.0 (6/6) | — | — | — |
| regressions among picks | 0 | — | — | — |

ForkTrial matched the oracle ceiling on this pilot: whenever a fork scored
100 the judge picked one, and it never picked a fork that scored below 100.
On the 6 harness-clean tasks (excluding 1724 and 2317, below) the judge
picked 2 and abstained 4, all correctly.

Table 3 — cost and wall time (pilot total $0.12219; mean $0.0153/task;
mean wall 84.3 s/task; 4 LLM calls per task). Total build spend for the
run stayed under the $0.30 cap (pilot $0.12 + smoke tests ~$0.07).

Worked example 1 — correct pick (1142, Content-Length on GET). Fork-1's
strategy was "only set Content-Length when a body exists"; its edit guards
`prepare_content_length` with `if body is not None`. The test passes and no
regression test fails, so the judge picked it. Fork-2 also scored 100 with a
different edit; the judge took the first 100 (fork-1). The gold patch does
the same job a different way (skips the `'0'` default for GET/HEAD).

Worked example 2 — correct abstain (2931). Fork-0 and fork-2 both passed
the single failing test, but each regressed one PASS_TO_PASS test, so both
scored 50 and the judge abstained. The regression probe is what stopped a
plausible-looking fix from shipping.

Failure analysis (24 forks): 14 applied cleanly; 9 produced no parseable
edits (the model wrote output that did not follow the FILE / ORIGINAL /
REPLACEMENT format, despite producing 99–536 completion tokens — format
drift, not empty output); 1 failed because the ORIGINAL snippet did not
occur in the file (the model quoted code from memory of a newer version).
Two abstentions are harness limits, not judge errors: on 1724 all 6 failing
tests already pass unpatched on this stack (the bug does not reproduce on
Python 3, so P3 is not live and every fork scores 0 by rule); on 2317 the
best fork scored 87.5, matching the gold patch's own ceiling — one test
hardcodes `https://httpbin.org/redirect/5` and cannot pass offline.
One measurement artifact: on 1766 a fork whose three edits were all no-ops
(original == replacement, empty diff) scored 83.3, because 5 of 6 failing
tests already pass unpatched. Partial credit counts pre-existing passes, so
the score alone is not a fix-quality measure — the 100-point pick threshold
is the gate that keeps partial and no-op forks out. Table 1 shows the pilot
as recorded; a no-op penalty added on 2026-12-02 (empty diff scores 0, and
the judge can never pick a no-op fork) was checked by re-scoring the
recorded pilot evidence locally: exactly that one fork score changes,
83.3 → 0.0, and every verdict and summary number is unchanged.

## 6. Limitations and future work (0.5 page)

- Pilot is one repo, 8 tasks, one mid-size model. Next: the 19-task pytest
  slice, then django; a stronger fork model; planner distinctness measured
  automatically; live deployment running the full 500-task set as a public
  scoreboard.
- Edit-format compliance was 15/24 forks (62.5%): 9 forks produced no
  parseable edits. A tolerant edit parser (extra/missing fences, bold
  labels, blank lines, CRLF; snippets preserved verbatim) was added on
  2026-12-02 and is covered by unit tests; how many of the 9 pilot forks
  it would have recovered is not re-measured, as no new model run was
  made.
- The evidence score gives partial credit for tests that already pass
  unpatched, so a no-op fork scored 83.3 on 1766 in the recorded pilot.
  The no-op penalty (empty diff scores 0, judge never picks a no-op fork)
  closes that gap without touching the 100-point pick rule; re-scoring
  the recorded evidence changed only that fork's score (see Section 5).

## 7. Conclusion (0.5 page)

- Forks are cheap; judgment is the bottleneck. Evidence-first judging with a
  probe battery and honest abstention turns parallel agents from a merging
  problem into a measured commit gate.

## References

- Jimenez et al., SWE-bench (2024); SWE-bench Verified, princeton-nlp
  (Hugging Face).
- Pan et al., Taste-Bench, arXiv:2609.25804 (Oct 2026).
- ForkAudit, NeurIPS 2026 submission (miltonyan.com/research/forkaudit).
- FixFork, Devpost (Oct 2026), github.com/tuyentran4992/fixfork.
- ForgeJudge, PyPI (May 2026), github.com/ahmedEid1/forgejudge.
- Branching, news.ycombinator.com/item?id=44387466 (Nov 2026).
- forked, forked.run (Nov 2026). BranchGlass, ventosystems.com/branchglass
  (Nov 2026).
