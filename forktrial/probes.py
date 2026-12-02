"""Probe runner: executed evidence for every fork.

Each fork is evaluated in an isolated `git worktree` checked out at the
task's base commit, so forks can never contaminate each other or the main
checkout. The 4-probe battery:

  P1 failing-test probe — FAIL_TO_PASS tests with the fork patch applied.
  P2 regression probe — a PASS_TO_PASS sample (up to 10) with the patch.
  P3 live-probe check — FAIL_TO_PASS tests WITHOUT the patch must fail.
       If they already pass on the base commit, the probe is vacuous and the
       fork scores 0 no matter what P1 says.
  P4 diff-scope probe — files/lines changed (static, from the diff).
       An empty diff is a no-op fork: it changed nothing, so it scores 0
       no matter how many tests pass under it (they were already passing
       unpatched — seen on pilot task 1766, where a no-op fork scored
       83.3 from pre-existing passes before this penalty existed).

All probe results are plain facts from running pytest; no model is involved.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from .patches import apply_edits, apply_patch, diff_stats


def run_pytest(worktree: Path, python: str, tests: list[str],
               timeout_s: int = 600) -> dict:
    """Run pytest on the given test node IDs. Returns pass/fail per test.

    Results come from a JUnit XML report, not from parsing pytest's
    human-readable output: in -q mode pytest never prints PASSED lines, so
    output parsing silently reports zero passes on partial runs.
    """
    if not tests:
        return {"passed": [], "failed": [], "error": "no tests listed"}
    import tempfile
    import xml.etree.ElementTree as ET

    started = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = str(Path(tmp) / "junit.xml")
        env = dict(os.environ)
        # Point the test suite at the local httpbin server (see
        # forktrial/httpbin_server.py); without this the old requests tests
        # hit the public httpbin.org and hang behind the egress proxy.
        local_httpbin = env.get("FORKTRIAL_HTTPBIN_URL")
        if local_httpbin:
            env["HTTPBIN_URL"] = local_httpbin
        # Scrub proxy variables: some old tests call getproxies() and route
        # local requests through the VM's egress proxy, which fails. The
        # official SWE-bench images have no proxy configured; neither do
        # these probe runs (everything under test is local).
        for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
                    "ALL_PROXY", "all_proxy"):
            env.pop(var, None)
        proc = subprocess.run(
            [python, "-m", "pytest", "-q", "--no-header",
             "-p", "no:cacheprovider", "--timeout=90",
             "--timeout_method=thread", f"--junitxml={xml_path}"] + tests,
            capture_output=True,
            text=True,
            cwd=str(worktree),
            timeout=timeout_s,
            env=env,
        )
        elapsed = round(time.time() - started, 1)
        out = proc.stdout + proc.stderr
        passed, failed = [], []
        try:
            tree = ET.parse(xml_path)
            # Map JUnit testcase name (last segment, incl. [params]) -> outcome.
            outcomes: dict[str, bool] = {}
            for case in tree.getroot().iter("testcase"):
                name = case.get("name", "")
                has_problem = (
                    case.find("failure") is not None
                    or case.find("error") is not None
                )
                outcomes[name] = not has_problem
            for node in tests:
                leaf = node.split("::")[-1]
                if leaf in outcomes:
                    (passed if outcomes[leaf] else failed).append(node)
                else:
                    # Test never ran (collection error etc.): count as failed.
                    failed.append(node)
        except (ET.ParseError, FileNotFoundError):
            # Fall back to the exit code when the XML report is missing.
            if proc.returncode == 0:
                passed = list(tests)
            else:
                failed = list(tests)
        return {"passed": passed, "failed": failed, "elapsed_s": elapsed,
                "exit_code": proc.returncode, "tail": out[-1500:]}


def make_worktree(repo_path: Path, base_commit: str, dest: Path) -> Path:
    """Create a clean worktree at base_commit. Caller removes it after."""
    subprocess.run(
        ["git", "worktree", "add", "--detach", str(dest), base_commit],
        cwd=str(repo_path), capture_output=True, text=True, check=True,
        timeout=120,
    )
    subprocess.run(["git", "checkout", "--", "."], cwd=str(dest),
                   capture_output=True, timeout=60)
    return dest


def remove_worktree(repo_path: Path, dest: Path) -> None:
    subprocess.run(["git", "worktree", "remove", "--force", str(dest)],
                   cwd=str(repo_path), capture_output=True, timeout=120)


def probe_fork(repo_path: Path, base_commit: str, work_root: Path,
               python: str, edits: list[dict], test_patch: str,
               fail_to_pass: list[str], pass_to_pass: list[str]) -> dict:
    """Run the full 4-probe battery for one fork. Returns the evidence dict."""
    evidence: dict = {"diff_present": False, "noop": False}
    if not edits:
        evidence["noop"] = True
        evidence["diff_scope"] = {"files_changed": [], "lines_added": 0,
                                  "lines_removed": 0}
        evidence["apply_error"] = "no edits extracted from worker output"
        evidence["score"] = 0
        return evidence

    worktree = work_root / f"fork-{abs(hash(str(edits))) % 10_000_000}"
    try:
        make_worktree(repo_path, base_commit, worktree)
        ok, msg, diff = apply_edits(worktree, edits)
        if not ok:
            evidence["apply_error"] = msg
            evidence["score"] = 0
            return evidence
        evidence["diff"] = diff
        evidence["diff_scope"] = diff_stats(diff)
        # No-op detection: edits that cancel out or replace snippets with
        # themselves leave an empty git diff. Flag it explicitly so the
        # judge scores the fork 0 instead of crediting pre-existing
        # test passes to a patch that changed nothing.
        evidence["noop"] = not diff.strip()
        evidence["diff_present"] = not evidence["noop"]
        # Test patch goes on AFTER the model edits, so the recorded diff
        # is the model's own change only (test files excluded from P4).
        ok, msg = apply_patch(worktree, test_patch)
        if not ok:
            evidence["test_patch_error"] = msg
            evidence["score"] = 0
            return evidence
        # P3 (live-probe check) runs in its own worktree via probe_p3_live;
        # it is merged into the evidence dict by the orchestrator.
        evidence["p1"] = run_pytest(worktree, python, fail_to_pass)
        sample = pass_to_pass[:10]
        evidence["p2"] = run_pytest(worktree, python, sample)
        evidence["score"] = score_evidence(evidence)
        return evidence
    finally:
        remove_worktree(repo_path, worktree)


def probe_p3_live(repo_path: Path, base_commit: str, work_root: Path,
                  python: str, test_patch: str,
                  fail_to_pass: list[str]) -> dict:
    """P3 live-probe check in its own worktree: tests must FAIL unpatched."""
    worktree = work_root / "p3-live-check"
    try:
        make_worktree(repo_path, base_commit, worktree)
        ok, msg = apply_patch(worktree, test_patch)
        if not ok:
            return {"error": msg, "live": False}
        result = run_pytest(worktree, python, fail_to_pass)
        # Live means at least one FAIL_TO_PASS test actually fails unpatched.
        return {"live": len(result["failed"]) > 0, **result}
    finally:
        remove_worktree(repo_path, worktree)


def is_noop_evidence(evidence: dict) -> bool:
    """True when the evidence shows an empty patch (a no-op fork).

    Detected from explicit flags (noop / empty_patch), an explicitly
    absent diff, an empty recorded diff, or an empty P4 diff scope.
    Evidence that carries no diff information at all is not judged a
    no-op here; the probe runner always records diff scope, so real
    fork evidence is always covered.
    """
    if evidence.get("noop") or evidence.get("empty_patch"):
        return True
    if evidence.get("diff_present") is False:
        return True
    diff = evidence.get("diff")
    if isinstance(diff, str) and not diff.strip():
        return True
    scope = evidence.get("diff_scope")
    if isinstance(scope, dict) and scope:
        if (not scope.get("files_changed")
                and not scope.get("lines_added")
                and not scope.get("lines_removed")):
            return True
    return False


def score_evidence(evidence: dict) -> float:
    """Deterministic judge score from probe evidence only (0-100).

    100 = every FAIL_TO_PASS passes and no sampled PASS_TO_PASS regresses.
    Partial credit = fraction of FAIL_TO_PASS passing, halved if any
    regression. 0 if the patch did not apply, the probe was not live, or
    the patch is a no-op (empty diff — passing tests under it were
    already passing unpatched, so it earns no credit). The judge never
    reads patch text beyond whether the diff is empty.
    """
    p1 = evidence.get("p1", {})
    p2 = evidence.get("p2", {})
    if evidence.get("apply_error") or evidence.get("test_patch_error"):
        return 0.0
    if is_noop_evidence(evidence):
        return 0.0
    if not evidence.get("p3_live", True):
        return 0.0
    ftp = p1.get("passed", []) + p1.get("failed", [])
    if not ftp:
        return 0.0
    frac = len(p1.get("passed", [])) / len(ftp)
    score = 100.0 * frac
    if p2.get("failed"):
        score *= 0.5
    return round(score, 1)
