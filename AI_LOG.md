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
