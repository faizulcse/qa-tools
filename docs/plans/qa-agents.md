# QA agents: Plan

Status: **built, not released.** All phases are done: qa-suite, qa-checks,
qa-perf and qa-mobile 0.1.0, `pw-heal` in pw-setup-agent 0.4.0, and the qa-agent
extensions in 0.9.0. Differences found while building:

- The scripts had a second Windows problem: npm's `.cmd` launcher cut multi-line
  JavaScript short, so qa-mark's `locate` and `redact` failed. Fixed with the
  encoding.
- Trigger phrases shared with `qa-test-ui` ("explore this feature") and
  `qa-report` ("prepare sign-off") were moved to the new skills.
- qa-mobile was tested against a mock Appium server only.

## Purpose

Cover 16 QA roles in qa-tools without duplicating skills that already exist.
Two skills that answer to the same request compete to be triggered, so a role
that is already covered gets extended where it lives, not copied.

## Coverage before this work

| # | Role | Today | Missing | Where it goes |
| --- | --- | --- | --- | --- |
| 1 | Requirement review | Covered: `qa-analyze` phases 1-2, ambiguity checklist | A review-only mode that stops before writing cases | extend `qa-analyze` |
| 2 | Test case | Covered: `qa-analyze` phases 4-7 | - | no change |
| 3 | Exploratory test | Partial: a short section in `qa-test-ui` | Charters, heuristics, session notes | new `qa-explore` |
| 4 | Smoke test | Missing | Saved critical paths, fast pass/fail | new `qa-smoke` |
| 5 | Regression test | Partial: blast radius in `qa-analyze` | Diff-based impact, selection, comparison with the last run | new `qa-regress` |
| 6 | UI / visual test | Partial: responsive recipes in `qa-test-ui` | Baselines, image comparison, Figma comparison | new `qa-visual` |
| 7 | API test | Mostly covered: `qa-test-api` | Request chaining guidance | extend `qa-test-api` |
| 8 | Automation | Covered for Playwright: `pw-setup-agent` | Cypress and Selenium | out of scope, see Decisions |
| 9 | Self-healing | Partial: `pw-locators` fixes one locator | Failure triage, flaky detection, repair and re-run | new `pw-heal` |
| 10 | Mobile test | Browser emulation only | Appium, gestures, permissions, offline | new `qa-mobile` |
| 11 | Performance test | One response-time check in the API harness | k6 scripts, thresholds, analysis | new `qa-perf` |
| 12 | Security test | Partial: `qa-perms`, authorization section in `qa-test-api` | OWASP checklist, headers, cookies, input handling | new `qa-security` |
| 13 | Accessibility test | Partial: checklist and snapshot reading | A WCAG-mapped pass: keyboard, contrast, zoom, labels | new `qa-a11y` |
| 14 | Test data | Partial: `qa-ledger` tracks changes | Generating data, edge values, masking | new `qa-data` |
| 15 | Bug report | Covered: `qa-bug`, `qa-jira` (including duplicates) | - | no change |
| 16 | Release | Partial: verdict in `qa-report` for one cycle | Readiness across many tickets, go/no-go | new `qa-release` |

Result: 3 roles need no new work in scope (2, 8, 15), 2 need a small extension
(1, 7) and 11 need a new skill.

## Plugin layout

| Plugin | Skills | Needs |
| --- | --- | --- |
| **qa-suite** (new) | `qa-smoke`, `qa-regress`, `qa-release` | qa-agent, git |
| **qa-checks** (new) | `qa-a11y`, `qa-explore`, `qa-visual`, `qa-security`, `qa-data` | qa-agent |
| **qa-perf** (new) | `qa-perf` | k6 |
| **qa-mobile** (new) | `qa-mobile` | Appium, plus an Android SDK or Xcode (macOS only) |
| **pw-setup-agent** (existing) | adds `pw-heal` | Node, Playwright |
| **qa-agent** (existing) | extends `qa-analyze`, `qa-test-api` | - |

qa-perf and qa-mobile are separate plugins because they need large outside
tools that most users won't have.

## Decisions

