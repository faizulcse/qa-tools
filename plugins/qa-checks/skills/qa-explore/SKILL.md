---
name: qa-explore
description: >
  This skill should be used when the user wants an app explored without a
  script to find unexpected bugs - "explore this feature", "do exploratory
  testing", "try to break the checkout", "bug hunt", "run a test charter",
  "poke around and tell me what's wrong". Runs a time-boxed session with a
  charter, varied heuristics, notes and screenshots. For running written test
  cases use qa-test-ui.
metadata:
  version: "0.1.0"
---

# Exploratory test session

Exploring is designing, running and learning at the same time. It has a goal and
a limit; it is not random clicking.

## 1. Charter

Write one and show it to the user before starting:

> Explore **discount codes at checkout** with **unusual codes and repeated
> actions** to discover **wrong totals**. Limit: 40 actions.

If the user names no area, propose three charters based on risk: recent changes,
earlier bugs, money, permissions. Agree on the environment, the account, and
whether data may be created. Never explore production. Stay out of areas that
send real emails, charge real cards or affect other people.

Copy `${CLAUDE_PLUGIN_ROOT}/templates/session-notes.md` to
`qa-results/<session-id>/notes.md` and fill it in **as you go**.

## 2. Explore

Drive the browser with qa-test-ui's commands. First use the feature normally
once, so you know what right looks like. Then change one thing at a time:

| Idea | Try |
| --- | --- |
| Input | empty, spaces, longest, too long, emoji, accents, 0, -1, pasted text (`qa_data.py edges`) |
| Order | skip a step, repeat it, do it backwards, go straight to the last URL |
| Interrupt | reload, Back, double-click, close the tab half way, expire the session |
| At the same time | two tabs, two users, edit something that was just deleted |
| Amount | none, one, exactly a page full, one more than a page |
| Network | `network-state-set offline` in the middle of saving, then online; `route` an error |
| Time | midnight, month end, another time zone |
| Consistency | the same fact in the list, the detail page, the email, the export, the API |
| Claims | what the help text, labels and ticket promise |

After each action look at the page, then `console` and `requests`. An error with
nothing visible on the page is still a finding. When something looks odd, stop
and follow it. Note other ideas for later instead of chasing all of them.

How to tell it is a problem: it differs from the requirement, from the rest of
the product, from an earlier version, from similar products, or from what a
reasonable user expects. Write down which one.

## 3. Evidence

At the moment something looks wrong, before touching anything else: snapshot,
screenshot, and the exact steps. Repeat it from a clean start to find the
shortest steps and how often it happens. Record the session as one case with
`qa_record.py`, with a failed `check` for each confirmed bug.

## 4. Debrief

- **Bugs**: confirmed, with evidence. Offer **qa-bug**; file nothing without OK.
- **Questions**: behaviour that may be intended.
- **Covered and not covered**: areas, and why you stopped.
- **Next charters**: at most three.
- **Data left behind** in the environment.

Finding nothing is a valid result. Say what was tried; do not inflate small
things into bugs.
