# Deployment + GitHub status (updated 2026-12-06)

## Live deployment: NOT YET DEPLOYED — Ash-only gate

Deadline: Dec 31, 2026, 10:15 AM EST (extended; SUBMISSION.md). Both hosts serve the
recorded pilot runs only; no API key is set on either host and no card is
entered at any step. Docker Spaces on Hugging Face are paid-only, so the
free path is the Gradio Space in `hf-space/`.

### Option A (preferred): Hugging Face Gradio Space — Ash login, ~10 min

1. Sign in at huggingface.co as `ashishrs` (account per the Dec 3 note).
2. New Space: name `forktrial`, SDK **Gradio** (not Docker), hardware
   **CPU basic / free**, public.
3. Upload the four files from `hf-space/`: `README.md`, `app.py`,
   `requirements.txt`, `results.json` (drag-and-drop in the Space's
   Files tab, or "Add file > Upload files").
4. Wait for the build to finish, open the Space, confirm the summary
   shows pick accuracy 1.0 / resolve rate 0.25 (hf-space/README.md) and
   the task picker loads. Copy the Space URL.
5. Paste that URL into SUBMISSION.md "Live deployment" and the Devpost
   form. If Hugging Face asks for a card or paid hardware at any step,
   stop and use Option B.

### Option B (fallback): Render free tier — Ash login, ~10-15 min

1. Sign in at render.com (Ash already has an account; Pact runs there).
2. New > Blueprint (or Web Service) from the public repo
   https://github.com/Ash-projects-personal/forktrial, branch `main`.
   `render.yaml` sets Docker runtime, free plan, health check
   `/api/health`; the Dockerfile binds `$PORT` (else 7860).
3. Deploy, wait for `/api/health` to return ok, open the service URL,
   confirm the pilot summary loads. Copy the URL into SUBMISSION.md
   and the Devpost form. Free tier sleeps when idle; open it once right
   before recording the demo so it is awake on camera.

Note: config fixes made 2026-12-04 (Dockerfile `$PORT`,
render.yaml runtime/branch, hf-space no-op display score, doc fixes)
were pushed to GitHub `main` on 2026-12-04 by the daily sync, so
Option B builds the fixed tree. Option A uploads `hf-space/` files
directly either way.

## GitHub repo: PUSHED 2026-12-03

Public repo: https://github.com/Ash-projects-personal/forktrial
Local `master` tracks `origin/main`; HEAD 0a320ef (Dec 5, deployment fixes) verified Dec 6; tree clean,
up to date with origin/main. Verified locally with
`git status` / `git log`; no push was made in the Dec 4 prep run.
