# Practica MIA

[![CI](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml/badge.svg)](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-pgvector-3FCF8E?logo=supabase&logoColor=white)

Ask about Italian bureaucracy in English or Italian and get an answer grounded in official pages,
with a citation card for every source used.

Residence permits, citizenship, civil registry, SPID and CIE, tax, health care, work, welfare and
more: the answer comes from text crawled from official sources, not from the model's memory.

## What it does

- **Cited answers.** Citations are checked against the passages that were actually retrieved, and
  URLs written by the model are stripped.
- **Honest fallback.** When retrieval finds nothing, the app says so and points to the responsible
  official portal.
- **Two languages.** English and Italian, for both questions and the interface.
- **13 topics, 25 official sources.** Each question is routed to a topic before searching.
- **Hybrid search.** Vector similarity (pgvector HNSW) and Italian full-text search, merged with
  reciprocal rank fusion.
- **Streaming chat with history.** Tokens arrive over server-sent events; conversations can be
  renamed and deleted.
- **Accounts and privacy.** Supabase Auth, row level security, and account deletion from the app.
- **Free-tier friendly.** Local embeddings, at most two model calls per question, daily quotas per
  user and overall.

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
    E --> M[Embed locally]
    M --> D[(Supabase Postgres<br/>+ pgvector)]
```

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router |
| API | Python 3.12, FastAPI, server-sent events |
| Agent | LangGraph, Groq (`openai/gpt-oss-120b`) |
| Embeddings | `intfloat/multilingual-e5-small` via FastEmbed, 384 dimensions |
| Data and auth | Supabase (Postgres, pgvector, Auth, RLS) |
| Ingest | httpx, trafilatura, pypdf |
| Delivery | One Docker image, GitHub Actions |

## Getting started

You need Python 3.12, Node.js 22, a Supabase project and a Groq API key.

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

Run [`supabase/migrations/20261125120000_init.sql`](supabase/migrations/20261125120000_init.sql)
in the Supabase SQL editor, or apply it with `supabase db push`.

**3. Install and build the corpus**

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e "backend[dev]"
python -m ingest run --batch all
```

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

## Tests

```bash
python -m pytest --rootdir=backend -m "not integration"
cd frontend && npm run build
```

Tests marked `integration` need Supabase, Groq or a model download. CI runs the unit tests, the type
check and the build, then starts the container and checks it.

## Project layout

```text
backend/app/        API, agent graph, retrieval, quotas
backend/ingest/     crawler, extraction, chunking, source catalog
backend/tests/      unit tests and golden questions
frontend/src/       React interface
supabase/           database schema
docs/               build plan, phase by phase (Turkish)
```

A weekly GitHub Actions job recrawls the core sources (batch A: immigration, citizenship, civil
registry, digital identity).

## TODO

- [ ] Add screenshots (sign-in, chat with citation cards, sources page, mobile view)
- [ ] Deploy to a public HTTPS address
- [ ] Run the weekly ingest job against production

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change and [SECURITY.md](SECURITY.md) to report a
vulnerability.

## License

[MIT](LICENSE)

## Disclaimer

Practica MIA is not a government service and does not give legal advice. Check the cited official
page before acting on an answer, and do not paste permit numbers or other personal identifiers into
the chat.
