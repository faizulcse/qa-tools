#!/usr/bin/env python3
"""qa_release.py - collect recorded results into release-readiness facts.

    qa_release.py [--keys PROJ-1,PROJ-2] [--docs ./docs] [--results ./qa-results]
                  [--smoke RUN] [--out FILE] [--json]

Reads the qa-loop results files (docs/KEY/results-<date>.json) and recorded cases
(qa-results/*/result.json), and suggests GO, GO WITH CONDITIONS or NO-GO:

    NO-GO       an open S1/S2 issue, a failed acceptance criterion, a failed smoke or
                P1 case, or an S1/S2 fix that failed its retest
    CONDITIONS  open S3/S4 or unrated issues, partial or untested criteria, blocked
                or failed lower-priority cases, a ticket with no result, no smoke run
    GO          none of the above

--keys is the release scope: a key without results is listed as "no QA result".
--smoke is a run saved with qa_compare.py. The suggestion only knows what was
recorded; people make the decision. Read-only apart from --out.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

RUNS = Path(os.environ.get("QA_SUITE_DIR", "./.qa-suite")) / "runs"
OK = {"PASS", "PASS_WITH_ERRORS"}


def ticket(key: str, folder: Path) -> dict:
    runs = []
    for f in folder.glob("results-*.json"):
        r = json.loads(f.read_text(encoding="utf-8-sig"))
        runs.append((str(r.get("date", "")), f.stat().st_mtime, f, r))
    runs.sort(key=lambda x: x[:2])
    t = {"key": key, "title": "", "date": None, "block": [], "cond": [], "acs": 0, "passed": 0, "files": []}
    if not runs:
        t["cond"].append("no QA result")
        return t
    t["title"], t["date"] = runs[-1][3].get("title", ""), runs[-1][3].get("date")
    t["files"] = [str(x[2]) for x in runs]
    acs, issues, retests, unmatched = {}, [], {}, 0
    for _, _, _, r in runs:
        items = r.get("items") or []
        acs.update({i.get("id"): i for i in items if i.get("type") == "ac"})
        checked = {str(i.get("title", "")).strip().lower(): i for i in items if i.get("type") == "retest"}
        found = [i for i in items if i.get("type") == "issue"]
        if checked or r.get("kind") == "retest":
            left = []  # a retest settles the issues it names (matched by title); the rest stay open
            for i in issues:
                hit = checked.get(str(i.get("title", "")).strip().lower())
                if hit is None:
                    left.append(i)
                else:
                    hit.setdefault("severity", i.get("severity"))
            for k, i in checked.items():
                i.setdefault("severity", (retests.get(k) or {}).get("severity"))
            retests.update(checked)
            unmatched = len(left)
            issues = left + found
        else:  # a full test pass replaces what came before
            issues, retests, unmatched = found, {}, 0
    if unmatched:
        t["cond"].append(f"{unmatched} earlier issue(s) not named in the retest (compare the titles by hand)")
    for i in issues:
        sev = i.get("severity") or "unrated"
        t["block" if sev in ("S1", "S2") else "cond"].append(f"open {sev} issue: {i.get('title')}")
    for i in retests.values():
        if i.get("status") in ("not_fixed", "partly"):
            sev = i.get("severity") or "unrated"
            t["block" if sev in ("S1", "S2") else "cond"].append(
                f"{'not fixed' if i['status'] == 'not_fixed' else 'partly fixed'} ({sev}): {i.get('title')}")
    t["acs"] = len(acs)
    for i in acs.values():
        s, name = i.get("status"), f"{i.get('id')}: {i.get('title')}"
        if s in ("pass", "expected"):
            t["passed"] += 1
        elif s == "fail" and not retests:
            t["block"].append(f"failed {name}")
        elif s == "fail":
            t["cond"].append(f"failed before the retest, not re-recorded: {name}")
        else:
            t["cond"].append(f"{str(s).replace('_', ' ')} {name}")
    for _, _, _, r in runs[-1:]:
        t["cond"] += [f"not tested: {x}" for x in r.get("not_tested") or []]
    return t


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keys", help="comma-separated tickets in the release (default: every ticket with results)")
    ap.add_argument("--docs", default=os.environ.get("QA_DOCS_DIR", "./docs"))
    ap.add_argument("--results", default=os.environ.get("QA_OUT_DIR", "./qa-results"))
    ap.add_argument("--smoke", help="saved smoke run (qa_compare.py save)")
    ap.add_argument("--out", help="also write the Markdown to this file")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    docs = Path(a.docs)
    keys = [k.strip() for k in a.keys.split(",") if k.strip()] if a.keys else \
        sorted({f.parent.name for f in docs.glob("*/results-*.json")})
    tickets = [ticket(k, docs / k) for k in keys]
    block = [f"{t['key']}: {x}" for t in tickets for x in t["block"]]
    cond = [f"{t['key']}: {x}" for t in tickets for x in t["cond"]]

    cases = {}
    for f in sorted(Path(a.results).glob("*/result.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        cid, st = r.get("caseId", f.parent.name), r.get("status")
        cases[cid] = st
        if st not in OK:
            # an API case has no priority: treat an unknown priority as a condition, not a blocker
            (block if st in ("FAIL", "ERROR") and r.get("priority") in ("P0", "P1") else cond).append(
                f"case {cid} is {st} ({r.get('priority') or 'no priority'}): {r.get('title')}")
        elif st == "PASS_WITH_ERRORS":
            cond.append(f"case {cid} passed with JavaScript errors: {r.get('title')}")

    smoke = None
    if a.smoke:
        p = RUNS / f"{a.smoke}.json"
        if not p.is_file():
            sys.exit(f"ERROR: no saved run '{a.smoke}' in {RUNS}")
        d = json.loads(p.read_text(encoding="utf-8"))
        bad = [c for c, v in d["cases"].items() if v["status"] not in OK]
        smoke = {"name": a.smoke, "saved": d["saved"], "total": len(d["cases"]), "not_passed": bad}
        block += [f"smoke: {c} is {d['cases'][c]['status']}" for c in bad]
    else:
        cond.append("no smoke run given")

    if not tickets and not cases:
        sys.exit("ERROR: nothing recorded: no docs/KEY/results-*.json and no qa-results cases")
    verdict = "NO-GO" if block else "GO WITH CONDITIONS" if cond else "GO"
    if a.json:
        print(json.dumps({"suggestion": verdict, "blockers": block, "conditions": cond, "tickets": tickets,
                          "cases": cases, "smoke": smoke}, indent=2, ensure_ascii=False))
        return 0
    out = [f"## Suggestion: {verdict}", ""]
    for title, rows in (("Blockers", block), ("Conditions and gaps", cond)):
        if rows:
            out += [f"### {title}", *[f"- {x}" for x in rows], ""]
    if tickets:
        out += ["### Tickets", "| Ticket | Title | Last QA | Criteria passed | Blockers | Conditions |", "|---|---|---|---|---|---|"]
        out += [f"| {t['key']} | {t['title'] or '-'} | {t['date'] or 'none'} | {t['passed']} of {t['acs']} | "
                f"{len(t['block'])} | {len(t['cond'])} |" for t in tickets] + [""]
    if cases:
        out += [f"Recorded cases: {sum(1 for s in cases.values() if s in OK)} of {len(cases)} passed."]
    if smoke:
        out += [f"Smoke run {smoke['name']} ({smoke['saved']}): "
                f"{smoke['total'] - len(smoke['not_passed'])} of {smoke['total']} passed."]
    text = "\n".join(out).rstrip() + "\n"
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
