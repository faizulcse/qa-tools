---
name: qa-data
description: >
  This skill should be used when test data has to be made or cleaned - "give me
  test data", "generate 50 users", "what edge values should I try for this
  field", "make a 5 MB PDF to upload", "mask this export", "remove the personal
  data from this file", "clean up the test data". Generates invented records,
  edge values and upload files, and masks personal data. For tracking and
  restoring settings changed during a test use qa-ledger.
metadata:
  version: "0.1.0"
---

# Test data

Script: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_data.py"` (`$D`)

## Generate

```bash
$D gen --fields name,login=email,phone,price --count 50 --format csv --out data/users.csv
$D edges text --max 50
$D edges number --min 1 --max 99
$D file data/limit.pdf --size 5MB
```

- `--help` lists the fields. The same `--seed` gives the same data, so note it
  with the test results.
- Take limits from the requirement or the validation code. `edges` cannot know
  them. For each value, write down the **expected** result before testing.
- Emails use example.com and never arrive. For flows that need an inbox use a
  test inbox the team owns (see **qa-browser**).
- For card payments use the payment provider's published test cards.
- Data with relations (users with orders): generate each file, link them by
  `id`, and check that every link exists.

## Put it in the app

Prefer the app's own import or API over the database. Before creating anything in
a shared environment, tell the user what and how many, and wait for the OK. Mark
every record so it can be found again, for example the prefix `QA-<ticket>-`.
Log it with **qa-ledger** when qa-loop is installed; otherwise keep the created
ids in `data/created-<date>.json`.

## Mask

```bash
$D mask export.csv export.masked.csv --fields name,address,date_of_birth
```

Emails, phone numbers, card numbers and tokens are found by pattern. Names,
addresses and dates of birth are only masked through `--fields`. **Read the
result** and look for what was missed, especially in notes and comments. Masked
data still describes real people: keep it private, and prefer generated data
whenever it will do. Do not paste the unmasked file's contents into the chat.

## Clean up

1. List what will be deleted: the ids from the log, checked against the marker.
2. Show the list and the count, and **wait for the OK**.
3. Delete those records only, through the app or its API. Never delete by a
   broad search, and never delete records you did not create.
4. Check that they are gone, and report anything that could not be deleted.
