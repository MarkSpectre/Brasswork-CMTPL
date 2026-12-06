# AI log

This file records which AI tools were used, what they produced, and where the
output was checked or changed. It is deliberately honest: the final submission
needs at least three concrete cases where AI output was wrong or had to change.

## Tools used

- OpenCode (Big Pickle) for reading the supplied PDFs, profiling the data,
  scaffolding the repository, and implementing Phase 1 validation/dedupe and its
  tests.
- The model's suggestions were reviewed against the data and the problem
  statement; code and tests were run locally before being accepted.

## Entries

### 1. Identity matching: email was the wrong key

An early design used email as the person key for repeat applications. Profiling
the data showed that the two Kulkarni siblings (`APP-62677` and `APP-92817`)
share the family address `kulkarni.family@example.net`. That rule would have
merged two different children and wrongly superseded one application.

**Change:** identity now uses application id, name + DOB, phone + DOB, email +
DOB, and name + phone/email only when DOB is missing. Email alone is never an
identity key. A regression test covers the sibling case.

### 2. Duplicate ids were not the only repeat applications

The first pass assumed "apply again" meant the same `application_id` appearing
twice. The data also contains Zoya Menon with two different ids (`APP-76366` and
`APP-24485`), the same name and date of birth, and different contact details.

**Change:** added person-level identity keys and tests for the Zoya case. Without
this, both applications would have been treated as current.

### 3. Required fields were over-read

An initial validation idea would have rejected applications with a missing
`submitted_at`, because the field is needed for ordering. Re-reading the data
dictionary showed the required application fields are only id, name, contact,
and at least one requested area.

**Change:** missing/invalid `submitted_at` is accepted and ordered at the
beginning (UTC minimum), with the input line as the tie-breaker. This keeps a
usable application in the pipeline and flags the ordering limitation in the
design rather than silently dropping it.

### 4. Test expectations had to be checked against the real file

The first expected counts for the supplied file were estimates. Running the
implementation against `data/applications.jsonl` produced the actual result:
3 rejected lines, 2 superseded submissions, and 205 current applications.

**Change:** tests and `run_meta.json` now assert/record the measured counts; no
counts are hand-typed into the README as if they came from a script.

### 5. Age conflict was a test mistake (fail vs unclear)

I wrote a rule test expecting APP-45073's age check to be `unclear` because the
stated age (19) conflicts with DOB-derived age (15). The rule engine correctly
returned `fail` because the applicant is under 16 for ELEC and no guardian was
provided; the mismatch is still recorded in the detail.

**Change:** fixed the test to assert `fail` and to require the mismatch note in
the detail. This keeps the concrete safety failure visible while preserving the
conflict signal for reviewers.

### 6. Offline non-English detection missed ASCII Spanish

The first offline drafter flagged non-English text only when it contained
non-ASCII letters. The S30 sample is Spanish but entirely ASCII, so it slipped
through.

**Change:** added a small transparent hint list for obvious non-English cases
(e.g. "me encanta", "mi abuelo") while keeping the ASCII-letter heuristic.
This is a baseline only; the model drafter will be evaluated separately.

### 7. Local LLM calls timed out / produced unusable drafts

The first local-model smoke run (qwen2.5:1.5b-instruct-q4_K_M via Ollama on a
2-core CPU) hit the 120s client timeout and fell back to offline drafts for all
samples. A direct Ollama `/api/chat` call also showed the first request can be
slow while the model loads.

**Change:** increased the client timeout to 300s, kept per-application fallback
(so one slow/bad model call never fails the whole run), and recorded latency in
eval output. The local eval showed ~50s+ per draft on this machine, which is why
Gemini is used for the final full run.

### 8. Small local model over-tagged and returned imperfect JSON-shaped content

The 1.5B local model produced advisory drafts, but evaluation showed low
precision (micro F1 0.473, exact match 0.133 over 30 samples): it tended to
over-tag and occasionally include weak/odd evidence. This confirmed the need
for strict post-processing.

**Change:** kept normalization/validation in code: allowed-tag filtering,
needs_review forced on rule fail/unclear, evidence quotes accepted only when
they are exact substrings of the source fields, malformed model output falls
back to a safe offline draft. The measured local metrics were saved in
`output/eval_local.json`.

### 9. .env was not auto-loaded and PowerShell env loading added quotes

The pipeline originally read `LLM_*` only from `os.environ`; running
`python -m pipeline` did not load `.env` automatically. During debugging I also
loaded `.env` manually in PowerShell and accidentally preserved quote characters,
which made `run_meta.json` record a quoted model name. This would have made the
"set .env then run" flow unreliable.

**Change:** added `load_dotenv()` in CLI/eval/webapp entrypoints (safe no-op if
python-dotenv is unavailable), and documented `.env` usage in README. The final
run metadata should be checked after a Gemini run to confirm the intended model
host/name.