1. **Skills first, agents second.** The instructions live in a skill. A thin
   agent file (`agents/<name>.md`) that uses the skill is added only for long,
   noisy work that benefits from its own context: `qa-smoke`, `qa-regress`,
   `qa-explore`, `qa-a11y` and `pw-heal`. Anything that needs the user's
   approval (Jira, writing data) stays in the main conversation.
2. **Same evidence format.** Browser and API checks are recorded as
   `qa-results/<case>/result.json`, so `qa-report`, `qa-bug` and qa-annotate
   work on them without changes.
3. **`pw-heal` never hides a product bug.** It classifies each failure first
   (product, test, environment, flaky). It repairs locators and waits only, and
   never weakens an assertion, skips a test or raises a timeout to get a pass.
4. **`qa-security` is limited.** Only apps the user confirms they own or are
   authorized to test, never production by default, non-destructive checks
   only, and no brute force or denial of service.
5. **`qa-perf` asks before every load run** and shows the target, virtual users
   and duration. A shared environment needs explicit permission.
6. **`qa-data` creates synthetic data only.** Records it creates in an app are
   logged with qa-loop's `qa-ledger` when installed, so they can be cleaned up.
7. **`qa-release` recommends, people decide.** Untested areas are listed as
   untested, never counted as passing.
8. **Playwright only.** Cypress and Selenium would each need their own
   scaffolding, checks and templates. Revisit if a real project needs one.
9. **All scripts set `encoding="utf-8"`** on every file read and write.

## Build order

Each phase is released separately and tried on a real ticket before the next.

| Phase | Work | Why here |
| --- | --- | --- |
| 0 | Fix file encoding in the existing Python scripts | `qa_results.py render --out` crashes on Windows; new skills build on these scripts |
| 1 | qa-suite: `qa-smoke`, `qa-regress` | Used on every build; reuses recorded cases |
| 2 | `pw-heal` | Completes the Playwright workflow |
| 3 | qa-checks: `qa-a11y`, `qa-explore`, `qa-data` | Need only the running app |
| 4 | `qa-release`, and the `qa-analyze` / `qa-test-api` extensions | Release summary is better once smoke and regression results exist |
| 5 | `qa-visual`, `qa-security` | Need baselines, and agreed limits |
| 6 | qa-perf | Needs k6 and a safe environment |
| 7 | qa-mobile | Largest setup; needs a device or emulator |

## Phase 1 detail

### `qa-smoke`

- Says: "smoke test staging", "is the new build OK?"
- Reads `docs/smoke.md`: 5-10 critical paths, each with steps and one expected
  result. If it is missing, proposes a list and saves it after the user's OK.
- Runs each path through `qa-test-ui` or `qa-test-api`. A failure on a path
  others depend on (such as sign-in) stops the run and marks the rest Blocked.
- Output: one PASS / FAIL line, then a table of paths with evidence.

### `qa-regress`

- Says: "what should I retest for this PR?", "run the regression for this branch"
- `scripts/qa_impact.py` lists changed files and past cases from `qa-results/`
  as JSON. Claude reads the diff and maps changes to features and cases.
- Shows the ordered list with a reason for each case, and changed areas that
  have no case. Runs it only after the user agrees.
- `scripts/qa_compare.py OLD NEW` reports newly failing, fixed, still failing
  and not run.
- Without source access, it falls back to ticket text and says so.

## Testing

| Case | Expect |
| --- | --- |
| Smoke run where sign-in fails | Stops, the rest are Blocked, overall FAIL |
| No `docs/smoke.md` | Proposes paths, runs nothing before the OK |
| Diff touching a file with no matching case | Listed as a coverage gap |
| Diff with documentation changes only | Says no regression run is needed |
| Compare with a case missing from the new run | Reported as not run, not as passed |
| Every script on Windows with cp1252 | No encoding errors |
| Requests worded for existing skills | The existing skill still triggers |

## Open questions

- Is the app's source code or PR diff available when testing? `qa-regress`
  depends on it for good results.
- Which apps need mobile testing: native, or mobile web only? Mobile web does
  not need qa-mobile.
- Is there an environment where load and security checks are allowed?
