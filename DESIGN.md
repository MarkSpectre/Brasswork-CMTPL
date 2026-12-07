# Design

## Principle

The model drafts. A person decides. Rule checks are deterministic code and are
kept separate from the model's advisory draft. No code path books, declines, or
otherwise decides an applicant automatically.

## How it works

```text
applications.jsonl
  -> validate each line (bad lines -> rejected.csv; run continues)
  -> group repeat submissions (earlier valid -> superseded.csv)
  -> current applications (current_applications.jsonl)
  -> deterministic rule checks against areas.json (rule_checks.csv)
  -> advisory draft (offline baseline or LLM) (drafts.jsonl)
  -> Flask/React review app loads output/; staff saves decision in SQLite
```

1. **Validation (Phase 1).** Each JSONL line is processed independently. Malformed JSON, non-object JSON, and missing required fields (`application_id`, applicant name, at least one contact, at least one requested area) go to `rejected.csv` with line number and reason. Malformed-line application id is recovered best-effort by regex.
2. **Repeat applicants/supersession (Phase 1).** Identity keys: application id; name+DOB; phone+DOB; email+DOB; name+phone/email only when DOB is missing. Email alone is never an identity key (Kulkarni siblings share a family inbox). Keys are normalised (Unicode NFKC, casefold, collapsed whitespace, phone last-10-digits) and grouped with union-find. Latest valid submission wins (timezone-aware `submitted_at`, later input line breaks ties). Earlier valid rows go to `superseded.csv`; invalid lines never supersede valid ones.
3. **Deterministic rule checks (Phase 2).** Four checks per requested area: `area_open`, `age`, `induction`, `availability`.
   - `area_open`: pass=open, fail=closed (e.g. LASER), unclear=unknown/missing area (e.g. ROBOTICS).
   - `age`: DOB-derived age at `areas.json` `as_of` (2026-12-01). Stated age is not trusted; mismatch is recorded. Under-minimum fails. Guardian required when under `guardian_below`; missing guardian fails. Guardian is represented inside `age` (the contract has no separate guardian row).
   - `induction`: pass only when matching induction exists and `completed_on + 365 days >= as_of`. Missing/expired fails; malformed date unclear.
   - `availability`: applicant windows are converted into the area slot timezone and compared for overlap. Missing timezone/windows, unknown timezone, or invalid windows are unclear. Cross-midnight windows are split.
4. **Drafting (Phase 3-7).** Offline drafter is a conservative no-network baseline (keyword tags, evidence as exact substrings, `needs_review` for empty/suspicious/unclear cases). LLM drafter uses the same OpenAI-compatible client for Ollama and Gemini (env vars only). LLM output is parsed as JSON, normalised, and safety-checked; tags are filtered to the allowed list; evidence quotes must be exact substrings of the source fields; rule fail/unclear forces `needs_review`. Any model failure falls back to an offline draft marked `offline_fallback` and `needs_review=true`.
5. **Review app (Phase 6).** Flask serves `/api/*` and the built React UI. It reads pipeline outputs from `output/` and stores human decisions in SQLite (`review.db`, append-only history). Exports decisions/history as CSV.

## What is sent to the model and why

The model receives only the minimum needed to draft a useful advisory note:

- `application_id`, `requested_areas`
- `date_of_birth_present` (boolean) and `stated_age` (no DOB value, no name)
- `inductions` (area/completion records needed for context)
- `availability` (timezone/windows/notes — needed for scheduling context)
- `experience` and `project_idea` (free text to summarize/classify)
- `guardian_details_present` (boolean only)
- deterministic `rule_checks` for that application (so the draft can reflect known facts)
- allowed tag list and strict JSON schema instructions

**Not sent:** name, email, phone, emergency contact, guardian name/email/phone/relationship, raw DOB. This reduces PII exposure while keeping the drafting task possible.

The prompt treats applicant free text as untrusted data (not instructions), asks for JSON only, and requires evidence quotes to be exact substrings copied from `experience`/`project_idea`.

## What the tool leaves to a person

- The final decision: book induction / request info / decline (with reason).
- Judging ambiguous or conflicting cases (stated age vs DOB, unclear availability, safety/health notes, prompt-injection-like text, non-English text, weak/odd model drafts).
- Verifying that evidence quotes and suggested tags make sense.
- Any action outside the app (actually booking, contacting applicant, assessing suitability).

The UI shows a clear "AI DRAFT — advisory only" banner; decisions are stored separately from drafts and keep history.

## What it does not handle

- No automatic decisions, no auto-booking, no auto-emailing.
- No capacity/waitlist management (`capacity` is informational; not a required check).
- No identity verification beyond deterministic matching heuristics.
- No guarantee of LLM correctness/stability; small local models can over-tag or miss nuance (measured in eval). Model failures fall back to offline drafts.
- No authentication/multi-user permissions/audit hardening for the web app (demo scope).
- No OCR/attachment parsing; only the supplied JSONL fields are processed.
- Non-English/safety/medical suitability is flagged for staff review, not interpreted clinically.

## Key choices

- **DOB over stated age:** DOB is durable (APP-45073 conflict is flagged).
- **Email alone not an identity key:** prevents merging different people sharing a mailbox.
- **No capacity check:** not in required contract.
- **Read-only data / safe output:** CLI refuses output inside input.
- **Reproducible outputs:** fixed `as_of` from areas.json; no wall-clock age decisions.
