"""ForkTrial web app (FastAPI).

Serves the fork-tree UI and the recorded pilot runs. No API key is needed
to browse recorded runs. A live run needs OPENROUTER_API_KEY set in the
environment; without it the /api/run endpoint returns a clear 503 instead
of failing silently.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent.parent
RESULTS = BASE / "experiments" / "pilot" / "results.json"

app = FastAPI(title="ForkTrial", version="0.1.0")


def load_results() -> dict:
    if not RESULTS.exists():
        return {"records": [], "summary": None,
                "note": "Pilot has not been run yet. See README.md."}
    with open(RESULTS, encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/runs")
def runs() -> dict:
    return load_results()


@app.get("/api/runs/{instance_id}")
def run_detail(instance_id: str) -> dict:
    data = load_results()
    for record in data.get("records", []):
        if record["instance_id"] == instance_id:
            return record
    raise HTTPException(status_code=404, detail="no recorded run for that task")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok",
            "live_runs_enabled": bool(os.environ.get("OPENROUTER_API_KEY")),
            "recorded_runs": len(load_results().get("records", []))}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (BASE / "web" / "index.html").read_text(encoding="utf-8")
