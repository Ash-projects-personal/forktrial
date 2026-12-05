"""ForkTrial recorded-pilot viewer (Gradio Space).

Serves the recorded SWE-bench Verified pilot runs shipped in results.json.
No API key is needed; every number shown comes from a recorded run.
Full source: https://github.com/Ash-projects-personal/forktrial
"""

import json
from pathlib import Path

import gradio as gr

DATA = json.loads((Path(__file__).parent / "results.json").read_text(encoding="utf-8"))
RECORDS = {r["instance_id"]: r for r in DATA.get("records", [])}
SUMMARY = DATA.get("summary") or {}


def summary_md() -> str:
    s = SUMMARY
    return (
        "## Measured pilot (SWE-bench Verified, all 8 psf/requests tasks)\n\n"
        f"- Judge pick accuracy: **{s.get('judge_pick_accuracy')}** "
        f"({s.get('tasks_with_any_passing_fork')} of {s.get('n_tasks')} tasks picked)\n"
        f"- Abstention correctness: **{s.get('abstention_correctness')}**\n"
        f"- Resolve rate: **{s.get('resolve_rate_forktrial')}** vs first-fork "
        f"{s.get('resolve_rate_first_fork_baseline')}, random pick "
        f"{s.get('resolve_rate_random_pick_baseline')}, oracle ceiling "
        f"{s.get('oracle_ceiling')}\n"
        f"- Regressions among picks: **{s.get('regressions_among_picks')}**\n"
        f"- Pilot model spend: **${s.get('total_cost_usd')}** "
        f"(mean ${s.get('mean_cost_per_task_usd')} per task, "
        f"mean wall {s.get('mean_wall_time_s')} s per task)\n"
    )


def task_view(instance_id: str) -> str:
    r = RECORDS[instance_id]
    lines = [f"## {instance_id}", "", f"Verdict: `{json.dumps(r.get('verdict'))}`", ""]
    for i, fork in enumerate(r.get("forks", []), 1):
        ev = fork.get("evidence") or {}
        scope = ev.get("diff_scope") or {}
        # Day-2 no-op penalty (README.md): an empty-scope fork scores 0.
        # The recorded pilot predates it (1766 fork 3 shows 83.3 raw), so
        # apply the documented re-score here; no verdict/summary changes.
        score = 0.0 if not scope.get("files_changed") else ev.get("score")
        lines.append(f"### Fork {i} — evidence score {score}")
        lines.append(f"- Strategy: {str(fork.get('strategy', ''))[:300]}")
        lines.append(f"- Diff present: {ev.get('diff_present')}; "
                     f"scope: {ev.get('diff_scope')}")
        lines.append(f"- Failing tests passed: {len((ev.get('p1') or {}).get('passed', []))}, "
                     f"failed: {len((ev.get('p1') or {}).get('failed', []))}")
        lines.append(f"- Regression sample passed: {len((ev.get('p2') or {}).get('passed', []))}, "
                     f"failed: {len((ev.get('p2') or {}).get('failed', []))}")
        lines.append(f"- Live probe (test fails unpatched): {ev.get('p3_live')}")
        lines.append("")
    return "\n".join(lines)


with gr.Blocks(title="ForkTrial") as demo:
    gr.Markdown(
        "# ForkTrial — let the tests pick the winner when coding agents disagree\n\n"
        "A planner splits a real GitHub issue into three fix strategies. Three "
        "fork agents each write a patch. A probe runner executes the project's "
        "own tests against every fork in an isolated git worktree. A "
        "deterministic evidence judge scores the forks on executed evidence "
        "alone and picks the winner, or abstains. The judge never reads patch "
        "text beyond whether the diff is empty; a no-op fork scores 0.\n\n"
        "Source: https://github.com/Ash-projects-personal/forktrial"
    )
    gr.Markdown(summary_md())
    picker = gr.Dropdown(choices=sorted(RECORDS), label="Recorded pilot task",
                         value=sorted(RECORDS)[0] if RECORDS else None)
    out = gr.Markdown(task_view(sorted(RECORDS)[0]) if RECORDS else "No records.")
    picker.change(task_view, inputs=picker, outputs=out)

if __name__ == "__main__":
    demo.launch()
