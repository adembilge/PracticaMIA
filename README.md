# Practica MIA

[![CI](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml/badge.svg)](https://github.com/adembilge/PracticaMIA/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![Supabase](https://img.shields.io/badge/Supabase-pgvector-3FCF8E?logo=supabase&logoColor=white)

**Ask about Italian bureaucracy in English or Italian. The answer comes from official pages, with a
card for every source it used, and when the pages do not say, it says so.**

Live: **<https://practicamia.it>** (free hosting: after 15 idle minutes the first load takes about a
minute).

<!-- Demo: the promo video goes here (a link or an embedded player), above the screenshot. -->

<img src="docs/screenshots/chat.jpg" alt="An answer about SPID with two citation cards" width="720">

## Why you can trust an answer

A language model that answers from memory will sound sure about a fee or a deadline it has made up.
Practica MIA is built so that it cannot do that quietly.

- **It answers only from official pages.** About 230 pages (52 catalogued sources plus pages copied
  by hand) from the Police, the Interior Ministry, ANPR, INPS, the Revenue Agency, Normattiva and
  others, split into about 1,500 passages.
- **Every answer cites its sources.** Citations are checked against the passages that were actually
  retrieved, and any URL the model writes itself is stripped.
- **It says when it does not know.** If the pages do not state a fee, a time or a rule, the answer
  says that, instead of "it depends on your office". It then points to the responsible official
  portal.
- **It asks when the rule depends on you.** EU or non-EU, permit type, comune: the answer ends with
  one short question, and your short reply is read together with the question it answers.
- **It reads your letters.** Attach a PDF and ask what it means. The file is not stored and common
  identifiers are hidden before the text is sent on.

| Sign in | Official sources | Mobile |
| --- | --- | --- |
| <img src="docs/screenshots/sign-in.jpg" alt="Sign-in page" width="320"> | <img src="docs/screenshots/sources.jpg" alt="List of official sources" width="320"> | <img src="docs/screenshots/mobile.jpg" alt="Chat on a phone" width="140"> |

## How well it works

161 golden questions (plus 13 the sources cannot answer) are scored against the live search, so a
change that makes things worse is caught before it ships. Measured on 14 December 2026, on the first
93 (and 8); on the 103 whose pages are already stored, the search finds the expected source for 102
and puts it first for 93:

| Check | Result |
| --- | --- |
| The expected official source is among the passages | 92 / 93 |
| It comes first | 84 / 93 |
| The expected page (or article of a law) is found | 91 / 93 |
| The passages hold the answer the sources give | 61 / 64 |
| Questions the sources cannot answer, declined | 8 / 8 |
| The answer cites the expected page | 85 / 93 |
| Every claim in the answer is supported by the cited passages | 75 / 93 (651 of 696 claims) |
| The answer states the expected fact | 61 / 64 |

What is not measured yet: how real people use it. A second model checked each answer once
(see [`docs/evaluation.md`](docs/evaluation.md)); it is stricter than a reader would be, so the unsupported
claims are leads to read, not proof of errors. The 93 questions were written by the author, so these
numbers say the search works on questions like them, not that it works on yours.

## Four decisions

**1. Sources first, model second.** The model gets at most four passages (seven for a long message
that asks several things) and is told to add no step,
fee, office or deadline that none of them states. This is a rule in the prompt, not a check: whether
the answers keep to it is what the second-model check in [`docs/evaluation.md`](docs/evaluation.md) is for. One rule backfired and
was fixed: "say that the local office may apply the rule differently" made the model explain a wait it
did not know with "it varies by ASL", so it now applies only to what the sources leave to the office.

**2. Route to a subject, but not when unsure.** A question is routed to one of 13 subjects before
searching, which helps (without routing, three answers left the passages). But a wrong subject cost
more than none: when the two nearest subjects are within 0.03 of each other the search covers every
subject, and the right page came first in 84 of 93 searches instead of 79.

**3. Measure, then keep or undo.** Three changes looked right and were not kept: filing the health
articles of the immigration law under the health subject (one question fewer passed, and the very
question that started it failed), new wording for the subject descriptions (one more of 31 new
questions routed right), and one part of a page per answer (no change). Each was tried, measured and
undone, and the reason is written down.

**4. It must run on a free tier.** Embeddings run on the Workers AI free allocation, a question
costs at most three model calls (a long message is first split into its questions), every question is embedded once (requests on the golden questions fell
from 187 to 98 by keeping recent ones), there are daily quotas per user and overall, and answers go
through Vercel AI Gateway with Groq as the fallback.

