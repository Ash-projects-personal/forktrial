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
wt = work / 'diag-1724c'
try:
    make_worktree(repo, t['base_commit'], wt)
    print('test_patch:', apply_patch(wt, t['test_patch']), flush=True)
    print('gold_patch:', apply_patch(wt, t['patch']), flush=True)
    p = subprocess.run([py, '-m', 'pytest', '-v', '--no-header', '-p', 'no:cacheprovider',
        '--timeout=90', '--timeout_method=thread'] + json.loads(t['FAIL_TO_PASS']),
        capture_output=True, text=True, cwd=str(wt), timeout=300)
    print('exit', p.returncode, flush=True)
    print(p.stdout[-4000:], flush=True)
    print(p.stderr[-2000:], flush=True)
finally:
    remove_worktree(repo, wt)
print('DONE', flush=True)
