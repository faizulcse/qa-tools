#!/usr/bin/env python3
"""qa_impact.py - what a branch changed, and which recorded cases exist.

    qa_impact.py [--base main] [--head HEAD] [--repo PATH] [--results ./qa-results] [--json]

Lists the commits and changed files between the merge base and HEAD, sorted by
kind (source, test, config, dependencies, docs), and the cases recorded in
qa-results/. A case is hinted at a file when words from the file path appear in
the case's title, id or URLs. Hints are a starting point only: read the diff
before deciding what to rerun. Read-only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

DOC_EXT = {".md", ".mdx", ".txt", ".rst", ".adoc"}
DEP_FILES = {"package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "requirements.txt",
             "poetry.lock", "pyproject.toml", "pom.xml", "build.gradle", "build.gradle.kts", "go.mod",
             "go.sum", "gemfile", "gemfile.lock", "composer.json", "composer.lock", "cargo.toml", "cargo.lock"}
CONF_EXT = {".yml", ".yaml", ".toml", ".ini", ".env", ".conf", ".properties", ".tf"}
# path words that say nothing about the feature
STOP = {"src", "app", "apps", "lib", "libs", "index", "main", "test", "tests", "spec", "specs", "page", "pages",
        "component", "components", "service", "services", "controller", "controllers", "util", "utils", "common",
        "shared", "core", "packages", "public", "assets", "styles", "server", "client", "module", "modules",
        "view", "views", "model", "models", "route", "routes", "handler", "handlers", "the", "and", "for", "with"}


def git(repo: str, *args: str) -> str:
    r = subprocess.run(["git", "-C", repo, "-c", "core.quotepath=off", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        sys.exit(f"ERROR: git {args[0]} failed: {r.stderr.strip()[:300]}")
    return r.stdout


def words(text: str) -> set[str]:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    out = set()
    for w in re.findall(r"[a-z]{3,}", text.lower()):
        w = w[:-1] if w.endswith("s") and len(w) > 4 and not w.endswith("ss") else w
        if w not in STOP and w + "s" not in STOP:
            out.add(w)
    return out


def kind_of(path: str) -> str:
    p = PurePosixPath(path)
    name = p.name.lower()
    if name in DEP_FILES:
        return "dependencies"
    if re.search(r"\.(spec|test)\.\w+$", name) or re.match(r"test_.*\.py$", name) \
            or {"tests", "test", "__tests__", "specs", "e2e"} & {x.lower() for x in p.parts[:-1]}:
        return "test"
    if p.suffix.lower() in DOC_EXT:
        return "docs"
    if p.suffix.lower() in CONF_EXT or name.startswith((".env", "dockerfile")) or ".github" in p.parts:
        return "config"
    return "source"


def changed_files(repo: str, rng: str) -> list[dict]:
    stats = {}
    raw = git(repo, "diff", "--numstat", "-z", "-M", rng).split("\0")
    i = 0
    while i < len(raw) and raw[i]:
        add, rem, path = raw[i].split("\t", 2)
        if not path:  # a rename: the old and new paths follow as separate fields
            path, i = raw[i + 2], i + 2
        stats[path] = (add, rem)
        i += 1
    status = {}
    raw = git(repo, "diff", "--name-status", "-z", "-M", rng).split("\0")
    i = 0
    while i < len(raw) and raw[i]:
        s = raw[i][0]
        step = 2 if s in "RC" else 1
        status[raw[i + step]] = s
        i += step + 1
    return [{"path": p, "status": status.get(p, "M"), "kind": kind_of(p),
             "added": int(a) if a.isdigit() else None, "removed": int(r) if r.isdigit() else None}
            for p, (a, r) in stats.items()]


def recorded_cases(root: Path) -> list[dict]:
    out = []
    for f in sorted(root.glob("*/result.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError) as e:
            print(f"warning: skipped {f}: {e}", file=sys.stderr)
            continue
        urls = {s.get("url") for s in r.get("steps", []) + r.get("checks", []) if s.get("url")}
        urls |= {x["request"]["url"] for x in r.get("exchanges", []) if x.get("request", {}).get("url")}
        out.append({"id": r.get("caseId", f.parent.name), "title": r.get("title", ""), "status": r.get("status"),
                    "priority": r.get("priority"), "covers": r.get("covers") or [],
                    "kind": "api" if "exchanges" in r else "ui",
                    "last_run": r.get("finishedAt") or r.get("startedAt"), "urls": sorted(urls)[:10]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--results", default="./qa-results")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    base = git(a.repo, "merge-base", a.base, a.head).strip()
    rng = f"{base}..{git(a.repo, 'rev-parse', a.head).strip()}"
    files = changed_files(a.repo, rng)
    commits = [c for c in git(a.repo, "log", "--format=%h %s", rng).splitlines() if c]
    cases = recorded_cases(Path(a.results))
    for f in files:
        fw = words(f["path"])
        f["case_hints"] = [] if f["kind"] in ("docs", "test") else \
            [c["id"] for c in cases if fw & words(" ".join([c["id"], c["title"], *c["urls"]]))]
    uncommitted = len([x for x in git(a.repo, "status", "--porcelain").splitlines() if x]) if a.head == "HEAD" else 0
    out = {"range": rng, "docs_only": bool(files) and all(f["kind"] == "docs" for f in files),
           "uncommitted_files": uncommitted, "commits": commits, "files": files, "cases": cases}
    if a.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    print(f"{len(commits)} commit(s), {len(files)} file(s) changed since {a.base} ({base[:9]})")
    if uncommitted:
        print(f"note: {uncommitted} uncommitted file(s) are not included")
    for kind in ("source", "config", "dependencies", "test", "docs"):
        rows = [f for f in files if f["kind"] == kind]
        if rows:
            print(f"\n{kind}")
        for f in rows:
            size = f"+{f['added']}/-{f['removed']}" if f["added"] is not None else "binary"
            hint = f"  <- maybe {', '.join(f['case_hints'])}" if f["case_hints"] else ""
            print(f"  {f['status']} {f['path']} ({size}){hint}")
    print(f"\n{len(cases)} recorded case(s) in {a.results}")
    for c in cases:
        print(f"  {c['id']} [{c['status']}] {c['title']}")
    if out["docs_only"]:
        print("\nOnly documentation changed: no regression run is needed.")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
