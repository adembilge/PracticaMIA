# Evaluation


The golden questions in [`backend/tests/golden`](../backend/tests/golden) are scored against the live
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

`--presets` keeps only the questions the app suggests, so their answers can be read on their own.
Every one of them has to be a golden question. The monthly job runs this check when the repository
has a `GROQ_API_KEY` secret (and `AI_GATEWAY_API_KEY`, to answer with the same model as the app);
its result is in the job's summary.
