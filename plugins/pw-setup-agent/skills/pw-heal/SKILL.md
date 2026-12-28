---
name: pw-heal
description: >
  This skill should be used when existing Playwright tests fail and need
  diagnosing or repairing - "fix the failing tests", "why does this test keep
  failing", "heal the broken tests", "find the flaky tests", "the suite broke
  after the redesign", "is this a bug or a bad test". Sorts failures, decides
  whether the app or the test is wrong, repairs test code without weakening it,
  and proves the repair with repeated runs. To choose a locator for a new test
  use pw-locators; to check project structure use pw-check.
metadata:
  version: "0.1.0"
---

# Diagnose and repair failing tests

A failing test may be doing its job. The first question is always **who is
wrong: the app, the test or the environment?** Only then change anything.

## Never do these to get a pass

- delete, skip, `fixme` or `test.fail()` a test
- weaken, remove or soften an assertion, or change its expected value to
  whatever the app shows now
- add `waitForTimeout`, `force: true`, or raise timeouts or retries
- use `.first()` / `.nth()` to silence a strict mode violation
- update snapshots without a person looking at the difference
- change the application's code

If one of these is truly right (for example, the requirement changed), stop and
ask the user, showing the evidence.

## 1. Reproduce and sort

Note `git status` first, so your changes stay separate from the user's.

```bash
npx playwright test --reporter=json > run1.json
node "${CLAUDE_PLUGIN_ROOT}/scripts/triage.mjs" run1.json
```

Repeat only the failing files to find flaky ones:
`npx playwright test tests/cart --repeat-each=5 --retries=0 --reporter=json > run2.json`,
then pass both reports. If the tests write to a shared environment, ask before
repeating them.

Failures with the same signature usually share one cause. Start with the
largest group. If everything fails, look at the environment, sign-in
(**pw-login**) and `baseURL` before any single test.

## 2. Decide who is wrong

Look at the evidence for each group: the error, the trace or screenshot, and
the **live page** through playwright-cli, doing the same steps by hand.

| What you find | Verdict | Do |
| --- | --- | --- |
| By hand, the feature does not work or shows the wrong thing | **App bug** | Leave the test red. Report it (**qa-bug**) |
| It works, but the element was renamed, moved or restructured | **Test** | Repair the locator |
| It works, but the test checks too early or depends on another test | **Test** | Repair the wait, data or isolation |
| It works in a new way that someone intended | **Requirement changed** | Ask, then update the test |
| Service down, wrong URL, expired session, missing browser | **Environment** | Fix that and run again; no code change |
| You cannot tell | **Unclear** | Say so, with both explanations |

A renamed button can be a bug too. Check the ticket or the commit that changed it
(`git log -S "old text"` in the app's repository).

## 3. Repair

Make the smallest change, in the page object rather than the spec, so every test
that uses it is repaired:

- **Not found / several found:** take a snapshot, choose by role or label with
  **pw-locators**, and confirm that it matches exactly one element.
- **Too early:** wait for what the user waits for, with a web-first assertion or
  `waitForResponse` around the action.
- **Flaky by data or order:** create unique data in the test, remove shared
  state, and do not rely on another test having run.
- **Covered element:** find out what covers it. If a user could not click it
  either, that is an app bug.

## 4. Prove it

1. Run the repaired tests with `--repeat-each=5 --retries=0`: every run passes.
   For a flaky test use at least 10, and more if it failed rarely.
2. **Check that the test can still fail:** temporarily change the expected value,
   see it go red, then put it back.
3. Run the other tests that use the changed page object, then type check and lint.
4. Show `git diff`. It should contain only page objects, fixtures, waits or data.

After two failed attempts at the same test, stop and report what you learned.

## Report

| Test | Verdict | Cause | Change | Proof |
| --- | --- | --- | --- | --- |
| Cart › removes an item | Test | Button renamed "Remove item" | `cart.page.ts:14` | 5 of 5 pass |
| Checkout › expired code | **App bug** | Code is accepted | none, still red | trace.zip |

Put app bugs first. Do not commit unless the user asks.
