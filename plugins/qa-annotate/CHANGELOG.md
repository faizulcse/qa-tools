# Changelog

## 0.2.1

- **playwright-cli works on Windows.** It is started through Node instead of its
  `.cmd` file, which cut multi-line JavaScript short, so `locate`
  and `redact` failed.
- The reminder hook also fires for commands run through the PowerShell tool.
- **Works on Windows with any language.** Files, output and `playwright-cli`
  results are read and written as UTF-8. Before, characters such as ✅ or é could
  stop a script with `UnicodeEncodeError` on Windows.

## 0.2.0

- **Marks failures without being asked.** A `PostToolUse` hook
  (`hooks/remind_mark.py`) fires after a failed `qa_record.py check` (or
  `step`) with a screenshot, including the `$R check …` form qa-test-ui uses,
  and tells Claude to mark it with qa-mark while the page is still open. It
  only adds context. `QA_ANNOTATE_AUTO=0` turns it off.
- **Numbered labels read "1. reason".** The number in a box or arrow label
  is followed by a dot (it showed as "1 reason"); an arrow without a label
  shows "1.".
- **No blank space under short screenshots.** `draw` opened the drawing
  window 600 px tall, so a marked copy of a screenshot shorter than that had
  white space below the footer; the image now ends at the footer.
- **Number badges stay on top of arrows** when an arrow crosses a box's
  corner.

## 0.1.0

- First release.
- **`qa_mark.py`**: `from-record`, `from-results` and `new` create a marks
  spec with an Expected / Actual banner; `locate` gets an element's exact box
  from the open playwright-cli page (`--scroll --shoot` for a fresh matching
  screenshot); `redact` adds blur boxes over emails, JWTs, UUIDs, long IDs,
  key-like strings and filled password fields; `add`, `show` and `remove`
  edit marks by hand (`--approx` draws them dashed); `draw` renders the
  marked copy; `batch` and `check` cover a whole case folder, `qa-results/`,
  a ticket folder or a results file.
- Drawing uses a page served from a temporary `127.0.0.1` server and
  screenshotted by playwright-cli (which blocks `file://`), so no image
  library is needed. CSS positions are scaled to the image, so `--hires` and
  full-page screenshots line up.
- Skills: `qa-mark` (one screenshot) and `qa-mark-run` (every failure in a
  run or ticket).
