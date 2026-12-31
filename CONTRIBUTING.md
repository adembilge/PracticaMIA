# Contributing

Thanks for helping. Bug reports, fixes and new official sources are all welcome.

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on the approach.
- Report security problems privately, as described in [SECURITY.md](SECURITY.md).

## Setup

Follow [Getting started](README.md#getting-started) in the README.

## Making a change

1. Branch from `main`.
2. Keep the change focused, and add or update tests for the behavior you touch.
3. Run the checks:

   ```bash
   python -m pytest --rootdir=backend -m "not integration"
   cd frontend && npm test && npm run build
   ```

4. Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`,
   `test:`, `chore:`).
5. Open a pull request that says what changed, why, and how you checked it.

`main` is protected: changes arrive through pull requests and CI has to pass.

## Python dependencies

CI and the image install exact, hashed versions. After editing `backend/pyproject.toml`, regenerate
both files with [uv](https://docs.astral.sh/uv/):

```bash
cd backend
uv pip compile pyproject.toml --universal --python-version 3.12 --generate-hashes -o requirements.txt
uv pip compile pyproject.toml --extra dev --universal --python-version 3.12 --generate-hashes -c requirements.txt -o requirements-dev.txt
```

## Adding a source

Sources live in [`backend/ingest/sources.yaml`](backend/ingest/sources.yaml). Only official public
pages are accepted. The crawler respects `robots.txt`; do not add pages that need a sign-in.

## Never commit

API keys, the Supabase service role key, `.env` files, or personal data such as permit numbers and
tax codes.

By contributing you agree that your work is released under the [MIT License](LICENSE).
