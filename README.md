# Practica MIA

[![CI](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml/badge.svg)](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C?logo=langchain&logoColor=white)
![Supabase](https://img.shields.io/badge/Supabase-pgvector-3FCF8E?logo=supabase&logoColor=white)

Ask about Italian bureaucracy in English or Italian and get an answer grounded in official pages,
with a citation card for every source used.

**Live demo: <https://practicamia.onrender.com>** (free hosting: after 15 idle minutes the first load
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
- **Two languages.** English and Italian, for both questions and the interface.
- **13 topics, 29 official sources.** Each question is routed to a topic before searching.
- **Hybrid search.** Vector similarity (pgvector HNSW) and Italian full-text search, merged with
  reciprocal rank fusion.
- **Streaming chat with history.** Tokens arrive over server-sent events; conversations can be
  renamed and deleted.
- **Accounts and privacy.** Supabase Auth, row level security, and account deletion from the app.
- **Free-tier friendly.** Embeddings on the Workers AI free allocation, at most two model calls per question, daily quotas per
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
    E --> M[Embed with<br/>Workers AI]
    M --> D[(Supabase Postgres<br/>+ pgvector)]
```

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router |
| API | Python 3.12, FastAPI, server-sent events |
| Agent | LangGraph, Groq (`openai/gpt-oss-120b`) |
| Embeddings | `bge-m3` on Cloudflare Workers AI, 1024 dimensions |
| Data and auth | Supabase (Postgres, pgvector, Auth, RLS) |
| Ingest | httpx, trafilatura, pypdf |
| Delivery | One Docker image, GitHub Actions |

## Getting started

You need Python 3.12, Node.js 22, a Supabase project, a Groq API key and a
Cloudflare Workers AI API token with its account ID.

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

- [ ] Read scanned PDFs and photos of documents
- [ ] Point `practicamia.eu.org` at the app once the domain is approved

### Interface

- [ ] Rate an answer up or down, to find the weak ones
- [ ] Preview the source passage behind an answer from its citation card
- [ ] Make an edited question replace the old one instead of being added below it
- [ ] Pin chats

### Search and sources

- [ ] Merge the best unfiltered matches into topic-filtered results, so an answer filed under another
  topic is still found
- [ ] Add [ISEE](https://www.inps.it/it/it/dettaglio-scheda.it.schede-servizio-strumento.schede-servizi.Portale-unico-ISEE.html) (INPS)
- [ ] Add [online resignation](https://www.lavoro.gov.it/strumenti-e-servizi/Dimissioni-volontarie/Pagine/default)
  and [D.lgs. 66/2003](https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:decreto.legislativo:2003-04-08;66) on paid leave
- [ ] Add [hiring a domestic worker](https://www.inps.it/it/it/dettaglio-scheda.it.schede-servizio-strumento.schede-servizi.formalizzare-l-assunzione-di-un-lavoratore-domestico.html) (INPS)
- [ ] Add [marriage with a foreign citizen](https://www.giustizia.it/giustizia/page/it/coppie_di_nazionalita_diverse_matrimonio)
  (last updated 2020, check it is still current)
- [ ] Add the [flat-rate tax scheme](https://www.agenziaentrate.gov.it/portale/regime-forfetario-le-regole-2020-/infogen-regime-forfetario-le-regole-2020-) for a partita IVA
- [ ] Add the [passport](https://www.poliziadistato.it/articolo/passaporto) page

### Agent tools

Let the model call these itself, with at most three tool rounds per question to stay within the
daily and per-minute limits.

- [ ] `search_sources`: search the indexed official sources again, with its own query and topic,
  for questions that span several topics
- [ ] `ask_user`: ask for a missing detail before answering, such as EU or non-EU citizen, comune or
  permit type
- [ ] `calculate_deadline`: work out a due date, counting weekends and public holidays, from a period
  stated in a source or in the user's letter
- [ ] `create_checklist`: return structured steps with documents, office, fee and source
- [ ] `find_office`: find the questura, ASL, CAF or patronato for a comune (needs a reliable dataset)

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change and [SECURITY.md](SECURITY.md) to report a
vulnerability.

## License

[MIT](LICENSE)

## Disclaimer

Practica MIA is not a government service and does not give legal advice. Check the cited official
page before acting on an answer, and do not paste permit numbers or other personal identifiers into
the chat. An attached PDF is sent to the model provider, so attach only what you are willing to share.
