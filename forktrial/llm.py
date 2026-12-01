"""LLM calls through the approved OpenRouter helper.

Every call shells out to
~/workspace/custom-connectors/custom.openrouter/bin/openrouter.py, which
carries the registered credential. No API key ever enters this code, its
logs, or its files. The helper prints the reply text followed by a JSON usage
block; this module splits the two and returns both, so every call's token
counts and dollar cost are recorded in the experiment spend log.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass

HELPER = "/home/hatch/workspace/custom-connectors/custom.openrouter/bin/openrouter.py"
DEFAULT_MODEL = "qwen/qwen3-32b"


@dataclass
class CallResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    model: str


def chat(
    message: str,
    model: str = DEFAULT_MODEL,
    max_tokens: int = 1500,
    system: str | None = None,
    timeout_s: int = 300,
) -> CallResult:
    """Run one chat completion via the OpenRouter helper. Returns reply + usage."""
    cmd = [
        "python3",
        HELPER,
        "chat",
        "--model",
        model,
        "--max-tokens",
        str(max_tokens),
        "--message",
        message,
    ]
    if system:
        cmd += ["--system", system]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    if proc.returncode != 0:
        raise RuntimeError(
            f"openrouter helper failed (exit {proc.returncode}): {proc.stderr[:500]}"
        )
    out = proc.stdout.strip()
    # The helper prints the reply, then a JSON usage block starting with '{'.
    json_start = out.rfind("\n{")
    if json_start == -1:
        raise RuntimeError(f"could not find usage JSON in helper output: {out[:300]}")
    text = out[:json_start].strip()
    usage = json.loads(out[json_start + 1 :])
    u = usage.get("usage", {})
    return CallResult(
        text=text,
        prompt_tokens=int(u.get("prompt_tokens", 0)),
        completion_tokens=int(u.get("completion_tokens", 0)),
        cost_usd=float(u.get("cost", 0.0)),
        model=usage.get("model", model),
    )
