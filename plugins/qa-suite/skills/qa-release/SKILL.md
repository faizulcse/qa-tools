---
name: qa-release
description: >
  This skill should be used when the user needs a release decision across
  several tickets - "are we ready to release", "go or no-go", "release
  readiness", "summarize QA for release 2.4", "what's blocking the release",
  "release sign-off summary". Combines recorded results, open issues, smoke and
  regression runs into a GO, GO WITH CONDITIONS or NO-GO recommendation. For a
  report on one ticket or test cycle use qa-report or qa-results.
metadata:
  version: "0.1.0"
---

# Release readiness

QA recommends, people decide. The recommendation is only as good as what was
recorded, so gaps are shown as clearly as failures.

## 1. Fix the scope

Get the list of tickets in the release: from the user, a Jira fix version or
sprint (**qa-jira**, **qa-sprint**), or the commits since the last release tag.
Never leave the scope as "whatever has results": tickets nobody tested would
disappear from the summary.

## 2. Collect the facts

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_release.py" \
  --keys PROJ-12,PROJ-15 --smoke smoke-<build>
```

It reads `docs/KEY/results-*.json` (qa-loop), `qa-results/` (qa-agent) and the
saved smoke run, and applies fixed rules (`--help` lists them).

Then check what the script cannot know:

- Open S1/S2 bugs in Jira for this version that did not come from these runs.
- Whether the results are for **this build**. An older result is a gap.
- Decisions on record (`qa_decisions.py`): accepted risks are named as accepted,
  not hidden.
- Migrations, feature flags, rollback plan, and monitoring after the release.
  Ask if unknown.

You may make the suggestion stricter with a reason. Never make it softer: if a
blocker is acceptable, the user says so and the summary records who accepted it.

## 3. Write the summary

Save `docs/release-<version>.md`, written for people who will read only the top:

1. **Recommendation** and one sentence saying why.
2. **Blockers**: ticket, impact on users, what would clear it.
3. **Accepted risks and conditions**, with the name of who accepted each.
4. **Not tested**, and what could go wrong there.
5. Ticket table, smoke and regression results, build and environment.
6. After release: what to watch, and how to roll back.

Do not write "everything works". Write what was tested and what was not. Never
post the summary to Jira or a channel without the user's OK.
