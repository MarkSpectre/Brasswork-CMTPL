# Design

This file records the decisions that matter for correctness, safety, and the
interview. It will be kept to at most two pages in the final version.

## Principle

The model drafts. A person decides. Rule checks are deterministic code and are
kept separate from the model's advisory draft. No code path books, declines, or
otherwise decides an applicant automatically.

## Pipeline flow

```text
applications.jsonl
      |
      v
validate every line  ---> rejected.csv (bad or unusable lines)
      |
      v
group repeat submissions ---> superseded.csv (earlier valid submissions)
      |
      v
current applications ---> rule_checks.csv (Phase 2)
      |
      v
drafting (offline / local / Gemini) ---> drafts.jsonl
      |
      v
review app loads output/ ---> staff decision stored separately in SQLite
```

## Validation

A required application has:

- `application_id`
- an applicant `name`
- at least one contact method (`email` or `phone`)
- at least one requested area

Anything else is not required by the data dictionary. Missing optional fields
are handled later by rule checks (`unclear`) or by the review app.

The reader processes one line at a time. Malformed JSON, non-object JSON, empty
lines, and required-field failures go to `rejected.csv` with the 1-based line
number and a reason. A bad line never stops the run. For malformed JSON the
application id is recovered best-effort so the reviewer can find the source.

## Repeat applicants and supersession

`application_id` is the primary key for a submission. Two different submissions
can, however, belong to the same person. Matching only by id or only by email is
wrong for this dataset:

- `APP-41327` appears twice with the same id and timestamp.
- Zoya Menon applied as `APP-76366` and later as `APP-24485` with a different
  email and phone but the same name and date of birth.
- Two Kulkarni siblings share the family email
  `kulkarni.family@example.net`; an email-only rule would merge two different
  children.

The identity keys are therefore:

- application id;
- name + date of birth;
- phone + date of birth;
- email + date of birth;
- name + phone, and name + email, only when date of birth is unavailable.

Keys are normalised (Unicode NFKC, zero-width characters removed, whitespace
collapsed, case-folded, phone reduced to its last 10 digits). The union-find
groups all keys belonging to the same person.

The latest submission wins. Ordering is by timezone-aware `submitted_at`
(normalised to UTC), with the later input line as a deterministic tie-breaker.
Earlier valid submissions are written to `superseded.csv` with
`replaced_by` pointing at the current application. Invalid lines never supersede
a valid application; they go to `rejected.csv`.

## Why these choices

- **DOB over stated age.** `APP-45073` states age 19 but its DOB implies 15. DOB
  is the durable field; a disagreement will be flagged in Phase 2.
- **Guardian inside the age check.** The output contract has four check names and
  no separate guardian row, so the guardian requirement belongs in `age`.
- **No capacity check.** `capacity` is informational in `areas.json`; the problem
  statement's required checks are `area_open`, `age`, `induction`, and
  `availability`.
- **Read-only data.** The CLI refuses an output folder that is the input folder
  or inside it. Tests use temporary directories.

## What is deliberately left to a person

Everything that is not a mechanical rule. The model may summarise, suggest
areas, ask questions, and flag uncertainty, but it never records a decision.
Staff see the original application, the code's rule results, and the draft, then
choose to book an induction, ask for information, or decline with a reason.
Decision history is append-only and stored separately from the draft.

## Rule checks (Phase 2)

The four required checks are deterministic:

- `area_open`: pass for open areas, fail for closed areas (e.g. LASER), unclear
  for unknown areas (e.g. ROBOTICS).
- `age`: uses DOB-derived age at `areas.json` `as_of` (2026-12-01). Stated age is
  not trusted; a mismatch is recorded. Under-minimum is fail. Missing
  guardian when under `guardian_below` is fail. The guardian requirement lives in
  the `age` check because the output contract has no separate guardian row.
- `induction`: pass only when a matching induction exists and is not expired
  (completed_on + 365 days >= as_of). Expired/missing induction is fail;
  malformed date is unclear.
- `availability`: compares applicant windows to area open slots after converting
  into the area's slot timezone. Missing timezone/windows or unknown timezone is
  unclear. Cross-midnight windows are split.

## Offline draft (Phase 3)

The offline drafter is a conservative baseline with no network calls. It uses
transparent keyword rules for tags, forces `needs_review` for empty text,
instruction-like/prompt-injection text, obvious non-English text, safety/health
notes, missing/failed/unclear rule checks, or low-confidence classification.
Evidence quotes are exact substrings from the source fields.

## Limitations / later phases

- Local-model drafting and evaluation are Phases 4–5.
- The web app is Phase 6.
- Gemini final run/comparison is Phase 7.
- The model input will be minimised: no name, email, phone, emergency contact, or
  guardian contact is sent to the model.
- Prompt injection in applicant free text is treated as data, not instructions;
  tags are filtered to the allowed list and evidence quotes are verified against
  the source fields.
