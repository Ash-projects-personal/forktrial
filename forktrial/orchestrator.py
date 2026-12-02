"""Orchestrator: planner -> fork workers -> probe runner -> evidence judge.

The multi-agent flow for one SWE-bench Verified task:

  1. Planner agent (1 LLM call): 3 fix strategies that differ in approach.
  2. Fork worker agents (3 LLM calls, one per strategy): each writes
     targeted edits for its strategy, from the issue + relevant source
     files read AT the task's base commit.
  3. Probe runner (no LLM): the 4-probe evidence battery per fork, in
     isolated git worktrees.
  4. Evidence judge (deterministic, no LLM): scores forks on probe evidence
     only and picks the winner — or abstains when no fork passes all
     FAIL_TO_PASS tests.

The gold patch is never shown to any agent. The judge never reads patch text.
Every LLM call's tokens and cost are recorded in the returned run record.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import llm
from .data import parse_test_list, select_files_at_revision
from .httpbin_server import LocalHttpbin
from .patches import parse_edits
from .probes import is_noop_evidence, probe_fork, probe_p3_live, score_evidence

PLANNER_SYSTEM = (
    "You are a senior Python engineer planning fixes for a real bug report. "
    "Output three fix strategies that differ in APPROACH, not wording. "
    "Each strategy is one short paragraph: what to change and why. "
    "Number them 1, 2, 3. No code."
)

PLANNER_MODEL = "qwen/qwen3-32b"
# Fork workers need a stronger coding model: qwen3-32b generated patches
# from its memory of the modern requests layout (src/, type annotations)
# instead of the provided old file contents, so every patch failed to
# apply (smoke test 2026-12-01). DeepSeek V3.1 grounds on the context.
WORKER_MODEL = "deepseek/deepseek-chat-v3.1"

WORKER_SYSTEM = (
    "You are a senior Python engineer fixing a real bug. Do NOT write a "
    "unified diff — write targeted edits instead. For each change, output "
    "exactly this format:\n"
    "FILE: <exact path from the prompt>\n"
    "ORIGINAL:\n```\n<exact lines copied from the file contents above>\n```\n"
    "REPLACEMENT:\n```\n<the new lines>\n```\n"
    "Rules: copy the ORIGINAL lines character-for-character from the file "
    "contents in the prompt (same indentation, same text) so they match "
    "exactly; keep each ORIGINAL short (5-15 lines) and unique in its "
    "file; only use the file paths listed in the prompt; at most 3 edits; "
    "no other text."
)


def plan_strategies(task: dict, caller=llm.chat) -> tuple[list[str], dict]:
    """Planner agent: 3 distinct strategies for the issue. Returns (strategies, spend)."""
    issue = task["problem_statement"][:6000]
    result = caller(
        f"Bug report for the {task['repo']} repo:\n\n{issue}\n\n"
        "Propose 3 fix strategies that differ in approach.",
        system=PLANNER_SYSTEM,
        max_tokens=3000,
        model=PLANNER_MODEL,
    )
    spend = {"prompt_tokens": result.prompt_tokens,
             "completion_tokens": result.completion_tokens,
             "cost_usd": result.cost_usd, "model": result.model}
    strategies = parse_strategies(result.text)
    return strategies, spend


def parse_strategies(text: str) -> list[str]:
    """Split planner output into 3 numbered strategy paragraphs."""
    if not text or text.strip() == "None":
        return []
    parts = []
    current = []
    for line in text.splitlines():
        stripped = line.strip()
        if len(parts) < 3 and stripped[:2] in ("1.", "2.", "3.") and current:
            parts.append(" ".join(current).strip())
            current = [stripped[2:].strip()]
        elif len(parts) < 3 and stripped[:2] in ("1.", "2.", "3."):
            current = [stripped[2:].strip()]
        elif current:
            current.append(stripped)
    if current:
        parts.append(" ".join(current).strip())
    return [p for p in parts if p][:3]


def run_worker(task: dict, strategy: str, repo_root: Path,
               caller=llm.chat) -> tuple[list[dict], str, dict]:
    """One fork worker: edits for one strategy. Returns (edits, raw, spend)."""
    files = select_files_at_revision(repo_root, task["base_commit"],
                                     task["problem_statement"])
    context = "\n\n".join(
        f"--- {name} ---\n{contents}" for name, contents in files
    )
    file_list = ", ".join(name for name, _ in files)
    prompt = (
        f"Repo: {task['repo']}\n\nBug report:\n{task['problem_statement'][:4000]}\n\n"
        f"Fix strategy for this fork:\n{strategy}\n\n"
        f"Relevant source files (use these EXACT paths; "
        f"do not invent paths):\n{file_list}\n\n"
        f"File contents:\n{context}\n\n"
        "Write the fix as targeted edits for this strategy only, in the "
        "FILE / ORIGINAL / REPLACEMENT format."
    )
    result = caller(prompt, system=WORKER_SYSTEM, max_tokens=6000,
                    model=WORKER_MODEL)
    spend = {"prompt_tokens": result.prompt_tokens,
             "completion_tokens": result.completion_tokens,
             "cost_usd": result.cost_usd, "model": result.model}
    return parse_edits(result.text), result.text, spend


def _fork_passed(evidence: dict) -> bool:
    """A fork counts as passing only at a perfect score with a real patch.

    The no-op check is defense in depth: score_evidence already zeroes
    empty-diff forks, but a stale or hand-built record must never let a
    fork that changed nothing count as a fix.
    """
    return evidence.get("score", 0) >= 100.0 and not is_noop_evidence(evidence)


def judge(fork_evidences: list[dict]) -> dict:
    """Deterministic evidence judge. Picks the highest scorer, or abstains.

    A pick requires a perfect score (all FAIL_TO_PASS pass, no regression)
    from a fork with a non-empty diff. Ties go to the lowest fork index.
    Returns the verdict.
    """
    best_idx, best_score = None, -1.0
    for i, ev in enumerate(fork_evidences):
        if is_noop_evidence(ev):
            continue
        score = ev.get("score", 0)
        if score > best_score:
            best_idx, best_score = i, score
    if best_idx is None and fork_evidences:
        best_score = 0.0  # every fork was a no-op
    if best_idx is None or best_score < 100.0:
        return {"decision": "abstain", "picked_fork": None,
                "reason": "no fork passed all failing tests without regression",
                "best_score": best_score}
    return {"decision": "pick", "picked_fork": best_idx,
            "reason": "highest evidence score; all failing tests pass, no regression",
            "best_score": best_score}


def run_task(task: dict, repo_path: Path, work_root: Path, python: str,
             caller=llm.chat, n_forks: int = 3) -> dict:
    """Run the full ForkTrial flow for one task. Returns the run record."""
    started = time.time()
    record: dict = {"instance_id": task["instance_id"], "repo": task["repo"],
                    "base_commit": task["base_commit"], "spend": []}
    fail_to_pass = parse_test_list(task["FAIL_TO_PASS"])
    pass_to_pass = parse_test_list(task["PASS_TO_PASS"])
    record["fail_to_pass"] = fail_to_pass
    record["pass_to_pass_sample"] = pass_to_pass[:10]

    strategies, spend = plan_strategies(task, caller=caller)
    record["strategies"] = strategies
    record["spend"].append({"agent": "planner", **spend})
    # Fall back to generic strategies if the planner returned too few.
    while len(strategies) < n_forks:
        strategies.append(
            f"Fallback strategy {len(strategies) + 1}: fix the root cause "
            "directly at the site named in the bug report, with a minimal change."
        )
    strategies = strategies[:n_forks]

    # P3 live-probe check once per task (shared across forks). All probes
    # run against the local httpbin server (see httpbin_server.py).
    with LocalHttpbin():
        p3 = probe_p3_live(repo_path, task["base_commit"], work_root, python,
                           task["test_patch"], fail_to_pass)
        record["p3_live_check"] = {k: v for k, v in p3.items() if k != "tail"}
        p3_live = bool(p3.get("live"))

        forks = []
        for i, strategy in enumerate(strategies):
            edits, raw, spend = run_worker(task, strategy, repo_path, caller=caller)
            record["spend"].append({"agent": f"fork-{i}", **spend})
            evidence = probe_fork(repo_path, task["base_commit"], work_root,
                                  python, edits, task["test_patch"],
                                  fail_to_pass, pass_to_pass)
            evidence["p3_live"] = p3_live
            evidence["score"] = score_evidence(evidence)
            forks.append({"strategy": strategy, "edits": edits,
                          "diff": evidence.get("diff", ""),
                          "evidence": evidence})
    record["forks"] = forks
    record["verdict"] = judge([f["evidence"] for f in forks])
    record["wall_time_s"] = round(time.time() - started, 1)
    record["total_cost_usd"] = round(
        sum(s["cost_usd"] for s in record["spend"]), 6)
    return record


def summarize(records: list[dict]) -> dict:
    """Aggregate pilot metrics across run records. All numbers from the runs."""
    n = len(records)
    picked = [r for r in records if r["verdict"]["decision"] == "pick"]
    resolved = 0
    for r in picked:
        ev = r["forks"][r["verdict"]["picked_fork"]]["evidence"]
        if _fork_passed(ev):
            resolved += 1
    # Judge pick accuracy: among tasks where any fork scored 100, did the
    # judge pick one? (The judge only picks at 100, so this is 1.0 unless
    # it abstained despite a passing fork — a real failure mode to catch.)
    any_pass = sum(
        1 for r in records
        if any(_fork_passed(f["evidence"]) for f in r["forks"]))
    correct_picks = sum(
        1 for r in records
        if r["verdict"]["decision"] == "pick"
        and _fork_passed(r["forks"][r["verdict"]["picked_fork"]]["evidence"]))
    # Baselines from the same fork evidence (no extra model calls).
    first_fork_resolves = sum(
        1 for r in records
        if r["forks"] and _fork_passed(r["forks"][0]["evidence"]))
    random_expected = 0.0
    for r in records:
        passing = sum(1 for f in r["forks"]
                      if _fork_passed(f["evidence"]))
        random_expected += passing / max(len(r["forks"]), 1)
    regressions = sum(
        1 for r in picked
        if r["forks"][r["verdict"]["picked_fork"]]["evidence"]
        .get("p2", {}).get("failed"))
    no_pass_tasks = n - any_pass
    correct_abstains = sum(
        1 for r in records
        if r["verdict"]["decision"] == "abstain"
        and not any(_fork_passed(f["evidence"]) for f in r["forks"]))
    return {
        "n_tasks": n,
        "tasks_with_any_passing_fork": any_pass,
        "judge_pick_accuracy": (correct_picks / any_pass) if any_pass else None,
        "abstention_correctness": (correct_abstains / no_pass_tasks) if no_pass_tasks else None,
        "resolve_rate_forktrial": resolved / n if n else 0,
        "resolve_rate_first_fork_baseline": first_fork_resolves / n if n else 0,
        "resolve_rate_random_pick_baseline": round(random_expected / n, 3) if n else 0,
        "oracle_ceiling": any_pass / n if n else 0,
        "regressions_among_picks": regressions,
        "total_cost_usd": round(sum(r["total_cost_usd"] for r in records), 6),
        "mean_cost_per_task_usd": round(
            sum(r["total_cost_usd"] for r in records) / n, 6) if n else 0,
        "mean_wall_time_s": round(
            sum(r["wall_time_s"] for r in records) / n, 1) if n else 0,
    }


def save_json(obj, path: str | Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
