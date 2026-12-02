"""Patch extraction and application.

Fork workers do NOT write unified diffs: language models reliably produce
corrupt diffs (wrong hunk headers, invented index hashes, context lines
that do not match the file — seen in every smoke test 2026-12-01). Instead
each worker writes targeted edits: FILE + ORIGINAL snippet (copied exactly
from the provided file contents) + REPLACEMENT snippet. Edits are applied
by exact string replacement (the original must occur exactly once), and the
resulting diff is produced by `git diff` in the worktree. A non-matching
original is recorded as probe evidence (apply_error).

The parser is tolerant of formatting drift around that format — extra or
missing code fences, bold/backticked labels, blank lines, CRLF, prose
around the edits — because 9 of 24 pilot forks produced no parseable edits
under the original strict regex. It is NOT tolerant inside the snippets:
ORIGINAL/REPLACEMENT contents are preserved verbatim so exact-match
application still means what it meant.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

# A structural label line: optional heading/bullet/numbering prefix,
# optional bold/backtick wrapping, FILE/ORIGINAL/REPLACEMENT (PATH and NEW
# accepted as aliases, optional "CODE" suffix), a colon inside or outside
# the wrapping (**FILE:**, **FILE**:, and FILE: all match), then the rest
# of the line (a path, a fence opener, or same-line snippet text).
_LABEL_RE = re.compile(
    r"^\s{0,3}(?:#{1,6}\s*)?(?:[-*+]\s+)?(?:\d+[.)]\s+)?"
    r"[*_`]{0,2}(FILE|PATH|ORIGINAL(?:\s+CODE)?|REPLACEMENT(?:\s+CODE)?"
    r"|NEW(?:\s+CODE)?)(?:\s*:\s*(?:[*_`]{1,2}(?=\s|$))?\s*"
    r"|[*_`]{0,2}\s*:\s*)(.*?)\s*$",
    re.IGNORECASE,
)

# A code-fence line: 3+ backticks or tildes, optional language tag.
_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})([^\s`~]*)\s*$")


def _label_kind(raw: str) -> str:
    name = raw.upper()
    if name in ("FILE", "PATH"):
        return "file"
    if name.startswith("ORIGINAL"):
        return "original"
    return "replacement"  # REPLACEMENT / NEW, with or without CODE


def _clean_path(raw: str) -> str:
    """Strip decoration a model may wrap around a file path."""
    token = raw.strip().split()
    if not token:
        return ""
    return token[0].strip("*`'\",;")


def _fence(line: str) -> tuple[str, int, str] | None:
    """(char, length, language) if the line is a code fence, else None."""
    match = _FENCE_RE.match(line)
    if not match:
        return None
    return match.group(1)[0], len(match.group(1)), match.group(2)


def parse_edits(model_text: str) -> list[dict]:
    """Extract FILE/ORIGINAL/REPLACEMENT edit blocks from worker output.

    Line-based state machine. Fenced snippet blocks end at a closing fence
    of the same character and at least the opening length (so a ```` block
    may contain ``` lines). Unfenced blocks end at the next structural
    label or a stray fence line. A missing final fence is tolerated.
    Incomplete edits (no FILE, ORIGINAL, or REPLACEMENT) are dropped; an
    explicitly empty REPLACEMENT block is kept (a deletion).
    """
    if not model_text or model_text.strip().lower() in ("none", "null", "[]"):
        return []

    edits: list[dict] = []
    current: dict | None = None  # edit under construction
    # state: seek_file | seek_original | in_original | seek_replacement |
    #        in_replacement
    state = "seek_file"
    block_lines: list[str] = []
    block_mode = "pending"  # pending | fenced | unfenced
    fence_char, fence_len = "", 0

    def finish_block() -> None:
        nonlocal block_lines, block_mode
        lines = list(block_lines)
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        content = "\n".join(lines) + ("\n" if lines else "")
        if current is not None:
            current["original" if state == "in_original" else "replacement"] = content
        block_lines = []
        block_mode = "pending"

    def finish_edit() -> None:
        nonlocal current
        if (current is not None and current.get("file")
                and current.get("original") is not None
                and current.get("replacement") is not None):
            edits.append({"file": current["file"],
                          "original": current["original"],
                          "replacement": current["replacement"]})
        current = None

    def start_block(rest: str) -> None:
        """Begin a snippet block; rest is whatever followed the label."""
        nonlocal block_lines, block_mode, fence_char, fence_len
        block_lines = []
        fence = _fence(rest) if rest else None
        if fence:
            block_mode = "fenced"
            fence_char, fence_len = fence[0], fence[1]
        elif rest:
            block_mode = "unfenced"
            block_lines = [rest]
        else:
            block_mode = "pending"

    for line in model_text.splitlines():
        label = _LABEL_RE.match(line)
        kind = _label_kind(label.group(1)) if label else None
        rest = label.group(2) if label else ""

        if state in ("in_original", "in_replacement"):
            if block_mode == "fenced":
                fence = _fence(line)
                if (fence and fence[0] == fence_char
                        and fence[1] >= fence_len and not fence[2]):
                    finish_block()
                    if state == "in_original":
                        state = "seek_replacement"
                    else:
                        finish_edit()
                        state = "seek_file"
                else:
                    block_lines.append(line)
                continue
            if block_mode == "pending":
                if not line.strip():
                    continue
                fence = _fence(line)
                if fence:
                    block_mode = "fenced"
                    fence_char, fence_len = fence[0], fence[1]
                    continue
                if kind is None:
                    block_mode = "unfenced"
                    block_lines.append(line)
                    continue
                # A label where the snippet should be: empty block, then
                # fall through and handle the label below.
                finish_block()
                state = ("seek_replacement" if state == "in_original"
                         else "seek_file")
                if state == "seek_file":
                    finish_edit()
            else:  # unfenced block
                expected = ("replacement" if state == "in_original"
                            else "file")
                if kind == expected or kind == "file":
                    finish_block()
                    if state == "in_original" and kind == "replacement":
                        state = "in_replacement"
                        start_block(rest)
                    else:
                        finish_edit()
                        state = "seek_file"
                        # fall through to handle the FILE label below
                        if kind != "file":
                            continue
                    if kind == "replacement":
                        continue
                elif _fence(line):
                    # Stray fence (e.g. closing fence with no opener, or
                    # the fence wrapping the whole output): ends the block.
                    finish_block()
                    if state == "in_original":
                        state = "seek_replacement"
                    else:
                        finish_edit()
                        state = "seek_file"
                    continue
                else:
                    block_lines.append(line)
                    continue

        # Seeking a label (or falling through with a FILE label).
        if kind == "file":
            finish_edit()  # drop any incomplete edit
            current = {"file": _clean_path(rest),
                       "original": None, "replacement": None}
            state = "seek_original"
        elif kind == "original" and state == "seek_original":
            state = "in_original"
            start_block(rest)
        elif kind == "replacement" and state == "seek_replacement":
            state = "in_replacement"
            start_block(rest)
        # Anything else while seeking (prose, blank lines, extra fences)
        # is formatting drift and is ignored.

    if state in ("in_original", "in_replacement"):
        finish_block()  # tolerate a missing final fence
    finish_edit()
    return edits


def edits_are_noop(edits: list[dict]) -> bool:
    """True when every edit replaces a snippet with itself.

    Such a fork produces an empty diff: it changed nothing, so any tests
    passing under it were already passing unpatched.
    """
    return bool(edits) and all(
        edit.get("original") == edit.get("replacement") for edit in edits)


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
