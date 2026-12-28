---
name: qa-smoke
description: >
  This skill should be used when the user wants a quick check that a new build
  or deployment basically works - "smoke test staging", "is the new build OK",
  "sanity check the deploy", "can we start testing this build", "check the
  critical paths", "set up smoke tests". Runs a short saved list of critical
  paths and gives one PASS or FAIL answer. For a full test plan use qa-analyze
  and qa-test-ui; for choosing what to rerun after a change use qa-regress.
metadata:
  version: "0.1.0"
---

# Smoke test a build

Answers one question fast: **is this build worth testing?** It is not a
regression run. Do not add checks while running it.

## 1. Get the list

Read `docs/smoke.md`. If it does not exist:

1. Propose 5-10 critical paths from what is known: `test-plan.md`, P1 cases in
   `qa-results/`, the app's main navigation. Typical: the app loads, sign-in,
   the main list, creating the main record, the payment or submit step, sign-out,
   API health.
2. Show the list and **wait for the user's OK**, then save it using
   `${CLAUDE_PLUGIN_ROOT}/templates/smoke.md`.

Each check has one observable expected result. If a check creates data in a
shared environment, get permission before the first run. Never run it against
production unless the user says so, and then read-only checks only.

## 2. Run it

Note the build or commit under test. Then run each check in order with
qa-agent's **qa-test-ui** (or **qa-test-api** for `api` rows), recorded with
`qa_record.py` under its `SMOKE-nn` id, priority `P1`:

- One screenshot and one page snapshot per check are enough.
- A failed check: run it once more. If it passes the second time, record it as
  passed and report it as unstable.
- When a check fails, everything that `Needs` it is finished with
  `--blocked "SMOKE-02 failed"`. Carry on with checks that do not depend on it.
- If the environment itself is down, stop and say so. That is Blocked, not Fail.

## 3. Answer

Overall is **PASS** only when every check passed. Lead with that line:

```
SMOKE FAIL - build 1.42.0 on staging, 5 of 8 passed, 1 failed, 2 blocked (6 min)

| Check | Result | What was seen |
| SMOKE-02 Sign in | FAIL | "Something went wrong" after Submit; POST /login returned 502 |
```

List failures first, then blocked checks, then the passes on one line. Save the
run so qa-regress and qa-release can use it. Export the smoke cases only: if
`qa-results/` also holds other cases, run the smoke checks with
`QA_OUT_DIR=qa-results-smoke` from the start.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_compare.py" save smoke-<build> --from qa-results-smoke
```

On FAIL, recommend holding the build and offer **qa-bug** for each product
defect. Do not file anything without the user's OK.
