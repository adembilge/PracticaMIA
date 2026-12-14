# Overnight review, 15 December 2026

Branch `agent/overnight-review`, one pull request, not merged. I did not change retrieval, routing,
the prompt or the golden questions. I made no writes to the live database, ran no ingest, and did not
use the judge.

## What I changed

1. **The crawler no longer deletes a page because of a short outage** (`backend/ingest/__main__.py`,
   `_gone`). A discovered page that answered 503 or 429 with a `text/plain` or JSON maintenance body
   was skipped as `type`. That counted as "the page is gone", so a complete crawl deleted the stored
   page and its chunks. Now `type` and `login` count as gone only when the site answered 2xx, 404 or
   410. Test: `test_a_maintenance_reply_of_another_type_does_not_delete_the_page`.
2. **Leaving during a refused edit no longer deletes the old messages** (`backend/app/api/messages.py`).
   A reader edits a question, the quota is full, and the page is closed while the error is sent. The
   stream was closed at that `yield`, so the old question and its answer were deleted, and the new
   wording was never stored. Now the replaced messages go only after the new question is stored.
   Test: `test_leaving_while_an_edit_is_refused_keeps_the_old_messages`. I confirmed that it failed
   before the fix.
3. **A question in another language gets its reply in the interface language**
   (`backend/app/agent/graph.py`). An Italian interface used to get the English sentence. Test:
   `test_an_unsupported_language_is_told_in_the_language_of_the_interface`.
4. **Sign-in says why it failed** (`frontend/src/components/LoginForm.tsx`). Before, it always said
   "Check the email and password". Now an unconfirmed email, too many tries and a failed CAPTCHA get
   their own messages, using the same codes as the register form.
5. **Known server errors appear in the reader's language** (`frontend/src/lib/api.ts`,
   `frontend/src/lib/i18n.tsx`). `ApiError` now keeps the `code`. For `not_found`, `rate_limited`,
   `too_large`, `upstream` and `error` the app shows its own translated text. Any other code still
   shows the server's message.
6. **An unknown address redirects instead of showing an empty page** (`frontend/src/App.tsx`). It
   goes to `/app` when signed in and to `/` otherwise. The server still serves `/answers/...` itself.
7. **The passage dialog and the delete dialog have accessible names** (`aria-labelledby`), so a
   screen reader announces what each dialog is.
8. **README**: the golden set is now 98 + 13, not 93 + 8. The table still holds the 14 December
   numbers and now says so.

## What I ran

- Backend unit tests after each change: `592 passed, 5 skipped` (580 before, plus the new tests).
- Free search check: `python -m evals --baseline backend/evals/baseline.json`, before and after.
  Result: **93/98 passed, 0 worse than the baseline**. Expected source found 97/98, first 88/98,
  page found 96/98, passages hold the answer 67/69. The 5 failures were already there; one of them is
  the Art. 35 question, which fails on purpose.
- Frontend: `npm ci` and `npm run build` (tsc + vite) pass after every frontend change. The frontend
  has no unit tests. I did not open the app in a browser.
- One model call by hand (about 0.01 USD), described in finding 1 below. I did no full `--answers` run,
  because none of my changes touch what the model gets.

## Found, not fixed (most important first)

1. **High (product): people who write in Turkish, Arabic or Spanish are turned away.** Every
   language other than English and Italian gets "answers in English and Italian" (I checked with
   Spanish, Turkish, Arabic, French and German questions). Adding "please answer in English" already
   gets past that check, but the search then runs on the Turkish text. `"Oturum iznimi nasıl
   yenilerim? Please answer in English"` found only the Brexit (Withdrawal Agreement) page. Suggested
   approach: for an unsupported language, have the model translate the question into Italian (one
   extra call). Search with the translation, and answer in English or in the user's language. This
   is a design decision about cost and quality, so measure it on a few new golden questions in those
   languages first.
