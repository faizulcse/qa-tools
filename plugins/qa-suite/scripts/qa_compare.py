#!/usr/bin/env python3
"""qa_compare.py - keep a summary of a run and compare it with a later one.

qa-results/ holds only the latest run of each case, so save a summary first.

    qa_compare.py save NAME [--from ./qa-results | --from report.json]
        -> .qa-suite/runs/NAME.json (from case folders or a Playwright JSON report)
    qa_compare.py diff OLD NEW [--json]
        OLD / NEW: a saved name, a qa-results folder or a Playwright JSON report.
        Exit 1 when something newly fails or was not run.
    qa_compare.py list

QA_SUITE_DIR (default ./.qa-suite) sets where saved runs live.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

RUNS = Path(os.environ.get("QA_SUITE_DIR", "./.qa-suite")) / "runs"
GOOD = {"PASS", "PASS_WITH_ERRORS", "FLAKY"}
BAD = {"FAIL", "ERROR"}


def from_playwright(data: dict) -> dict:
    out = {}
    names = {"expected": "PASS", "unexpected": "FAIL", "flaky": "FLAKY", "skipped": "SKIPPED"}

    def walk(suite, trail):
        for spec in suite.get("specs") or []:
            for t in spec.get("tests") or []:
                proj = t.get("projectName") or ""
                key = " > ".join([*trail, spec.get("title", "")]) + (f" [{proj}]" if proj else "")
                out[key] = {"title": spec.get("title", ""), "status": names.get(t.get("status"), "ERROR")}
        for s in suite.get("suites") or []:
            walk(s, [*trail, s.get("title", "")])

    for s in data.get("suites") or []:
        walk(s, [s.get("title", "")])
    return out


def from_folder(root: Path) -> dict:
    out = {}
    for f in sorted(root.glob("*/result.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        fail = r.get("failure") or {}
        out[r.get("caseId", f.parent.name)] = {
            "title": r.get("title", ""), "status": r.get("status", "ERROR"),
            "actual": fail.get("actual") or fail.get("error"), "at": r.get("finishedAt") or r.get("startedAt")}
    return out


def load_run(ref: str) -> dict:
    p = Path(ref)
    if p.is_dir():
        cases = from_folder(p)
    else:
        if not p.is_file():
            p = RUNS / f"{ref}.json"
        if not p.is_file():
            sys.exit(f"ERROR: no run '{ref}' (a saved name, a results folder or a Playwright JSON report)")
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        cases = data["cases"] if "cases" in data else from_playwright(data)
    if not cases:
        sys.exit(f"ERROR: no cases found in {ref}")
    return cases


def cmd_save(a) -> int:
    if not re.fullmatch(r"[\w.-]+", a.name):
        sys.exit("ERROR: use letters, digits, dot, dash or underscore in the run name")
    out = RUNS / f"{a.name}.json"
    if out.exists() and not a.force:
        sys.exit(f"ERROR: {out} exists (pick another name or use --force)")
    cases = load_run(a.src)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"name": a.name, "saved": dt.datetime.now().isoformat(timespec="seconds"),
                               "source": a.src, "cases": cases}, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"saved: {out} ({len(cases)} case(s))")
    return 0


def bucket(old: dict | None, new: dict | None) -> str:
    if new and old and new["status"] == old["status"] == "SKIPPED":
        return "skipped"
    if new is None or new["status"] in ("BLOCKED", "SKIPPED"):
        return "not_run"
    if new["status"] in BAD:
        if old is None:
            return "new_case_failing"
        return "still_failing" if old["status"] in BAD else "newly_failing"
    if old is None:
        return "new_case_passing"
    return "fixed" if old["status"] in BAD else "still_passing"


HEAD = [("newly_failing", "Newly failing"), ("new_case_failing", "Failing, no earlier result"),
        ("still_failing", "Still failing"), ("not_run", "Not run this time"), ("fixed", "Fixed"),
        ("new_case_passing", "Passing, no earlier result"), ("still_passing", "Still passing"),
        ("skipped", "Skipped in both")]


def cmd_diff(a) -> int:
    old, new = load_run(a.old), load_run(a.new)
    groups: dict[str, list[dict]] = {k: [] for k, _ in HEAD}
    for cid in sorted(set(old) | set(new)):
        o, n = old.get(cid), new.get(cid)
        groups[bucket(o, n)].append({"id": cid, "title": (n or o)["title"], "old": (o or {}).get("status"),
                                     "new": (n or {}).get("status"), "actual": (n or {}).get("actual")})
    if a.json:
        print(json.dumps(groups, indent=2, ensure_ascii=False))
    else:
        print(" · ".join(f"{label}: {len(groups[k])}" for k, label in HEAD if groups[k]))
        for k, label in HEAD:
            if not groups[k] or k in ("still_passing", "skipped"):
                continue
            print(f"\n{label}")
            for r in groups[k]:
                extra = f" - {str(r['actual'])[:140]}" if r["actual"] and r["new"] in BAD else ""
                title = "" if r["title"] and r["id"].find(r["title"]) >= 0 else f" {r['title']}"
                print(f"  {r['id']}{title} ({r['old'] or 'none'} -> {r['new'] or 'none'}){extra}")
    return 1 if groups["newly_failing"] or groups["new_case_failing"] or groups["not_run"] else 0


def cmd_list(_a) -> int:
    files = sorted(RUNS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        bad = sum(1 for c in d["cases"].values() if c["status"] in BAD)
        print(f"{d['name']}  {d['saved']}  {len(d['cases'])} case(s), {bad} failing")
    if not files:
        print(f"no saved runs in {RUNS}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("save")
    s.add_argument("name")
    s.add_argument("--from", dest="src", default=os.environ.get("QA_OUT_DIR", "./qa-results"))
    s.add_argument("--force", action="store_true")
    s.set_defaults(fn=cmd_save)
    d = sub.add_parser("diff")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--json", action="store_true")
    d.set_defaults(fn=cmd_diff)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
