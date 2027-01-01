# ThinkR

ThinkR connects companies, students and faculty through explained AI matching, project listings,
application tracking and automatic proposal drafts.

## About

Companies often have real problems but don't know who in academia can solve them, while students
and faculty struggle to find relevant opportunities. ThinkR brings them together in one platform.

Companies can post internships and projects, or describe a problem informally and receive a draft
proposal with objectives, deliverables and required expertise. The draft also points out missing
details and information that appears confidential. Students and faculty get ranked recommendations
with their matching skills and gaps. Both sides can apply or invite, exchange messages and track
progress.

**Team:** Som Subhro Nath (Lead), Subhranil Paul (Tester and Debug) and Suvrodeep Das.

**Stack:** React, FastAPI, Postgres (SQLite locally), open models on Cloudflare Workers AI
(Ollama locally).

## Deploy free (use a computer, about 4 steps)

1. **GitHub**: create a repository and upload everything in this folder (`Dockerfile` and
   `render.yaml` must be at the top level).
2. **Neon** (neon.com): create a project, then copy its connection string. Pick a region near
   the one you will use on Render.
3. **Cloudflare** (dash.cloudflare.com): open *Workers AI*, choose the REST API option, and copy
   your **Account ID** and create a **Workers AI API token**.
4. **Render** (render.com): *New > Blueprint*, select the repository. When asked, enter
   `DATABASE_URL`, `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`, then apply.

When the build finishes, open `https://<your-app>.onrender.com/api/health?deep=1`.
Both `embedding` and `chat` should say `working`; otherwise the message says what failed.
Never commit keys to GitHub or share them in chat.

## Demo accounts (password `demo1234`)

`company@demo.in`, `faculty@demo.in`, `student@demo.in` (also `energy@`, `iot@`, `dev@`, `ece@demo.in`).

These are public once the site is online, so anyone can use them. Keep all data fictional.
Set `SEED_DEMO=0` before first start to skip them.

## Before presenting

Render's free service sleeps when idle, so open the site a couple of minutes early.

## Run locally

    cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
    cd frontend && npm install && npm run dev      # second terminal, http://localhost:5173

Without Cloudflare variables the app uses Ollama (`ollama pull llama3.2:3b nomic-embed-text`
one at a time), and without Ollama it falls back to keyword matching and templates.

## Tests

    cd backend && pytest

## How matching works

Required skills 55%, meaning similarity 30%, preferred skills 15%. Criteria a listing leaves
empty are dropped and the rest re-weighted.

## Known limits

Confidential-text checks are pattern and model based and can miss things. No email verification,
password reset, file uploads or organisation verification. Rate limits are per server instance.
