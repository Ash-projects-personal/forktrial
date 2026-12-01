"""Harness validation: for each pilot task, confirm the FAIL_TO_PASS tests
fail unpatched (P3 live) and pass with the dataset gold patch applied.
This validates the probe runner only; the gold patch is never used by the
experiment itself. Run: .venv/bin/python experiments/pilot/goldcheck.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from forktrial.data import load_tasks, task_by_id  # noqa: E402
from forktrial.httpbin_server import LocalHttpbin  # noqa: E402
from forktrial.patches import apply_patch  # noqa: E402
from forktrial.probes import make_worktree, probe_p3_live, remove_worktree, run_pytest  # noqa: E402

BASE = Path(__file__).resolve().parent.parent.parent
TASKS = load_tasks(BASE / "experiments" / "pilot" / "tasks.json")
REPO = BASE / "repos" / "requests"
WORK = Path("/tmp/forktrial-work")
PY = "/home/hatch/workspace/hackathons/zyrelyx/.venv-test39/bin/python"


def check_one(iid: str) -> None:
    t = task_by_id(TASKS, iid)
    print("START", iid, flush=True)
    p3 = probe_p3_live(REPO, t["base_commit"], WORK, PY, t["test_patch"],
                       json.loads(t["FAIL_TO_PASS"]))
    print(iid, "| P3 live:", p3.get("live"),
          "passed:", len(p3.get("passed", [])),
          "failed:", len(p3.get("failed", [])), flush=True)
    wt = WORK / "gold-check"
    try:
        make_worktree(REPO, t["base_commit"], wt)
        apply_patch(wt, t["test_patch"])
        apply_patch(wt, t["patch"])
        r = run_pytest(wt, PY, json.loads(t["FAIL_TO_PASS"]))
        print(iid, "| gold passed:", len(r["passed"]),
              "failed:", r["failed"], flush=True)
    finally:
        remove_worktree(REPO, wt)


def main(ids: list[str]) -> None:
    with LocalHttpbin() as server:
        print("local httpbin at", server.url, flush=True)
        for iid in ids:
            check_one(iid)
    print("DONE", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or [t["instance_id"] for t in TASKS])
