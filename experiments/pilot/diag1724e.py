import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from forktrial.data import load_tasks, task_by_id
from forktrial.probes import make_worktree, remove_worktree
from forktrial.patches import apply_patch
import subprocess
BASE = Path(__file__).resolve().parent.parent.parent
tasks = load_tasks(BASE / "experiments" / "pilot" / "tasks.json")
t = task_by_id(tasks, 'psf__requests-1724')
repo = BASE / "repos" / "requests"; work = Path('/tmp/forktrial-work')
py = '/home/hatch/workspace/hackathons/zyrelyx/.venv-test39/bin/python'
wt = work / 'diag-1724g'
tests = [json.loads(t['FAIL_TO_PASS'])[2]]
try:
    make_worktree(repo, t['base_commit'], wt)
    apply_patch(wt, t['test_patch']); apply_patch(wt, t['patch'])
    print('running:', tests, flush=True)
    with open(BASE / 'experiments' / 'pilot' / 'diag1724e-live.log', 'w') as log:
        p = subprocess.run([py, '-m', 'pytest', '-v', '--no-header', '-p', 'no:cacheprovider'] + tests,
            stdout=log, stderr=subprocess.STDOUT, cwd=str(wt), timeout=90)
        print('exit', p.returncode, flush=True)
finally:
    remove_worktree(repo, wt)
print('DONE', flush=True)
