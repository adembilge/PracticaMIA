# Practica MIA

[![CI](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml/badge.svg)](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Supabase](https://img.shields.io/badge/Supabase-pgvector-3FCF8E?logo=supabase&logoColor=white)

Ask about Italian bureaucracy in English or Italian and get an answer grounded in official pages,
with a citation card for every source used.

**Live demo: <https://practicamia.it>** (free hosting: after 15 idle minutes the first load
takes about a minute).

Residence permits, citizenship, civil registry, SPID and CIE, tax, health care, work, welfare and
more: the answer comes from text crawled from official sources, not from the model's memory.

## Screenshots

An answer with its citation cards:

<img src="docs/screenshots/chat.jpg" alt="An answer about SPID with two citation cards" width="720">

| Sign in | Official sources | Mobile |
| --- | --- | --- |
| <img src="docs/screenshots/sign-in.jpg" alt="Sign-in page" width="320"> | <img src="docs/screenshots/sources.jpg" alt="List of official sources" width="320"> | <img src="docs/screenshots/mobile.jpg" alt="Chat on a phone" width="140"> |

## What it does

- **Cited answers.** Citations are checked against the passages that were actually retrieved, and
  URLs written by the model are stripped.
- **Honest fallback.** When retrieval finds nothing, the app says so and points to the responsible
  official portal.
- **Ask about a PDF.** Attach a letter or a form and ask what it means. The file is not stored, common
  identifiers are hidden before its text is sent on, and only official pages are cited.
- **Asks when it matters.** When the rule depends on something about you, such as EU or non-EU
  citizenship, the answer ends by asking, and your short reply is read together with the question.
- **Two languages.** English and Italian, for both questions and the interface.
- **13 topics, 38 official sources.** Each question is routed to a topic before searching.
- **Hybrid search.** Vector similarity (pgvector HNSW) and Italian full-text search, merged with
  reciprocal rank fusion.
- **Streaming chat with history.** Tokens arrive over server-sent events; conversations can be
  searched, renamed and deleted.
- **Accounts and privacy.** Supabase Auth, row level security, and account deletion from the app.
- **Free-tier friendly.** Embeddings on the Workers AI free allocation, at most two model calls per question, daily quotas per
  user and overall. With an
  AI Gateway key, answers come through Vercel; Groq is asked directly if that fails.

## How it works

```mermaid
flowchart LR
    Q[Question] --> L{English or<br/>Italian?}
    L -- no --> U[Ask again in<br/>EN or IT]
    L -- yes --> T[Route to topic]
    T --> R[Hybrid retrieval<br/>up to 4 passages]
    R -- nothing found --> P[Point to the<br/>official portal]
    R --> G[Generate answer]
    G -- needs a better query, once --> R
    G --> C[Validate citations]
    C --> S[Stream to the user]
```

The corpus is built separately:

```mermaid
flowchart LR
    A[sources.yaml] --> F[Fetch allowlisted<br/>HTML and PDF]
    F --> E[Extract and chunk]
    E --> M[Embed with<br/>Workers AI]
    M --> D[(Supabase Postgres<br/>+ pgvector)]
```

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router |
| API | Python 3.12, FastAPI, server-sent events |
| Agent | LangChain model clients, `openai/gpt-oss-120b` on Groq, through Vercel AI Gateway or directly (`gpt-oss-20b` as fallback) |
| Embeddings | `bge-m3` on Cloudflare Workers AI, 1024 dimensions |
| Data and auth | Supabase (Postgres, pgvector, Auth, RLS) |
| Ingest | httpx, trafilatura, pypdf |
| Delivery | One Docker image, GitHub Actions |

## Getting started

You need Python 3.12, Node.js 22, a Supabase project, a Groq API key and a
Cloudflare Workers AI API token with its account ID. A Vercel AI Gateway key
(`AI_GATEWAY_API_KEY`) is optional.

**1. Configure**

```bash
git clone https://github.com/adembilge/PracticaMIA.git
cd PracticaMIA
cp .env.example .env
cp frontend/.env.example frontend/.env.local
```

Fill in both files. The service role key belongs only in `.env`; the frontend takes the public anon
key.

**2. Create the database**

Run the files in [`supabase/migrations`](supabase/migrations) in order in the Supabase SQL editor, or
apply them with `supabase db push`.

