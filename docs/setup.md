# Setup

How to run Practica MIA on your own machine.

## Requirements and steps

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

Run the files in [`supabase/migrations`](../supabase/migrations) in order in the Supabase SQL editor, or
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
a file in [`backend/ingest/manual`](../backend/ingest/manual): the page's real address and the day it was
copied in a header, then the text as it stands, with no menus, footers or summary. Load them with
`python -m ingest manual` (also with `--dry-run`). A citation then points at the real address, and a copy
older than 120 days is flagged so the page gets read again. The header and its rules are described at the
top of [`backend/ingest/manual.py`](../backend/ingest/manual.py).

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
