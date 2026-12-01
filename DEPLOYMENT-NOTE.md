# Deployment + GitHub status (2026-12-01)

## Live deployment: NOT YET DEPLOYED — Ash-only gate

The app is deploy-ready (Dockerfile serves on port 7860; `render.yaml`
included for Render free tier), but both free-tier hosts need the owner's
account login, which no agent can complete:

- **Hugging Face Spaces** (preferred): Ash's account is `ashishrs`
  (pre-existing, linked to his UNT org). Creating the Space needs his
  Hugging Face login in the browser. No token or password is available to
  this run, and none was requested.
- **Render free tier** (fallback): Ash already has a Render account (Pact
  runs there). Deploying a second service needs his Render login in the
  browser.

What the parent run should do: dispatch a browser task (Ash's logged-in
browser) to create the Space / Render service from this repo, free tier
only, no card at any step. The app serves recorded pilot runs with no API
key; a live run needs `OPENROUTER_API_KEY` set as an env var on the host
(the shared key's remaining balance is $0.53 — live runs should stay
off by default or use a fresh key).

## GitHub repo: NOT YET PUSHED

Local git repo is initialized at `~/workspace/hackathons/zyrelyx/` with all
source files staged. The remote repo does not exist yet. The parent run /
github-daily-sync should create `Ash-projects-personal/forktrial` (public,
MIT) and push. No push was attempted from this run.
