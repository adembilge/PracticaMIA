# Security Policy

## Reporting a vulnerability

Please do not open a public issue. Use
[private vulnerability reporting](https://github.com/adembilge/PracticaMIA/security/advisories/new)
and include:

- what is affected,
- how to reproduce it,
- what an attacker could do with it.

You can expect a first reply within seven days. Please allow time for a fix before disclosing.

## Supported versions

Only the current `main` branch receives fixes.

## Scope

Of particular interest:

- reading or changing another user's conversations,
- bypassing sign-in or the daily quotas,
- exposing server secrets such as the Supabase service role key, the Groq or AI Gateway key or the
  Cloudflare token,
- making the crawler fetch hosts outside its allowlist.

Test only against your own local installation and your own Supabase project.
