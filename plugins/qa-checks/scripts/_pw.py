"""Shared playwright-cli helpers for the qa-checks scripts."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def utf8_output() -> None:
    for s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        s.reconfigure(encoding="utf-8")


def pw_command() -> list[str]:
    """How to start playwright-cli. On Windows the npm launcher is a .cmd file, and
    cmd.exe cuts multi-line arguments and mangles quotes, so run its script with node."""
    exe = shutil.which("playwright-cli")
    if not exe:
        sys.exit("ERROR: playwright-cli is not on PATH (set it up with qa-agent's qa-setup first)")
    if exe.lower().endswith((".cmd", ".bat")):
        here = Path(exe).resolve().parent
        node = shutil.which("node")
        for script in (here / "node_modules/@playwright/cli/playwright-cli.js",  # global install
                       here.parent / "@playwright/cli/playwright-cli.js"):       # node_modules/.bin
            if node and script.is_file():
                return [node, str(script)]
    return [exe]


def pw(session: str, *args: str, cwd: str | None = None) -> str:
    r = subprocess.run([*pw_command(), f"-s={session}", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=cwd)
    text = (r.stdout or "") + (r.stderr or "")
    if "is not open" in text:
        raise RuntimeError(f"playwright-cli session '{session}' is not open "
                           f"(playwright-cli -s={session} open <url>)")
    m = re.search(r"^### Error\s*\n(.+?)(?:\n###|\Z)", text, re.S | re.M)
    if m or r.returncode != 0:
        raise RuntimeError((m.group(1) if m else text).strip()[:500])
    return text


def pw_eval(session: str, func: str, command: str = "eval"):
    """Run a function that returns JSON.stringify(...) and parse the result.
    command "eval" runs it in the page; "run-code" passes it the Playwright page."""
    text = pw(session, command, func)
    m = re.search(r"^### Result\s*\n(.+)$", text, re.M)
    if not m:
        raise RuntimeError("no result from playwright-cli: " + text[:300])
    val = json.loads(m.group(1))
    return json.loads(val) if isinstance(val, str) else val
