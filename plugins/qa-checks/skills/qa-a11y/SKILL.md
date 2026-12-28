---
name: qa-a11y
description: >
  This skill should be used when the user wants the accessibility of a page or
  flow tested - "check accessibility", "a11y audit", "is this WCAG compliant",
  "can this be used with a keyboard", "check the contrast", "check screen
  reader labels", "test at 400% zoom". Scans the open page for WCAG problems,
  walks it with the Tab key, checks reflow, and guides the checks that need a
  person. For general UI testing use qa-test-ui.
metadata:
  version: "0.1.0"
---

# Accessibility check

Script: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_a11y.py"` (`$A`), on the page
open in a playwright-cli session (`-s`, default `qa`).

Target: WCAG 2.2 level AA unless the user names another. **Never say a page
"is compliant" or "passes WCAG".** Automatic checks find only part of the
problems. Say what was checked and what was not.

## For each page and each important state

Test states, not just pages: the form with errors showing, the menu open, the
dialog open, the empty list. Bring the page to that state with qa-test-ui's
commands, then:

```bash
OUT=qa-results/a11y-checkout
$A scan     -s qa --out $OUT/scan.json
$A keyboard -s qa --out $OUT/keyboard.json
$A reflow   -s qa --shoot $OUT/320.png
```

- `fail` is a broken rule. Confirm it on the page before reporting it.
- `review` needs your judgement. Look at the element, then keep or drop it.
- `keyboard` only moves focus. Take a screenshot at any stop with "no style
  change on focus" and look for a focus ring.

## Checks the script cannot do

1. **Keyboard use:** complete the whole task with Tab, Shift+Tab, Enter, Space,
   arrows and Escape only. Opening a dialog moves focus into it, Tab stays in
   it, Escape closes it, and focus returns to the button that opened it.
2. **Names make sense:** read the page snapshot. "Button, button, link: click
   here" has names but no meaning. Alt text describes the image's purpose.
3. **Errors:** the message says what is wrong and how to fix it, is linked to its
   field, and is announced (`role=alert` or `aria-live`).
4. **Not by colour alone:** status, required fields, chart series, links in text.
5. **Motion and media:** `set-reduced-motion reduce` stops large animations;
   videos have correct captions.
6. **Contrast on images and gradients**, and of icons, borders and focus rings (3:1).

A real screen reader (NVDA, VoiceOver) has to be used by a person. List it as
not tested unless someone did it.

## Report

Record each state as a case with `qa_record.py` (see **qa-test-ui**); each
confirmed problem is a failed `check` with a screenshot. Group the same problem
across pages into one finding. For each: who is affected and how, the WCAG
criterion, the element, and the fix.

| Severity | When |
| --- | --- |
| S1-S2 | A keyboard or screen reader user cannot finish the task |
| S3 | It can be finished, with difficulty |
| S4 | A small annoyance |

End with **Not tested**.
