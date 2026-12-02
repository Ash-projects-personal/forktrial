"""Unit tests for ForkTrial's deterministic parts (no model calls)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forktrial.data import parse_test_list, select_files  # noqa: E402
from forktrial.orchestrator import judge, parse_strategies as parse_s, summarize  # noqa: E402
from forktrial.patches import apply_edits, diff_stats, edits_are_noop, parse_edits  # noqa: E402
from forktrial.probes import is_noop_evidence, score_evidence  # noqa: E402


def test_parse_edits():
    text = (
        "FILE: requests/models.py\nORIGINAL:\n```\n"
        "    def prepare_content_length(self, body):\n"
        "        if body is not None:\n"
        "```\nREPLACEMENT:\n```\n"
        "    def prepare_content_length(self, body):\n"
        "        if body is not None and self.method != 'GET':\n"
        "```\n"
    )
    edits = parse_edits(text)
    assert len(edits) == 1
    assert edits[0]["file"] == "requests/models.py"
    assert "def prepare_content_length" in edits[0]["original"]
    assert "!= 'GET'" in edits[0]["replacement"]
    assert parse_edits("no edits here") == []
    assert parse_edits("None") == []


def test_parse_edits_tolerant_fences_and_whitespace():
    # Prose around the edit, bold labels, backticked path, language-tagged
    # fences, blank lines between sections, CRLF line endings.
    text = (
        "Here is the fix:\r\n\r\n"
        "**FILE:** `requests/models.py`\r\n\r\n"
        "**ORIGINAL:**\r\n```python\r\n"
        "    if body is not None:\r\n"
        "```\r\n\r\n"
        "**REPLACEMENT:**\r\n```python\r\n"
        "    if body is not None and self.method != 'GET':\r\n"
        "```\r\n\r\nThat should do it.\r\n"
    )
    edits = parse_edits(text)
    assert len(edits) == 1
    assert edits[0]["file"] == "requests/models.py"
    assert edits[0]["original"] == "    if body is not None:\n"
    assert edits[0]["replacement"] == (
        "    if body is not None and self.method != 'GET':\n")


def test_parse_edits_extra_outer_fence():
    # The whole output wrapped in an extra fence, inner fences intact.
    text = (
        "```text\n"
        "FILE: a.py\nORIGINAL:\n```\nx = 1\n```\n"
        "REPLACEMENT:\n```\nx = 2\n```\n"
        "```\n"
    )
    edits = parse_edits(text)
    assert edits == [{"file": "a.py", "original": "x = 1\n",
                      "replacement": "x = 2\n"}]


def test_parse_edits_unfenced_same_line_and_truncated():
    # No fences at all on the first edit; same-line fence opener and a
    # missing final fence on the second.
    text = (
        "- FILE: a.py\n"
        "  ORIGINAL:\n"
        "x = 1\n"
        "  REPLACEMENT:\n"
        "x = 2\n"
        "\n"
        "FILE: b.py\n"
        "ORIGINAL: ```python\n"
        "y = 1\n"
        "```\n"
        "REPLACEMENT: ```python\n"
        "y = 2\n"
    )
    edits = parse_edits(text)
    assert edits == [
        {"file": "a.py", "original": "x = 1\n", "replacement": "x = 2\n"},
        {"file": "b.py", "original": "y = 1\n", "replacement": "y = 2\n"},
    ]


def test_parse_edits_tilde_and_long_fences():
    # Tilde fences, and a four-backtick block whose snippet itself
    # contains a three-backtick line (preserved, not a terminator).
    text = (
        "FILE: a.md\nORIGINAL:\n~~~\nold\n~~~\n"
        "REPLACEMENT:\n````\n```\nnew\n```\n````\n"
    )
    edits = parse_edits(text)
    assert len(edits) == 1
    assert edits[0]["original"] == "old\n"
    assert edits[0]["replacement"] == "```\nnew\n```\n"


def test_parse_edits_empty_replacement_and_incomplete_dropped():
    # An explicitly empty REPLACEMENT is a deletion and is kept; an edit
    # missing its REPLACEMENT section is dropped, not half-applied.
    text = (
        "FILE: a.py\nORIGINAL:\n```\nx = 1\n```\n"
        "REPLACEMENT:\n```\n```\n"
        "FILE: b.py\nORIGINAL:\n```\ny = 1\n```\n"
    )
    edits = parse_edits(text)
    assert edits == [{"file": "a.py", "original": "x = 1\n",
                      "replacement": ""}]


def test_edits_are_noop():
    assert edits_are_noop([{"file": "a.py", "original": "x\n",
                            "replacement": "x\n"}])
    assert not edits_are_noop([
        {"file": "a.py", "original": "x\n", "replacement": "x\n"},
        {"file": "a.py", "original": "y\n", "replacement": "z\n"},
    ])
    assert not edits_are_noop([])


def test_apply_edits_roundtrip(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q"], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "config", "user.email", "t@t"], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "config", "user.name", "t"], cwd=str(tmp_path), check=True)
    (tmp_path / "a.py").write_text("x = 1\ndef f():\n    return x\n")
    subprocess.run(["git", "add", "."], cwd=str(tmp_path), check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=str(tmp_path), check=True)
    ok, msg, diff = apply_edits(
        tmp_path,
        [{"file": "a.py", "original": "x = 1\n",
          "replacement": "x = 2\n"}],
    )
    assert ok, msg
    assert "x = 2" in (tmp_path / "a.py").read_text()
    assert "-x = 1" in diff and "+x = 2" in diff
    # Non-matching original fails cleanly.
    ok2, msg2, _ = apply_edits(
        tmp_path,
        [{"file": "a.py", "original": "does not exist\n",
          "replacement": "y\n"}],
    )
    assert not ok2 and "not found" in msg2
    # Ambiguous original fails cleanly.
    (tmp_path / "b.py").write_text("same\nsame\n")
    ok3, msg3, _ = apply_edits(
        tmp_path,
        [{"file": "b.py", "original": "same\n", "replacement": "diff\n"}],
    )
    assert not ok3 and "2 times" in msg3


def test_diff_stats():
    diff = ("diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n"
            "@@ -1,2 +1,2 @@\n x\n-y\n+z\n+w\n")
    stats = diff_stats(diff)
    assert stats["files_changed"] == ["a.py"]
    assert stats["lines_added"] == 2
    assert stats["lines_removed"] == 1


def test_parse_test_list():
    assert parse_test_list('["a::test_x", "b::test_y"]') == ["a::test_x", "b::test_y"]
    assert parse_test_list("a::test_x\nb::test_y") == ["a::test_x", "b::test_y"]


def test_parse_strategies():
    text = "1. Guard the redirect loop at the source.\n2. Cap retries instead.\n3. Rework the adapter."
    out = parse_s(text)
    assert len(out) == 3
    assert out[0].startswith("Guard")


def test_score_evidence_perfect():
    ev = {"p1": {"passed": ["t1", "t2"], "failed": []},
          "p2": {"passed": ["r1"], "failed": []}, "p3_live": True}
    assert score_evidence(ev) == 100.0


def test_score_evidence_partial_and_regression():
    ev = {"p1": {"passed": ["t1"], "failed": ["t2"]},
          "p2": {"passed": [], "failed": []}, "p3_live": True}
    assert score_evidence(ev) == 50.0
    ev["p2"] = {"passed": [], "failed": ["r1"]}
    assert score_evidence(ev) == 25.0


def test_score_evidence_not_live_is_zero():
    ev = {"p1": {"passed": ["t1"], "failed": []},
          "p2": {"passed": [], "failed": []}, "p3_live": False}
    assert score_evidence(ev) == 0.0


def test_score_evidence_apply_error_is_zero():
    assert score_evidence({"apply_error": "hunk failed", "p3_live": True}) == 0.0


def test_score_evidence_noop_is_zero():
    # Pilot task 1766 shape: 5 of 6 failing tests already pass unpatched,
    # so a no-op fork (empty diff) scored 83.3 before the penalty.
    base = {"p1": {"passed": ["t1", "t2", "t3", "t4", "t5"],
                   "failed": ["t6"]},
            "p2": {"passed": ["r1"], "failed": []}, "p3_live": True}
    for marker in ({"noop": True},
                   {"empty_patch": True},
                   {"diff_present": False},
                   {"diff": ""},
                   {"diff": "  \n"},
                   {"diff_scope": {"files_changed": [], "lines_added": 0,
                                   "lines_removed": 0}}):
        ev = {**base, **marker}
        assert is_noop_evidence(ev), marker
        assert score_evidence(ev) == 0.0, marker
    # Even a perfect test record earns a no-op fork nothing.
    perfect_noop = {"p1": {"passed": ["t1"], "failed": []},
                    "p2": {"passed": [], "failed": []}, "p3_live": True,
                    "noop": True, "diff": ""}
    assert score_evidence(perfect_noop) == 0.0


def test_score_evidence_real_patch_keeps_partial_credit():
    # Same 5-of-6 record with a real diff keeps its 83.3 partial credit;
    # only the empty patch is penalized, the pick threshold is unchanged.
    ev = {"p1": {"passed": ["t1", "t2", "t3", "t4", "t5"],
                 "failed": ["t6"]},
          "p2": {"passed": ["r1"], "failed": []}, "p3_live": True,
          "noop": False, "diff_present": True,
          "diff": "diff --git a/a.py b/a.py\n-x\n+y\n",
          "diff_scope": {"files_changed": ["a.py"], "lines_added": 1,
                         "lines_removed": 1}}
    assert not is_noop_evidence(ev)
    assert score_evidence(ev) == 83.3
    ev["p1"] = {"passed": ["t1", "t2", "t3", "t4", "t5", "t6"],
                "failed": []}
    assert score_evidence(ev) == 100.0


def test_judge_never_picks_noop():
    noop_perfect = {"score": 100.0, "noop": True, "diff": ""}
    real_perfect = {"score": 100.0, "diff": "diff --git a/a.py b/a.py\n"}
    v = judge([noop_perfect, real_perfect])
    assert v["decision"] == "pick" and v["picked_fork"] == 1
    v2 = judge([noop_perfect, {"score": 83.3, "diff": "diff --git a/a.py b/a.py\n"}])
    assert v2["decision"] == "abstain" and v2["picked_fork"] is None
    assert v2["best_score"] == 83.3


def test_judge_picks_only_perfect():
    evs = [{"score": 50.0}, {"score": 100.0}, {"score": 0.0}]
    v = judge(evs)
    assert v["decision"] == "pick" and v["picked_fork"] == 1
    v2 = judge([{"score": 50.0}, {"score": 75.0}])
    assert v2["decision"] == "abstain" and v2["picked_fork"] is None


def test_summarize_counts():
    def rec(pick, scores):
        forks = [{"evidence": {"score": s, "p2": {"failed": []}}} for s in scores]
        return {"verdict": {"decision": pick,
                            "picked_fork": 0 if pick == "pick" else None},
                "forks": forks, "total_cost_usd": 0.01, "wall_time_s": 10.0}
    records = [rec("pick", [100.0, 50.0, 0.0]), rec("abstain", [0.0, 50.0, 0.0])]
    s = summarize(records)
    assert s["n_tasks"] == 2
    assert s["judge_pick_accuracy"] == 1.0
    assert s["abstention_correctness"] == 1.0
    assert s["resolve_rate_forktrial"] == 0.5
    assert s["resolve_rate_first_fork_baseline"] == 0.5
    assert s["oracle_ceiling"] == 0.5


def test_select_files_skips_tests(tmp_path):
    (tmp_path / "requests").mkdir()
    (tmp_path / "requests" / "sessions.py").write_text("def send():\n    pass\n")
    (tmp_path / "requests" / "models.py").write_text("class Response:\n    pass\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_sessions.py").write_text("def test_send(): pass")
    out = select_files(tmp_path, "sessions send redirect bug in Response")
    names = [n for n, _ in out]
    assert "requests/sessions.py" in names
    assert not any("tests/" in n for n in names)


def test_select_files_at_revision_uses_base_commit():
    import subprocess
    from forktrial.data import select_files_at_revision
    repo = Path(__file__).resolve().parent.parent / "repos" / "requests"
    if not repo.exists():
        return  # repo not cloned in this checkout; skip
    out = select_files_at_revision(
        repo, "22623bd8c265b78b161542663ee980738441c307",
        "Content-Length header sent on GET requests with no body")
    names = [n for n, _ in out]
    assert names, "no files selected"
    # Old layout: requests/models.py, never src/requests/models.py
    assert not any(n.startswith("src/") for n in names)
    assert any(n == "requests/models.py" for n in names)


if __name__ == "__main__":
    import traceback
    fns = [(n, f) for n, f in sorted(globals().items())
           if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in fns:
        try:
            import tempfile
            if "tmp_path" in fn.__code__.co_varnames:
                with tempfile.TemporaryDirectory() as d:
                    fn(Path(d))
            else:
                fn()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    print(f"{len(fns) - failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
