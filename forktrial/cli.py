"""ForkTrial CLI: run one task or the full pilot."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forktrial.data import load_tasks, task_by_id  # noqa: E402
from forktrial.orchestrator import run_task, save_json, summarize  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(prog="forktrial")
    sub = parser.add_subparsers(dest="cmd", required=True)
    run_p = sub.add_parser("run", help="run one task")
    run_p.add_argument("--instance-id", required=True)
    run_p.add_argument("--tasks", default="experiments/pilot/tasks.json")
    run_p.add_argument("--repo", default="repos/requests")
    run_p.add_argument("--work-root", default="/tmp/forktrial-work")
    run_p.add_argument("--python", default=sys.executable)
    pilot_p = sub.add_parser("pilot", help="run the full pilot set")
    pilot_p.add_argument("--tasks", default="experiments/pilot/tasks.json")
    pilot_p.add_argument("--repo", default="repos/requests")
    pilot_p.add_argument("--work-root", default="/tmp/forktrial-work")
    pilot_p.add_argument("--python", default=sys.executable)
    pilot_p.add_argument("--out", default="experiments/pilot/results.json")
    args = parser.parse_args()

    base = Path(__file__).resolve().parent.parent
    tasks = load_tasks(base / args.tasks)
    work_root = Path(args.work_root)
    work_root.mkdir(parents=True, exist_ok=True)
    repo_path = base / args.repo
    if args.cmd == "run":
        task = task_by_id(tasks, args.instance_id)
        record = run_task(task, repo_path, work_root, args.python)
        out_path = base / "experiments" / "pilot" / f"run-{args.instance_id}.json"
        save_json(record, out_path)
        print(f"verdict={record['verdict']} cost=${record['total_cost_usd']} "
              f"wall={record['wall_time_s']}s -> {out_path}")
        return 0
    records = []
    for task in tasks:
        print(f"== {task['instance_id']} ==", flush=True)
        record = run_task(task, repo_path, work_root, args.python)
        records.append(record)
        print(f"   verdict={record['verdict']['decision']} "
              f"cost=${record['total_cost_usd']} "
              f"wall={record['wall_time_s']}s", flush=True)
        save_json({"records": records, "summary": summarize(records)},
                  base / args.out)
    summary = summarize(records)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
