# ForkTrial — Novelty Check + Name Check (2026-12-01)

Concept (from the radar queue, 2026-10-27): **ForkSight** — evidence-first
fork judging: a judge earns its pick by running executed probes (failing
test, reproduction, file read), not by reasoning longer. Multi-agent
orchestrator: planner -> parallel fork workers -> probe runner -> judge.

## Novelty check (web + GitHub + papers, 2026-12-01)

### Closest prior art found

1. **FixFork** (Devpost, Oct 2026; github.com/tuyentran4992/fixfork) —
   CLOSEST. Takes a Python repo + a failing test command, asks one model
   (Nemotron 3 Super 120B) for three divergent fix hypotheses, runs each on
   its own forked branch, and the project's own tests decide if any patch is
   kept. Differences from ForkTrial: FixFork judges on ONE user-supplied
   failing test; no planner decomposing the issue into distinct strategies;
   no regression (PASS_TO_PASS) check; no live-probe check against vacuous
   passes; no abstention; no measurement on a fixed public task set; a
   maintainer CLI, not a deployed multi-agent orchestrator with a fork-tree
   UI and verdict receipts. ForkTrial's new pieces are the planner, the
   4-probe evidence battery, deterministic evidence-only judging with
   abstention, and the measured judge-accuracy experiment on SWE-bench
   Verified.
2. **ForkAudit** (NeurIPS 2026 submission, miltonyan.com/research/forkaudit)
   — an evaluation protocol for meta-agent pre-commit branch selection
   (+6.3 pp from one quarantined observation). A benchmark, not a product;
   ForkTrial is the runtime system that performs the judging.
3. **Taste-Bench** (arXiv:2609.25804, Oct 2026) — 502 fork-choice questions,
   best model 59.7%. A benchmark of fork judgment, not a judging system.
4. **ForgeJudge** (PyPI, May 2026; github.com/ahmedEid1/forgejudge) — a
   single-agent solver with a deterministic execution-as-judge harness and a
   hand-built 18-task golden set. Grades ONE agent's patch offline; ForkTrial
   orchestrates SEVERAL agents live and picks between them on 500 real
   SWE-bench Verified issues.
5. **BranchGlass** (ventosystems.com/branchglass, Nov 2026) — judges
   agent-built app versions by live preview + visual diff, one-key verdicts.
   UI/screenshot judging; ForkTrial judges code by executed tests. Different
   domain (visual vs code correctness).
6. **Branching** (HN, Nov 2026) — syncs/merges parallel agents' edits.
   Manages branches; does not judge them.
7. **forked** (forked.run, Nov 2026) — git-like versioning of agent state.
   Infrastructure for branching; no judging.
8. **ForkSCOPE** (arXiv:2609.12438) — human-AI charting of forking paths in
   data analysis. Different domain (analysis multiverse, not code fixes).
9. **ForkDPO / silent forks** (arXiv:2610.24949) — training method that cuts
   over-defensive behavior at silent forks. A training-time method, not a
   runtime judge.
10. **FORK** (AI Tinkerers Hong Kong hackathon entry, Sep 2026) — branches an
    agent's work across two briefs to A/B test it. Tests an agent against two
    briefs; does not judge competing code fixes by executed probes.

### Verdict

The angle is genuinely original as a shipped system: a deployed multi-agent
orchestrator whose judge picks between competing fix forks using a 4-probe
executed-evidence battery with abstention, measured on SWE-bench Verified.
The fork-judging space is active research (Taste-Bench, ForkAudit) and one
close product exists (FixFork); the paper's Related Work section names all
of them and states exactly what ForkTrial adds. No claim is made to the idea
of judging forks in general.

## Name check (2026-12-01)

Screening only: web search + GitHub search. This is NOT a legal trademark
clearance.

### Rejected names

- **ForkSight** (radar working name) — REJECTED. Garmin ships a "Forksight"
  mode on Edge 1050 cycling computers (Garmin software update, Aug 2025);
  "Forks Insight" is also a 2018 ICSE poster on GitHub fork overviews.
  Prior use in a shipped product.
- **ForkLens** — REJECTED. "Forklens" is a published astrophysics program
  (arXiv:2301.02986, A&A 683, A209, 2024; github.com/zhangzzk/forklens;
  ASCL 2407.004) for weak-lensing shear measurement. Prior use with a GitHub
  repo of the same name.
- **ForkProof** — REJECTED. forkproof.com is a smart-contract pre-audit
  security review company. Prior use, live commercial site.
- **ForkProbe** — REJECTED. An AI skill-selection tool (GitHub, submitted to
  the OpenAI 2026 hackathon). Prior use in the same agent-tooling space.
- **ForkJudge** — REJECTED. Too close to ForgeJudge (PyPI, May 2026), an
  execution-as-judge SWE agent harness in the same domain; one letter apart
  invites confusion.

### Chosen name

- **ForkTrial** — no hits for this exact name in web/GitHub/PyPI screening
  (searched 2026-12-01: "ForkTrial" OR "ForkSieve" OR "ForkRank" OR
  "ForkOrdeal" software github — results returned only unrelated `forked`
  tooling). Sensible (each fork is put on trial by executed tests), easy to
  remember, unique in screening. Not checked against the USPTO or any
  trademark register — that clearance is still open and is stated as such in
  the README.
- Also checked against Ash's existing project names: no clash with
  CollapseWatch, AcidTest, FreshEyes, FileDrawer, ForgetCheck, ProofRun,
  Pact, Trustrun, VerificaLey, Checkgrain, Lexsi, ScoreGraft, SelfTrial,
  Toggle Wars, SafeOSE, EgressTap, MonitorScore, RuleRot.
