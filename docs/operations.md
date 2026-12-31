# Operations

What runs after the app is deployed.

## Published answers

The pre-printed questions can have an answer written once, kept in
[`backend/app/answer_pages`](../backend/app/answer_pages) with the passages it rests on. Run it from
the repository root, where `.env` is read:

```bash
python -m ingest.answers draft
```

A draft does nothing until someone checks it against its passages and writes the date after
`checked:` in its header. From the next deploy a checked answer is given in the chat without a
model call or quota, and is published as a plain HTML page under `/answers`, listed in
`sitemap.xml`. After each recrawl `python -m ingest.answers check` fails for every checked page whose
passages changed: check it again, or delete it and make a new draft.

## Response time and errors

The server writes one JSON line per question: how it ended, how long it took, the model calls and
tokens, and for a failure its type and place in the code. It holds no question, answer, document or
user id. To get the p50 and p95 response time, save the server's log lines to a file and run:

```bash
cd backend && python -m evals.latency ../server.log
```

A GitHub Actions job recrawls the core sources every week (batch A: immigration, citizenship, civil
registry, digital identity) and all sources on the 1st of each month, then runs the quality report.

## Sites that refuse the job

Some official sites answer a request from GitHub's servers with a refusal: the Police pages return
an "Accesso negato" page and the immigration portal a 403. The crawler keeps the copy it has, and
the sources page shows the source in error. The crawler does not try to get around a refusal. To
refresh these pages, run the batch from a computer the site answers (`python -m ingest run --batch a`
from the repository root), or copy the page by hand (see [`setup.md`](setup.md)).
