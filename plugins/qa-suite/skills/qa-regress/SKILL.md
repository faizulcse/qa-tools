---
name: qa-regress
description: >
  This skill should be used when the user wants to know what a code change could
  break or wants old features rechecked - "what should I retest for this PR",
  "what does this branch affect", "impact analysis", "pick the regression
  tests", "run the regression", "did anything break since the last run",
  "compare with the previous run". Reads the git diff, picks recorded cases with
  a reason for each, shows changed areas that have no case, runs the approved
  list and compares it with the previous run. For retesting the feedback on one
  ticket use qa-changes instead.
metadata:
  version: "0.1.0"
---

# Regression: impact, selection, run, comparison

## 1. Find what changed

For a PR, check out its branch or fetch it first (`gh pr diff N` shows the diff
if the branch is not local). Then, with the **app's** repository:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_impact.py" --repo ../shop-web --base main --json
```

`--results` is the folder with recorded cases (default `./qa-results`). If the
app has separate frontend and backend repositories, run it for each.

`docs_only: true` means no regression run is needed; say so and stop.

**Then read the diff itself** for every `source`, `config` and `dependencies`
file. The script's `case_hints` only match words in file paths; they miss
shared code and they include false matches. For each change work out:

- what behaviour changed, in user terms;
- who uses it: search for imports and callers of the changed functions,
  components, endpoints, tables and feature flags;
- how risky it is: shared code, money, permissions, data migrations and
  dependency upgrades are high; an isolated text change is low.

Without access to the source, use the ticket and PR descriptions, and say the
selection is based on descriptions only.

## 2. Propose the list

Show this and **wait for the user's OK** before running anything:

| Order | Case | Why | Risk |
| --- | --- | --- | --- |
| 1 | TC-07 Expired code is rejected | `validateDiscount()` changed | High |

Followed by:

- **Changed, no case:** each affected area with no recorded case. Offer to write
  one with qa-analyze. This list is often worth more than the selection.
- **Left out:** one line on what is not being rerun, and why.

Every case needs a reason that points at a change. Always include the smoke
checks when `docs/smoke.md` exists.

## 3. Run it

Save the current results **before** running: a rerun overwrites them.

```bash
C="${CLAUDE_PLUGIN_ROOT}/scripts/qa_compare.py"
python3 "$C" save before-<build>
```

Then run the approved cases in order through **qa-test-ui** / **qa-test-api**,
from the steps in the test plan or the earlier `result.json`, under the same
case ids. For a project with Playwright specs, run the matching specs with
`--reporter=json` and compare the two JSON reports instead.

## 4. Compare

```bash
python3 "$C" diff before-<build> qa-results
```

Cases that were not selected keep their old result, so name the cases that were
actually rerun. `Not run this time` is never a pass.

For each **newly failing** case: run it again, then classify it as a product
defect, an intended change (update the case), a test problem or an environment
problem, as described in qa-test-ui. Only call it a regression when it
reproduces and used to pass.

## Report

Lead with the answer: "2 of 14 rerun cases newly fail; both are in checkout."
Then newly failing, still failing, fixed, not run, and the coverage gaps. Offer
**qa-bug** for confirmed defects.
