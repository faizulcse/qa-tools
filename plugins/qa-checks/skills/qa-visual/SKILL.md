---
name: qa-visual
description: >
  This skill should be used when the user wants the look of a page checked -
  "did the UI change since last release", "compare screenshots", "visual
  regression", "compare staging and production", "does this match the Figma
  design", "check the responsive layout", "check it on mobile width". Compares
  screenshots with an approved baseline or another environment, checks layouts
  at several widths, and compares a page with its Figma frame. To mark a known
  failure on a screenshot use qa-mark instead.
metadata:
  version: "0.1.0"
---

# Visual check

Script: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_visual.py"` (`$V`)

## Make screenshots comparable

Most false differences come from how the shot was taken. Every time:

- same browser, operating system, window size and zoom (`resize 1440 900`);
- same account and data;
- wait until fonts, images and loading states are finished;
- `set-reduced-motion reduce`, and no focused field with a blinking cursor;
- pass `--ignore X,Y,W,H` for dates, avatars, ads and charts. Ignored areas are
  not tested, so mention them.

## A. Against a baseline

```bash
playwright-cli -s=qa screenshot --full-page --filename=qa-results/visual/checkout-1440.png
$V compare checkout-1440 qa-results/visual/checkout-1440.png
```

- **No baseline:** Read the screenshot, show it to the user, and run `approve`
  only after they agree it is right. A baseline of a broken page hides the bug.
- **DIFFERENT:** Read the `.diff.png` (red pixels, blue boxes) and both
  screenshots. Say what changed in words. Then decide: defect, intended change
  (the user approves it, then `approve` again) or noise.
- Do not raise `--max-diff` to make a difference go away. Find its cause.

## B. Two environments

Take the same page in both with the settings above, then
`$V images production.png staging.png`.

## C. Responsive

`$V widths -s qa --out qa-results/widths-checkout` checks 320, 768, 1024 and
1440 px. **Read every screenshot**: the script only finds sideways overflow. Look
for overlap, cut-off text, hidden controls, menus that do not open, and very
small tap targets. This is a narrow window, not a real phone.

## D. Against Figma

Needs the Figma connector and a link to the frame. Load the connector's own
skill first when it asks for it. Get the frame's screenshot and values, then set
the browser to the frame's width and compare **by eye and by value**: text, font
size and weight, colours, spacing, corner radius, icons, and states. Read the
page's values with `eval "el => getComputedStyle(el).fontSize" e12`.

Do not use a pixel comparison with Figma: text is drawn differently, so
everything looks changed. Without the connector, ask for an exported PNG.

| Element | Design | Page | Verdict |
| --- | --- | --- | --- |
| Pay button height | 48 px | 40 px | Differs |

## Report

List the differences that matter to a user first. Record failures with
`qa_record.py` and attach the diff picture. Say which pages, widths and states
were checked and which were not.