## The hardest bug

A non-EU student in Milan with a broken jaw asked, in one long message, whether the student health
insurance bought in their home country was enough. The answer was "the pages do not state it", although the
law that answers it (the 700 euro a year voluntary enrolment of Art. 34 of the immigration act) was in
the database, and it was found when the question was short.

It took three layers. The long message was routed to the education subject, so the search never looked
at the health pages. The law on health care for foreigners sits in the immigration act, so it was
outside the subject the question went to. And the question held several questions at once, which blurred
the search. The fixes were a description of the health subject that includes insurance, hospital and
surgery; searching each question inside a long message on its own; letting the law on health care reach
a health question; and adding official regional pages. The Ministry of Health's own pages refuse
crawlers behind a bot check, and the crawler does not try to get around that: such pages are read in a
browser and saved by hand with their address and date, and flagged when they are 120 days old. The
question is now one of the golden questions.

One article (Art. 35, what a foreigner not enrolled in the health service pays) still does not reach
that answer, and its golden question fails on purpose, so it stays visible.

## How it works

```mermaid
flowchart LR
    Q[Question] --> L{English or<br/>Italian?}
    L -- no --> U[Ask again in<br/>EN or IT]
    L -- yes --> T[Route to subject,<br/>or all subjects if unsure]
    T --> R[Hybrid retrieval<br/>up to 4 passages]
    R -- nothing found --> P[Point to the<br/>official portal]
    R --> G[Generate answer]
    G -- needs a better query, once --> R
    G --> C[Validate citations]
    C --> S[Stream to the user]
```

The search is hybrid: vector similarity (pgvector HNSW) and Italian full-text search, merged with
reciprocal rank fusion. A short follow-up such as "and for my wife?" is searched with the question it
belongs to.

The corpus is built separately, every week for the core sources and monthly for all of them:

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
| Model | `openai/gpt-oss-120b` on Groq, through Vercel AI Gateway or directly (`gpt-oss-20b` as fallback), LangChain model clients |
| Embeddings | `bge-m3` on Cloudflare Workers AI, 1024 dimensions |
| Data and auth | Supabase (Postgres, pgvector, Auth, row level security) |
| Ingest | httpx, trafilatura, pypdf |
| Delivery | One Docker image, GitHub Actions |

## Run it

You need Python 3.12, Node.js 22, a Supabase project, a Groq API key and a Cloudflare Workers AI token.

```bash
git clone https://github.com/adembilge/PracticaMIA.git && cd PracticaMIA
cp .env.example .env && cp frontend/.env.example frontend/.env.local   # fill both in
pip install -e "backend[dev]" && python -m ingest run --batch all      # build the corpus
uvicorn app.main:app --app-dir backend --port 8000                      # the API
cd frontend && npm ci && npm run dev                                    # http://localhost:5173
```

The full steps (database, Docker, CAPTCHA, pages copied by hand) are in [`docs/setup.md`](docs/setup.md).
Run the tests with `python -m pytest --rootdir=backend -m "not integration"`.

## More

- [`docs/setup.md`](docs/setup.md): installing, Docker, CAPTCHA, tests
- [`docs/evaluation.md`](docs/evaluation.md): the golden questions, baselines, the judge
- [`docs/operations.md`](docs/operations.md): published answers, response time, scheduled recrawls
- [`docs/superpowers`](docs/superpowers): the build plan, phase by phase (in Turkish)

```text
backend/app/        API, agent, retrieval, quotas
backend/ingest/     crawler, extraction, chunking, source catalog
backend/evals/      answer quality report
backend/tests/      unit tests and golden questions
frontend/src/       React interface
supabase/           database schema
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change and [SECURITY.md](SECURITY.md) to report a
vulnerability. [MIT license](LICENSE).

## Limits

Answers are in English or Italian; a question in another language is translated for the search (a very
short one may not be recognised as such). About 40 questions a day for everyone, 15 per person, because it runs on free
tiers. The pages are as they were when last crawled: each answer shows the day, and an official site may
have changed since. It has not yet been tried by the people it is for.

## Disclaimer

Practica MIA is not a government service and does not give legal advice. Check the cited official
page before acting on an answer, and do not paste permit numbers or other personal identifiers into
the chat. An attached PDF is sent to the model provider, so attach only what you are willing to share.
