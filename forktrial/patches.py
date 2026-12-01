"""Patch extraction and application.

Fork workers do NOT write unified diffs: language models reliably produce
corrupt diffs (wrong hunk headers, invented index hashes, context lines
that do not match the file — seen in every smoke test 2026-12-01). Instead
each worker writes targeted edits: FILE + ORIGINAL snippet (copied exactly
from the provided file contents) + REPLACEMENT snippet. Edits are applied
by exact string replacement (the original must occur exactly once), and the
resulting diff is produced by `git diff` in the worktree. A non-matching
original is recorded as probe evidence (apply_error).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

EDIT_RE = re.compile(
    r"FILE:\s*(\S+)\s*\nORIGINAL:\s*```(?:\w*)\s*\n(.*?)```\s*\n"
    r"REPLACEMENT:\s*```(?:\w*)\s*\n(.*?)```",
    re.DOTALL,
)


def parse_edits(model_text: str) -> list[dict]:
    """Extract FILE/ORIGINAL/REPLACEMENT edit blocks from worker output."""
    edits = []
    if not model_text or model_text.strip() == "None":
        return edits
    for match in EDIT_RE.finditer(model_text):
        edits.append({
            "file": match.group(1).strip(),
            "original": match.group(2),
            "replacement": match.group(3),
        })
    return edits


def apply_edits(worktree: Path, edits: list[dict]) -> tuple[bool, str, str]:
    """Apply edits by exact string replacement. Returns (ok, msg, diff).

    The diff is the real `git diff` output, used for the record and the
    P4 scope probe.
    """
    if not edits:
        return False, "no edits extracted from worker output", ""
    for edit in edits:
        path = worktree / edit["file"]
        if not path.exists():
            return False, f"file does not exist: {edit['file']}", ""
        text = path.read_text(encoding="utf-8", errors="ignore")
        original = edit["original"]
        count = text.count(original)
        if count == 0:
            return False, (
                f"original snippet not found in {edit['file']}: "
                f"{original[:120]!r}"), ""
        if count > 1:
            return False, (
                f"original snippet matches {count} times in "
                f"{edit['file']} (must be unique): {original[:120]!r}"), ""
        path.write_text(text.replace(original, edit["replacement"]),
                        encoding="utf-8")
    proc = subprocess.run(["git", "diff"], capture_output=True, text=True,
                          cwd=str(worktree), timeout=60)
    return True, "applied cleanly", proc.stdout


def diff_stats(diff: str) -> dict:
    """Static scope probe (P4): files touched, lines added/removed."""
    files = set()
    added = removed = 0
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            parts = line.split(" b/")
            if len(parts) == 2:
                files.add(parts[1].strip())
        elif line.startswith("+++ b/"):
            files.add(line[6:].strip())
        elif line.startswith("+") and not line.startswith("+++"):
            added += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed += 1
    return {"files_changed": sorted(files), "lines_added": added,
            "lines_removed": removed}


def apply_patch(worktree: Path, diff: str) -> tuple[bool, str]:
    """Apply a diff with `git apply`. Returns (ok, message)."""
    proc = subprocess.run(
        ["git", "apply", "--whitespace=nowarn", "-"],
        input=diff,
        capture_output=True,
        text=True,
        cwd=str(worktree),
        timeout=60,
    )
    if proc.returncode == 0:
        return True, "applied cleanly"
    detail = (proc.stderr or proc.stdout or "git apply failed").strip()[:400]
    return False, detail


def apply_text_patch(worktree: Path, patch_text: str) -> tuple[bool, str]:
    """Apply a patch stored as text (e.g. the dataset test_patch)."""
    return apply_patch(worktree, patch_text)
