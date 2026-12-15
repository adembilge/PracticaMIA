# Overnight review, 15 December 2026

Branch `agent/overnight-review`, one pull request (#369), not merged. I did not change retrieval
scoring, routing or the prompt. I made no writes to the live database: I only ran reads and the free
search check. I ran no ingest and did not use the judge. The newest part comes first.

## Added after your review (morning, 15 December)

### What you have to do

1. **Run the ingest for the new sources.** Nothing is in the database yet:
   - `python -m ingest run --batch a` for the ANPR certificates page;
   - `--batch b` for quadro RW;
   - `--batch c` for maternity and the nursery bonus;
   - or `--batch all`.
2. **Re-record the baseline** with `python -m evals --save backend/evals/baseline.json`. Until the
   ingest has run, the four new golden questions fail ("page not found"). They are not in the
   baseline, so CI and the weekly check do not fail because of them.
3. **Turn on "Confirm email" in the Supabase dashboard:** Authentication → Sign In / Providers →
   Email → "Confirm email". I cannot see whether it is on.
4. **Turn on the CAPTCHA**, in this order, because turning it on first in Supabase locks everyone
   out:
   - Build the frontend with `VITE_TURNSTILE_SITE_KEY` and deploy.
   - Then turn on CAPTCHA protection in Supabase: Authentication → Attack Protection (older dashboards:
     Settings) → "Enable CAPTCHA protection", with Turnstile and the secret key.

   The steps are in `docs/setup.md`, section CAPTCHA. I cannot see whether it is on either.

### New sources (`backend/ingest/sources.yaml`)

I fetched each page with the crawler's own fetch (allowlist and robots) and its own extraction. Each
page answered 200 with real content, not only a menu.

| Source | Page | Topic, batch | Extracted |
| --- | --- | --- | --- |
| `anpr-cittadino` (one more start page) | `anagrafenazionale.interno.it/area-cittadino/certificati/` | anagrafe, a | 2,187 words, 6 chunks |
| `inps-maternita` | INPS "Indennità per congedo di maternità e di paternità alternativo per lavoratrici e lavoratori dipendenti" | lavoro_previdenza, c | 2,550 words, 6 chunks |
| `inps-bonus-nido` | INPS "Bonus asilo nido e forme di supporto presso la propria abitazione" | famiglia, c | 753 words, 2 chunks |
| `agenzia-quadro-rw` | `infoprecompilata.agenziaentrate.gov.it/portale/quadro-rw` | fisco, b | 475 words, 1 chunk |

- **Why the ANPR page was missing:** its link text is "Certificati", and the source's keyword is
  "certificato", so the crawler never followed it.
- **Maternity topic:** I first put maternity under `famiglia`. The router sends the question to
  `lavoro_previdenza`, and the employee benefits from INPS are filed there, so I moved it.
- **Crawl size:** each new source has `max_pages: 3` and one narrow keyword, so it does not crawl the
  whole INPS site.
- **Quadro RW:** the only current official HTML page I found is on the precompilata help site. The
  other results were long PDF instructions, or a 2015 help file that still gives the old €10,000
  threshold.

**Four golden questions.** Each `expect` is copied from the page text:

| Question | `expect` |
| --- | --- |
| Residence certificate cost on ANPR | "imposta di bollo di 16 euro" |
| Bonus asilo nido maximum | "3.600 euro" |
| Maternity allowance | "80% della retribuzione" |
| Foreign bank account and quadro RW | "15.000 euro" |

**Search check now:** 98/107, **0 worse than the baseline**. The 4 new questions fail until the
ingest runs; the other 5 failures are the old ones.

### Confirmed email for questions and documents (`backend/app/auth.py`)

- **What the backend did before:** it accepted any valid token, whether or not the address was
  confirmed.
- **What it checks now:** the two routes that spend the shared capacity, asking a question and
  reading a PDF, use a new dependency, `confirmed_user_id`.
  - It reads `email_confirmed_at` from Supabase (admin API).
  - It does not use the token's `user_metadata`, because the user can change that.
- **Cache:** a confirmed user is asked once per process.
- **Results:** an unconfirmed address gets 403 with code `unconfirmed`, which the app shows in
  English and Italian. If Supabase cannot be asked, the reply is 503, never a pass.
- **Still open to unconfirmed users:** reading chats, exporting and deleting the account.
- **Existing accounts are not affected.** I counted the live accounts read-only (counts only, no
  personal data): 5 users, 3 Google and 2 email, all confirmed. Google accounts arrive confirmed.
  The app uses no anonymous sign-in.
- **Tests:**
  - `test_an_unconfirmed_address_cannot_ask`
  - `test_a_confirmed_address_is_checked_once`
  - `test_a_failed_check_is_not_taken_as_confirmed`
  - `test_confirmation_is_read_from_the_account`
  - A `conftest.py` fixture treats the other test users as confirmed.

**Checks:** backend 600 passed, 5 skipped. Frontend build passes. Search check as above.

## What I changed

**Backend**

1. **The crawler keeps a page through a short outage** (`backend/ingest/__main__.py`, `_gone`).
   - Before: a discovered page that answered 503 or 429 with a `text/plain` or JSON body was skipped
     as `type`. That counted as "the page is gone", so a complete crawl deleted the page and its
     chunks.
   - Now: `type` and `login` count as gone only after a 2xx, 404 or 410 answer.
   - Test: `test_a_maintenance_reply_of_another_type_does_not_delete_the_page`.
2. **Leaving during a refused edit keeps the old messages** (`backend/app/api/messages.py`).
   - Before: a reader edits a question, the quota is full, and the page is closed while the error is
     sent. The old question and its answer were deleted, and the new wording was never stored.
   - Now: the replaced messages go only once the new question is stored.
   - Test: `test_leaving_while_an_edit_is_refused_keeps_the_old_messages` (it failed before the fix).
3. **A long run of punctuation no longer costs seconds of CPU** (`backend/app/rag/language.py`).
   - Before: the regular expression that finds "answer in English" took about **6 seconds** on a
     message of 8,000 dots or newlines, and 3 seconds on ", , , ...". It runs on every question, so
     a few such messages could block the server.
   - Now: the punctuation runs it skips are bounded to 20 characters, so it runs in linear time. The
     meaning is unchanged, and all the language tests pass.
   - Test: `test_a_long_run_of_punctuation_is_read_quickly`.
4. **A question in another language** (`backend/app/agent/graph.py`, `messages.py`).
   - The reply ("answers in English and Italian") now comes in the interface language.
   - It **no longer counts against the daily quota**, because no service is called.
   - The "portal only" reply (no passages found) still counts. It calls the embedder two or three
     times, and making it free would let one account spend the Workers AI allowance without limit.
   - Tests: `test_an_unsupported_language_is_told_in_the_language_of_the_interface`;
     `test_unsupported_language_skips_model_and_is_not_counted` (renamed from `..._still_increments`).
5. **The police article archive is left out of the crawl** (`backend/ingest/discover.py`).
   - `poliziadistato.it/archivio/keyword/213` is stored as one passage of site menus, and it came
     **first** for "I lost my residence permit. What do I do?".
   - It is deleted at the next complete crawl of that source, so the search check cannot show the
     effect yet.

**Frontend**

6. **Sign-in says why it failed** (`LoginForm.tsx`). An unconfirmed email, too many tries and a
   failed CAPTCHA each get their own message, not always "Check the email and password".
7. **Known server errors are translated** (`lib/api.ts`, `lib/i18n.tsx`). `ApiError` keeps the
   error `code`. `not_found`, `rate_limited`, `too_large`, `upstream` and `error` show translated
   text; any other code shows the server's message.
8. **An unknown address redirects** (`App.tsx`) to `/app` or `/`, not to an empty page.
9. **Two dialogs have accessible names** (`aria-labelledby`): the passage dialog and the delete
   dialog.
10. **Sources stored at `http://` show their card** (`CitationList.tsx`). Two stored pages have an
    `http://` address (`registroimprese.it/ricerca-libera-e-acquisto` and a copy of the immigration
    act). The citation filter accepted only `https://`, so those cards were hidden. Other schemes are
    still never links.
11. **Retrying a stopped edit works the first time** (`ChatPage.tsx`).
    - Before: after a stop, the server had already removed the old question, but the retry still
      named it. The reader got "not found" once, and the next retry worked.
    - Now: once the new question is stored, a stop clears that reference.

**Golden questions and docs**

12. **Five new golden questions** taken from the search, each with `expect` copied from the
    passage:
    - a criminal conviction and citizenship (L. 91/1992 Art. 6)
    - the citizenship oath (Art. 10)
    - the international driving permit (Codice della strada Art. 135)
    - notice to leave a flat (L. 431/1998 Art. 3)
    - choosing a family doctor (salute.gov.it)

    They are **not in `baseline.json`**. Save the baseline when you agree with them.
13. **Docs:**
    - README counts: 103 + 13 questions, 40 sources, about 1,500 passages.
    - README: up to seven passages and three model calls for a long message.
    - `docs/operations.md`: `ingest.answers draft` must run from the root, where `.env` is read.
      With `cd backend` it found no keys.

## What I ran

- **Backend unit tests** after each change: 580 passed before; **595 passed, 5 skipped** at the end.
- **Free search check** (`python -m evals --baseline backend/evals/baseline.json`):
  - Before: 93/98.
  - After the code changes: 93/98.
  - With the new questions: **98/103, 0 worse than the baseline**.
  - The 5 failures were already there. One of them is the Art. 35 question, which fails on purpose.
- **Frontend:** `npm ci` and `npm run build` (tsc and vite) pass after every frontend change. The
  frontend has no unit tests, and I did not open the app in a browser.
- **Model:** one call by hand, about 0.01 USD (finding 1). No `--answers` run, because nothing I
  changed reaches the model's input.
- **Live database:** read-only reads of `documents` and `chunks`, for the ingest check below.

## Review by area

### 1. Security and privacy

- **Auth.** The JWT is checked against Supabase's JWKS. The algorithm comes from the key, not from
  the token. Audience, issuer, `exp` and `sub` are required. Every user route needs it. There is no
  CORS middleware, so only the same origin can call the API. Fine.
- **Quota.** `reserve_quota` locks the day's global row, so it is safe under concurrent requests,
  and `release_quota` cannot go below zero. It runs before the model call and is given back on
  failure. Fine.
- **One person can still use up the whole day's capacity.** Three accounts are enough for the 40
  questions. The CAPTCHA (Turnstile) is turned off unless `VITE_TURNSTILE_SITE_KEY` is set at build
  time, and I could not see whether it is on in production. Question: is it on, and is email
  confirmation required?
- **Size limits.**
  - Body: 64 KB (4 MB for a PDF).
  - Question: 8,000 characters. Document: 6,000. Title: 60. Search: 100.
  - Not limited: the number of chats per account (bounded only by 60 requests a minute), which can
    fill the free database (low).
- **Prompt injection.**
  - Question, history and document are labelled as data. A line that looks like a section name is
    bracketed.
  - Citations are limited to the retrieved passages, and URLs the model writes are removed.
  - The text of retrieved passages is not bracketed the same way. That is low risk, because they
    are official pages.
- **Error messages.** Clients get only fixed messages. FastAPI's 422 echoes the request body, but
  only to the person who sent it.
- **Logs.**
  - No log line of the app holds a question, answer or document. I checked every logger call: each
    writes only an exception type.
  - Uvicorn's access log is on. It writes the path, which holds the chat id, and the client
    address (low). `--no-access-log` in the Dockerfile would remove it.
  - An exception outside the answer path is logged with its message. A database error can quote
    the failing row, for example a chat title (low).

### 2. The answer path under failure

What the reader sees when something breaks:

| What fails | What happens |
| --- | --- |
| Gateway, before any text | Groq is asked instead |
| Groq too (its allowance is used up) | "The answer could not be written. Try again."; the question is not counted |
| Supabase or embedder, before the stream | A translated "Something went wrong" |
| Supabase or embedder, during the stream | The same "Try again" message; the question is not counted |
| A stream that just stops | `GatewayError`; nothing is saved |
| The answer is cut by the token limit | It is saved with the "cut short" note |

- **Nothing is saved half-written.** The whole answer is gathered before it is sent, so a broken
  stream saves nothing.
- **Side effect:** the reader sees no text until the model has finished (often 10 to 30 seconds).
  That is the price of cleaning the whole answer.
- **Timeouts:** 30 s for the embedder, 60 s for each read from the gateway and Groq. There is no
  total limit, so a stream that keeps trickling can last longer (low).
- **Odd input.** I passed odd input through language detection, reply and follow-up handling,
  splitting, the expired-permit check, masking and prompt building. The inputs were emoji only,
  zero-width spaces, whitespace, Arabic, mixed Arabic and Italian, 8,000 repeated letters, words or
  punctuation, a very long URL, and many fake IBANs and IDs.
  - Nothing raised an error.
  - The only slow case was the punctuation one, fixed in item 3.
  - Emoji only falls back to the interface language.
  - Arabic is refused as another language.

### 3. Answer quality on new questions (search only)

I wrote 30 new questions, in English and Italian, on subjects the sources cover. For each I looked at
the four passages the search returns.

**Good**, the right page came first or second (13): the long-term permit fee page, family
reunification (Art. 29) twice, criminal conviction and citizenship, the oath, both CIE questions,
the family doctor, the EHIC (tessera sanitaria page), registering a lease online (RLI), tenant
notice, the international driving permit, and the speed-camera fine (Art. 142; Art. 202, which says
how to pay, is missing).

**Missed: the source is not in the corpus.** These need a new source, not a search change:

| Question | What is missing |
| --- | --- |
| Travel abroad with the renewal receipt | Not on the stored police pages |
| Check if my permit is ready | The police status page is not crawled |
| "How much is the fee for citizenship by marriage?" | Routed to all subjects; the €250 contribution page did not come back |
| "How do I get a residence certificate online?" | The ANPR "Certificati" page is not stored; only "Area cittadino" and "Autocertificazione" are |
| Maternity allowance, nursery bonus (bonus asilo nido) | No INPS page for either |
| Foreign bank account in the tax return (quadro RW) | Not stored |
| Can the landlord enter my flat | Nothing relevant (the answer should decline) |
| Certificato dei carichi pendenti | Only the criminal-record page |
| Recovering SPID after a phone change | Only CIE help pages came back |

**Weak.** Lost residence permit (English and Italian): no page about it. Before item 5, the first
result was the police menu page.

**Birth registration for foreign parents.** A health FAQ came first; DPR 223 Art. 7 came second.

**Proposal.** Add these sources to `sources.yaml` and re-measure with the search check:
- the ANPR "Certificati" page
- the INPS pages for the maternity allowance and the nursery bonus
- the Agenzia delle Entrate page on "quadro RW"

Then add the matching questions to the golden set. I did not change retrieval for any of them.

### 4. Ingest quality (read-only, live database)

- **Size.** 230 documents and 1,468 chunks. Every document has at least one chunk; 111 have exactly
  one.
- **Duplicates.** Only one chunk text is stored under two documents (the university admission
  procedures).
- **Freshness.** The oldest `fetched_at` is 19 days old, so nothing is stale.
- **Menu pages.**
  - `poliziadistato.it/archivio/keyword/213` was all menus (item 5).
  - `anagrafenazionale.interno.it/area-cittadino/` is a list of links, short but harmless.
- **Some chunks hold cookie and navigation text:** 4 of 10 on `cartaidentita.interno.gov.it/assistenza/`,
  and 2 of 2 on a `mit.gov.it` maritime qualifications page.
- **Pages stored at `http://`.**
  - `registroimprese.it/ricerca-libera-e-acquisto` and
    `normattiva.it/...;286!vig=`.
  - The second is a one-chunk second copy of the immigration act.
  - Suggestion: rewrite discovered `http://` links of allowlisted hosts to `https://`, and allow
    only https in `host_allowed`.

### 5. Tests, CI and docs

- CI runs the backend unit tests, the type check and the frontend build, then builds and runs the
  container. It does not run the search check; the weekly ingest job does.
- The frontend has no tests, so items 6 to 11 were checked only by the type check and by reading the
  code.
- `docs/setup.md` matches the real commands. In `docs/operations.md`, the `cd backend` line was
  wrong (item 13).

## Found, not fixed (most important first)

1. **High (product): people who write in Turkish, Arabic or Spanish are turned away.** Proposal
   below.
2. **Medium (ingest): an error page of 200 or more words can replace real content.** Only the titles
   "accesso negato" and "access denied" are blocked (`backend/ingest/upsert.py`). Approach: keep the
   old copy when the new text is much shorter (for example under 40%). Add titles such as "pagina
   non trovata" and "servizio non disponibile".
3. **Medium (ingest): a page can have zero chunks until the next run.** `upsert.py` deletes the old
   chunks and updates the document hash before it inserts the new chunks. Approach: do all three in
   one SQL function, in one transaction.
4. **Medium (sources): the missing pages listed in section 3.** ANPR certificates, maternity, the
   nursery bonus and quadro RW are now in the catalog (see the top). Still missing: the police pages
   on travelling with the receipt and on permit status, carichi pendenti, and SPID recovery.
5. **Medium (accessibility): keyboard focus is lost after sending.** The textarea is disabled while
   the answer is written. Moving the focus back would open the phone keyboard after every answer, so
   this needs a decision. `readOnly` instead of `disabled` is one option.
6. **Low (ingest).**
   - Robots rules and the one-second pause cover only the first host, not the host a redirect lands
     on.
   - Redirects may go to http.
   - A whole page fetch has no time limit.
   - A page shared by two sources changes owner on every crawl.
7. **Low (database).**
   - `match_chunks` has no fixed `search_path`.
   - New functions get Supabase's default execute grant.
8. **Low (frontend).**
   - "Loading" is not translated.
   - `portal_url` is used as a link without a scheme check.
   - Ids are put into URLs without encoding.
   - The sidebar can show an older list after a newer one.
   - A load error stays in the old language.
9. **Low (reliability).**
    - The rate limit is counted per process.
    - The gateway call has no total time limit.

## Two proposals

**A. Translate a question in another language before the search.**

- **How:** when the language is not English or Italian, one short model call turns the question
  into Italian. The search uses the translation. The answer is written in English, or in the
  interface language.
- **Cost:** about 300 input and 60 output tokens, roughly 0.0001 USD per question. The question
  still counts against the quota.
- **Risk:**
  - A wrong translation searches for the wrong thing.
  - Nothing in the golden set measures it.
  - Answering in Turkish or Arabic would also need those languages in the prompt and the notes.
- **Why it matters:** I tried "Oturum iznimi nasıl yenilerim? Please answer in English". The check
  let it through, but the search on the Turkish text found only the Brexit (Withdrawal Agreement)
  page.
- **To decide it:** add 10 golden questions in Turkish, Arabic and Spanish first, and measure.

**B. Do not count replies that used no model.** Done for the unsupported language (item 4). Not done
for the "portal only" reply, for the reason given there. If you want the portal reply free too,
make it free only while the user's count is under the limit (it already is, since the quota is
checked first), and add a cap on embedder calls.

## Capacity and cost

- **Per question:** at most three model calls, with about 15,000 characters in and at most 1,600
  tokens out each. That is roughly 0.002 USD at gateway prices.
- **Per day:** 40 questions cost about 0.1 USD, so 4.6 USD lasts for months. Raising the overall
  limit is cheap.
- **The real limits** are Groq's free allowance (used when the gateway fails) and the Workers AI
  allocation for embeddings.

## Questions for you

1. Turn on "Confirm email" and the CAPTCHA (steps at the top).
2. Translate and answer questions in other languages (proposal A), or stay English and Italian only?
3. Should the "portal only" reply be free too?
4. On phones, should the composer get its focus back after an answer?
5. Are the nine new golden questions right? Save the baseline after the ingest.
