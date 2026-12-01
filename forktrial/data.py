"""Dataset loading and local file selection.

Tasks come from a frozen JSON file (dataset rows fetched once from the
Hugging Face datasets-server API for princeton-nlp/SWE-bench_Verified and
stored under experiments/pilot/tasks.json). Nothing here calls a model: file
selection is plain keyword overlap between the issue text and each source
file's path + contents, so the fork workers get relevant context at zero
model cost.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

WORD = re.compile(r"[a-z][a-z0-9_]{2,}")


def load_tasks(path: str | Path) -> list[dict]:
    """Load frozen SWE-bench Verified task rows from JSON."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        return data["tasks"]
    return data


def task_by_id(tasks: list[dict], instance_id: str) -> dict:
    for t in tasks:
        if t["instance_id"] == instance_id:
            return t
    raise KeyError(f"no task {instance_id} in loaded set")


def parse_test_list(raw: str) -> list[str]:
    """SWE-bench stores FAIL_TO_PASS / PASS_TO_PASS as a stringified list."""
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(x) for x in parsed]
    except (json.JSONDecodeError, TypeError):
        pass
    return [line.strip() for line in str(raw).splitlines() if line.strip()]


def keywords(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


def list_py_files_at_revision(repo_path: Path, revision: str) -> list[str]:
    """List .py files at a git revision (no checkout needed)."""
    import subprocess

    proc = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", revision],
        capture_output=True, text=True, cwd=str(repo_path), timeout=60,
        check=True,
    )
    return [line for line in proc.stdout.splitlines()
            if line.endswith(".py")]


def read_file_at_revision(repo_path: Path, revision: str,
                          rel_path: str) -> str:
    """Read one file's contents at a git revision."""
    import subprocess

    proc = subprocess.run(
        ["git", "show", f"{revision}:{rel_path}"],
        capture_output=True, text=True, cwd=str(repo_path), timeout=60,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout


def select_files_at_revision(repo_path: Path, revision: str,
                             issue_text: str, top_k: int = 5,
                             max_bytes: int = 60_000) -> list[tuple[str, str]]:
    """Pick the top-k .py files by keyword overlap, read AT the revision.

    The fork workers must see the code as it is at the task's base commit,
    not the repo's current checkout: the modern `requests` layout (src/,
    type annotations) is different from the 2020-2022 layout, and patches
    written against the wrong layout cannot apply.
    """
    issue_words = keywords(issue_text)
    scored: list[tuple[int, str]] = []
    for rel in list_py_files_at_revision(repo_path, revision):
        parts = rel.split("/")
        if any(p in ("tests", "test", "docs", "examples") for p in parts):
            continue
        path_words = keywords(rel)
        text = read_file_at_revision(repo_path, revision, rel)
        if not text:
            continue
        body_words = keywords(text)
        score = 2 * len(issue_words & path_words) + len(issue_words & body_words)
        if score > 0:
            scored.append((score, rel))
    scored.sort(key=lambda item: -item[0])
    out: list[tuple[str, str]] = []
    total = 0
    for _, rel in scored[:top_k]:
        text = read_file_at_revision(repo_path, revision, rel)
        if total + len(text) > max_bytes and out:
            break
        out.append((rel, text))
        total += len(text)
    return out


def select_files(repo_root: Path, issue_text: str, top_k: int = 5,
                 max_bytes: int = 60_000) -> list[tuple[str, str]]:
    """Pick the top-k .py files by keyword overlap with the issue.

    Scores path tokens double. Returns (relative path, contents) pairs,
    skipping tests and vendored files. Pure local computation.
    """
    issue_words = keywords(issue_text)
    scored: list[tuple[int, Path]] = []
    for path in repo_root.rglob("*.py"):
        rel = path.relative_to(repo_root)
        parts = str(rel).split("/")
        if "test" in parts[0] or parts[0].startswith("."):
            continue
        if any(p in ("tests", "test", "docs", "examples") for p in parts):
            continue
        path_words = keywords(str(rel))
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        body_words = keywords(text)
        score = 2 * len(issue_words & path_words) + len(issue_words & body_words)
        if score > 0:
            scored.append((score, path))
    scored.sort(key=lambda item: -item[0])
    out: list[tuple[str, str]] = []
    total = 0
    for _, path in scored[:top_k]:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if total + len(text) > max_bytes and out:
            break
        out.append((str(path.relative_to(repo_root)), text))
        total += len(text)
    return out