2. **Medium (capacity): a reply that needs no model call still uses up quota.** This covers the
   unsupported-language reply and the "pages do not state it, start from the portal" reply.
   `test_unsupported_language_skips_model_and_still_increments` says this is on purpose. With only 15
   questions a day per person, a Turkish speaker who asks three times loses three. Possible fix:
   release the reservation when `log.model_calls == 0`. Do you want that?
3. **Medium (ingest): an error page of 200 or more words can replace real content.** Only the titles
   "accesso negato" and "access denied" are blocked (`backend/ingest/upsert.py`). Approach: skip the
   page and keep the old copy when the new text is much shorter than the stored one (for example
   under 40%), and add titles such as "pagina non trovata", "servizio non disponibile" and
   "manutenzione".
4. **Medium (ingest): a page can have zero chunks until the next run.** In `upsert.py`, the old
   chunks are deleted and the document hash is updated before the new chunks are inserted. If the
   insert fails, the page is empty for a week. Approach: do all three steps in one SQL function, in
   one transaction.
5. **Medium (frontend): retrying a stopped edit fails once.** The server has already removed the old
   question, but the retry still names it, so the reader sees "It was not found. Reload the page."
   once. The next retry works. Fix: in the abort branch of `ChatPage.tsx` `submit`, clear `replaces`
   once `onQuestion` has arrived. I left it alone because there are no frontend tests.
6. **Medium (accessibility): keyboard focus is lost after sending.** The textarea is disabled while
   an answer is written, so focus drops to the page body. Moving focus back automatically would open
   the keyboard on phones after every answer, so this needs a decision. Making the field `readOnly`
   instead of `disabled` is one option.
7. **Low (ingest)**:
   - Robots rules and the one-second pause apply to the first host only, not to the host a redirect
     lands on.
   - A redirect may go from https to http (`host_allowed` accepts `http`).
   - There is no time limit for a whole page fetch, only a timeout per read.
   - A page listed by two sources changes owner to whichever source crawled it last.
8. **Low (database)**:
   - `match_chunks` has no fixed `search_path`. Only the service role can call it, so this is a
     linter warning.
   - New functions get Supabase's default execute grant, so each one needs its own `revoke`.
9. **Low (privacy)**:
   - Uvicorn's access log is on. It writes the path, which holds the chat id, and the client address
     it sees. The privacy page already says that provider logs follow the provider's rules.
     `--no-access-log` in the Dockerfile would remove these lines, if you want that.
   - Questions are stored as they are typed. Only attached documents are masked. The composer warns
     about IBANs and emails, but nothing on the server enforces it.
10. **Low (frontend)**:
    - "Loading" in `App.tsx` is not translated.
    - The source list uses `portal_url` as a link without checking that it starts with `https://`.
    - Conversation ids go into API paths without `encodeURIComponent`. The server rejects
      non-UUIDs, so this does no harm.
    - The sidebar list can be overwritten by an older response.
    - A chat-load error stays in the old language after the language is switched.
11. **Low (reliability)**:
    - The rate limit (60 requests a minute) is counted per process, so it is only right with a
      single instance.
    - The gateway call has a timeout per read but no total time limit.
12. **Golden questions**:
    - None are in a third language, so the refusal in finding 1 is checked only by unit tests.
    - None check the "please answer in English" path.
    - Topic counts are uneven (immigrazione 19, impresa 4).
    - Questions with a known source still need adding (see `TODO.md`).

## Capacity and cost

A question costs at most three model calls: splitting a long question, the answer, and one refined
search. Each request is at most about 15,000 characters, with a cap of 1,600 tokens on the output. At
gateway prices for `gpt-oss-120b`, that is roughly 0.002 USD per question. So 40 questions a day costs
about 0.1 USD, and 4.6 USD lasts for months. Raising the overall limit is cheap. Groq's free allowance
is the real limit when the gateway falls back to it.

## Questions for you

1. Should a reply without a model call (another language, portal only) still count against the
   15-a-day quota?
2. Should questions in other languages be translated and answered (finding 1), or should the app
   stay English and Italian only?
3. On phones, should the composer get its focus back after an answer?
