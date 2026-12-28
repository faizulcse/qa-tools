#!/usr/bin/env python3
"""PostToolUse hook: after a failed qa_record.py check with a screenshot,
tell Claude to mark that screenshot while the page is still open.

Fires on `qa_record.py check|step CASE ... --fail|--status fail ... --screenshot X`
when the command printed "[FAIL] check N: ...". It adds context only; it never
blocks anything. Set QA_ANNOTATE_AUTO=0 to turn it off.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys

# `python3 .../qa_record.py check ...` or `$R check ...` (qa-test-ui sets R=...qa_record.py)
CALL = re.compile(r"(?:qa_record\.py['\"]?|\$\{?\w+\}?)\s+(check|step)\b([^;&|\n]*)")
FAILED = re.compile(r"\[FAIL\]\s+(check|step)\s+(\d+):\s*(.*)")


def main() -> int:
    if os.environ.get("QA_ANNOTATE_AUTO", "1") == "0":
        return 0
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (data.get("tool_input") or {}).get("command") or ""
    command = re.sub(r"\\\r?\n", " ", command)  # join line continuations
    resp = data.get("tool_response")
    if isinstance(resp, dict):
        out = f"{resp.get('stdout') or ''}\n{resp.get('stderr') or ''}"
    else:
        out = str(resp or "")
    # qa_record.py prints "[FAIL] check 3: <label>" for a failed check
    failed = FAILED.findall(out)
    if not failed:
        return 0

    calls = []
    for m in CALL.finditer(command):
        rest = m.group(2)
        if not re.search(r"--fail\b|--status[= ]fail\b", rest) or "--screenshot" not in rest:
            continue
        try:
            args = shlex.split(rest)
        except ValueError:
            args = rest.split()
        case = args[0] if args else "CASE"
        shot = args[args.index("--screenshot") + 1] if "--screenshot" in args[:-1] else ""
        calls.append((case, shot))
    if not calls:
        return 0

    root = os.environ.get("CLAUDE_PLUGIN_ROOT", "<qa-annotate>")
    m = f'python3 "{root}/scripts/qa_mark.py"'
    lines = []
    for (kind, n, label), (case, shot) in zip(failed, calls):
        lines.append(f"- {case} {kind} {n} ({label.strip()[:80]}), screenshot {shot}")
    case, shot = calls[0]
    n = failed[0][1]
    msg = (
        "qa-annotate: a check failed with a screenshot, and the page is probably still open:\n"
        + "\n".join(lines)
        + "\nBefore the page changes, mark it with the qa-mark skill (exact boxes are only possible now):\n"
        f"  {m} from-record {case} --check {n}\n"
        f"  {m} locate -s <session> <ref of the failing element> --spec {shot} --label \"<short reason from the record>\"\n"
        f"  {m} redact -s <session> --spec {shot}\n"
        f"  {m} draw {shot}\n"
        "Use the ref from the snapshot taken for this step. Labels restate the recorded "
        "Expected/Actual only. Then Read the .marked.png to check it. If the page has "
        "already changed, skip locate and tell the user the screenshot can be marked "
        "later by eye (qa-mark-run)."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdin, sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