**3. Install and build the corpus**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e "backend[dev]"
python -m ingest run --batch all
```

Add `--dry-run` to see what a run would write and delete without changing the database.

Some official sites refuse crawlers (the Ministry of Health's pages sit behind a bot check), and the
crawler does not try to get around that. Read such a page in a browser instead and save its wording as
a file in [`backend/ingest/manual`](backend/ingest/manual): the page's real address and the day it was
copied in a header, then the text as it stands, with no menus, footers or summary. Load them with
`python -m ingest manual` (also with `--dry-run`). A citation then points at the real address, and a copy
older than 120 days is flagged so the page gets read again. The header and its rules are described at the
top of [`backend/ingest/manual.py`](backend/ingest/manual.py).

**4. Run**

```bash
uvicorn app.main:app --app-dir backend --port 8000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>.

To work on the interface without Supabase or the API, run `npm run dev:mock` in `frontend/`. It
serves fake sign-in and sample data, and is left out of production builds.

### Docker

The interface and the API ship in one image on port 8080:

```bash
docker build -t practica-mia \
  --build-arg VITE_SUPABASE_URL=https://your-project.supabase.co \
  --build-arg VITE_SUPABASE_ANON_KEY=your-anon-key .
docker run --env-file .env -p 8080:8080 practica-mia
```

### CAPTCHA

Sign-in, sign-up and password reset can require [Cloudflare Turnstile](https://developers.cloudflare.com/turnstile/).
It is off unless a site key is set.

1. Create a Turnstile widget for your domain.
2. Build with `VITE_TURNSTILE_SITE_KEY` (in `frontend/.env.production` or as a `--build-arg`) and deploy.
3. Only then turn on CAPTCHA protection in Supabase under Authentication, with the secret key.
   Turning it on first locks everyone out.

## Tests

```bash
python -m pytest --rootdir=backend -m "not integration"
cd frontend && npm run build
```

Tests marked `integration` need Supabase, Groq or Cloudflare. CI runs the unit tests, the type
check and the build, then starts the container and checks it.

## Answer quality

The golden questions in [`backend/tests/golden`](backend/tests/golden) are scored against the live
search: right subject, expected source and page, and, where `expect` lists how the sources word the answer,
whether the retrieved passages hold it.

```bash
python -m evals --baseline backend/evals/baseline.json
```

It fails when a question that passed in the baseline no longer does. After a change that improves
the results, record them with `--save backend/evals/baseline.json`. `--answers` also asks the model,
checks the citations and asks the questions in `unanswerable.jsonl`, which the sources cannot answer,
to see that the reply says so; it spends the same credit or allowance as the app, so `--only` can narrow it to
a few questions.

`--judge` also has a second model, one the app does not answer with, check each answer: whether the
passages it cites support every claim and, where `expect` is given, whether it states that fact. The
judge runs on Groq and a full run can need more than the free daily allowance, so save it and continue
on another day:

```bash
python -m evals --judge --save judged.json --resume
```

## Published answers

The pre-printed questions can have an answer written once, kept in
[`backend/app/answer_pages`](backend/app/answer_pages) with the passages it rests on:

```bash
cd backend && python -m ingest.answers draft
```

A draft does nothing until someone checks it against its passages and writes the date after
`checked:` in its header. From the next deploy a checked answer is given in the chat without a
model call or quota, and is published as a plain HTML page under `/answers`, listed in
`sitemap.xml`. After each recrawl `python -m ingest.answers check` fails for every page whose
passages changed: check it again, or delete it and make a new draft.

## Response time and errors

The server writes one JSON line per question: how it ended, how long it took, the model calls and
tokens, and for a failure its type and place in the code. It holds no question, answer, document or
user id. To get the p50 and p95 response time, save the server's log lines to a file and run:

```bash
cd backend && python -m evals.latency ../server.log
```

## Project layout

```text
backend/app/        API, agent graph, retrieval, quotas
backend/ingest/     crawler, extraction, chunking, source catalog
backend/evals/      answer quality report
backend/tests/      unit tests and golden questions
frontend/src/       React interface
supabase/           database schema
docs/               build plan, phase by phase (Turkish)
```

A GitHub Actions job recrawls the core sources every week (batch A: immigration, citizenship, civil
registry, digital identity) and all sources on the 1st of each month, then runs the quality report.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change and [SECURITY.md](SECURITY.md) to report a
vulnerability.

## License

[MIT](LICENSE)

## Disclaimer

Practica MIA is not a government service and does not give legal advice. Check the cited official
page before acting on an answer, and do not paste permit numbers or other personal identifiers into
the chat. An attached PDF is sent to the model provider, so attach only what you are willing to share.
