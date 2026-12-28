#!/usr/bin/env python3
"""qa_perf.py - page speed, and load tests with k6.

    page [-s qa] [--runs 3] [--out FILE]
        speed of the page open in playwright-cli (reloads it each run)
    new FILE --url BASE [--path health ...] [--profile smoke] [--vus N] [--duration 5m]
             [--p95 500] [--errors 0.01]
        a k6 script. Profiles: smoke (1 user), load, stress, spike, soak
    plan FILE [--url BASE]           what the run will do; sends no traffic
    run FILE --yes [--url BASE] [--env NAME ...] [--out FILE]
        run it. --yes means the owner of that environment agreed to this load
    report RESULT                    verdict per limit, slowest groups
    compare OLD NEW [--slower 10]    exit 1 when p95 is more than N% slower or errors rose

The script reads your environment through __ENV. --env NAME stops the run when that
variable is not set; values are never printed. Exit codes: 0 within limits, 1 over a limit, 2 could not run.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import urllib.parse
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "load-test.js"


def die(msg: str) -> None:
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(2)


# --------------------------------------------------------------------------- #
# page

def pw_command() -> list[str]:
    """How to start playwright-cli. On Windows the npm launcher is a .cmd file, and
    cmd.exe cuts multi-line arguments and mangles quotes, so run its script with node."""
    exe = shutil.which("playwright-cli")
    if not exe:
        die("playwright-cli is not on PATH (set it up with qa-agent's qa-setup first)")
    if exe.lower().endswith((".cmd", ".bat")):
        here = Path(exe).resolve().parent
        node = shutil.which("node")
        for script in (here / "node_modules/@playwright/cli/playwright-cli.js",  # global install
                       here.parent / "@playwright/cli/playwright-cli.js"):       # node_modules/.bin
            if node and script.is_file():
                return [node, str(script)]
    return [exe]


PAGE_JS = """async page => { const runs = [];
  for (let i = 0; i < %d; i++) {
    await page.reload({waitUntil: 'load'}); await page.waitForTimeout(1500);
    runs.push(await page.evaluate(async () => {
      const seen = type => new Promise(ok => { let all = []; try { const o = new PerformanceObserver(l => { all.push(...l.getEntries()); });
        o.observe({type, buffered: true}); setTimeout(() => { o.disconnect(); ok(all); }, 200); } catch { ok([]); } });
      const n = performance.getEntriesByType('navigation')[0], res = performance.getEntriesByType('resource');
      const [lcp, cls, long] = await Promise.all([seen('largest-contentful-paint'), seen('layout-shift'), seen('longtask')]);
      const fcp = performance.getEntriesByName('first-contentful-paint')[0];
      let shift = 0, win = 0, first = 0, last = 0;   // CLS: the worst burst of layout shifts
      for (const s of cls) { if (s.hadRecentInput) continue;
        if (win && s.startTime - last < 1000 && s.startTime - first < 5000) win += s.value; else { win = s.value; first = s.startTime; }
        last = s.startTime; shift = Math.max(shift, win); }
      return {ttfb: n.responseStart, fcp: fcp ? fcp.startTime : null, lcp: lcp.length ? lcp[lcp.length - 1].startTime : null, cls: shift,
        load: n.loadEventEnd, blocking: long.reduce((t, l) => t + Math.max(0, l.duration - 50), 0),
        requests: res.length + 1, bytes: res.reduce((t, r) => t + r.transferSize, n.transferSize),
        slow: res.sort((a, b) => b.duration - a.duration).slice(0, 5).map(r => ({url: r.name.split('?')[0], ms: Math.round(r.duration), bytes: r.transferSize}))}; })); }
  return JSON.stringify({url: page.url().split('?')[0], runs}); }"""

# Google's Core Web Vitals limits: good, poor
VITALS = {"lcp": (2500, 4000), "cls": (0.1, 0.25), "fcp": (1800, 3000), "ttfb": (800, 1800)}


def cmd_page(a) -> int:
    r = subprocess.run([*pw_command(), f"-s={a.session}", "run-code", PAGE_JS % max(1, min(a.runs, 10))],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    text = r.stdout + r.stderr
    m = re.search(r"^### Result\s*\n(.+)$", text, re.M)
    if not m:
        die(f"could not measure the page: {text.strip()[:300]}")
    data = json.loads(json.loads(m.group(1)))
    runs = data["runs"]
    med = {k: statistics.median([x[k] for x in runs if x[k] is not None]) if any(x[k] is not None for x in runs) else None
           for k in ("ttfb", "fcp", "lcp", "cls", "load", "blocking", "requests", "bytes")}
    print(f"{data['url']} - median of {len(runs)} reload(s)")
    bad = False
    for k, label in (("lcp", "Largest content shown (LCP)"), ("cls", "Layout shift (CLS)"), ("fcp", "First content (FCP)"),
                     ("ttfb", "First byte (TTFB)"), ("load", "Load finished"), ("blocking", "Main thread blocked")):
        v = med[k]
        if v is None:
            print(f"  {label}: not reported by the browser")
            continue
        word = ""
        if k in VITALS:
            good, poor = VITALS[k]
            word = " - good" if v <= good else " - poor" if v > poor else " - needs improvement"
            bad = bad or (k in ("lcp", "cls") and v > good)
        spread = [x[k] for x in runs if x[k] is not None]
        fmt = (lambda n: f"{n:.3f}") if k == "cls" else (lambda n: f"{n:.0f} ms")
        print(f"  {label}: {fmt(v)}{word} (from {fmt(min(spread))} to {fmt(max(spread))})")
    print(f"  Requests: {med['requests']:.0f}, transferred: {med['bytes'] / 1024:.0f} KB (other sites may hide their sizes)")
    print("  Slowest requests in the last run:")
    for s in runs[-1]["slow"]:
        print(f"    {s['ms']} ms  {s['bytes'] / 1024:.0f} KB  {s['url'][:110]}")
    print("This is one computer on one network, not what real users see.")
    if a.out:
        save(Path(a.out), {"kind": "page", "url": data["url"], "median": med, "runs": runs})
    return 1 if bad else 0


# --------------------------------------------------------------------------- #
# k6

def save(p: Path, data: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"saved: {p}")


def scenario(profile: str, vus: int | None, duration: str | None) -> dict:
    if profile == "smoke":
        return {"executor": "constant-vus", "vus": vus or 1, "duration": duration or "30s"}
    v = vus or {"load": 10, "stress": 50, "spike": 50, "soak": 10}[profile]
    d = duration or {"load": "5m", "stress": "3m", "spike": "1m", "soak": "1h"}[profile]
    stages = {"load": [("1m", v), (d, v), ("30s", 0)],
              "stress": [("1m", max(1, v // 4)), (d, max(1, v // 2)), (d, v), ("1m", 0)],
              "spike": [("30s", max(1, v // 10)), ("10s", v), (d, v), ("10s", max(1, v // 10)), ("1m", 0)],
              "soak": [("2m", v), (d, v), ("1m", 0)]}[profile]
    return {"executor": "ramping-vus", "startVUs": 0, "gracefulRampDown": "30s",
            "stages": [{"duration": x, "target": y} for x, y in stages]}


def cmd_new(a) -> int:
    out = Path(a.file)
    if out.exists() and not a.force:
        die(f"{out} exists (use --force to replace it)")
    url = a.url.rstrip("/")
    if not re.match(r"https?://[^\s'\"\\]+$", url):
        die("--url must start with http:// or https://")
    if a.duration and not re.fullmatch(r"(\d+h)?(\d+m)?(\d+s)?", a.duration):
        die("--duration looks like 30s, 5m or 1h30m")
    steps = []
    for p in a.path or ["/"]:
        if re.match(r"[A-Za-z]:[\\/]", p):
            die(f"Git Bash changed the path to {p}: write it without the leading slash, e.g. --path health")
        p = "/" + p.lstrip("/")
        q = json.dumps(p)
        steps.append(f"  group({q}, () => {{\n    const res = http.get(`${{BASE}}` + {q}, params);\n"
                     f"    check(res, {{ 'status is 200': (r) => r.status === 200 }});\n  }});")
    text = TEMPLATE.read_text(encoding="utf-8")
    for k, v in {"__BASE_URL__": url, "__PROFILE__": a.profile, "__P95__": str(a.p95), "__ERRORS__": str(a.errors),
                 "__SCENARIO__": json.dumps(scenario(a.profile, a.vus, a.duration)), "__STEPS__": "\n".join(steps)}.items():
        text = text.replace(k, v)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out} ({a.profile})")
    return 0


def k6() -> str:
    exe = shutil.which("k6")
    if not exe:
        die("k6 is not installed (https://grafana.com/docs/k6/latest/set-up/install-k6/)")
    return exe


def seconds(s: str) -> float:
    unit = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
    return sum(float(n) * unit[u] for n, u in re.findall(r"([\d.]+)(ms|s|m|h)", s or ""))


def plan(file: str, url: str | None) -> dict:
    env = [f"-eBASE_URL={url}"] if url else []
    r = subprocess.run([k6(), "inspect", "--execution-requirements", *env, file], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        die(f"k6 cannot read {file}: {(r.stderr or r.stdout).strip()[-400:]}")
    d = json.loads(r.stdout)
    src = Path(file).read_text(encoding="utf-8")
    m = re.search(r"BASE_URL\s*\|\|\s*['\"]([^'\"]+)", src)
    target = (url or (m.group(1) if m else "") or "unknown").rstrip("/")
    others = sorted({h for h in re.findall(r"https?://([^/'\"`\s$]+)", src)} 
                    - {urllib.parse.urlparse(x).netloc for x in (target, m.group(1) if m else "")})
    return {"target": target, "users": d.get("maxVUs"), "seconds": seconds(str(d.get("totalDuration", ""))),
            "scenarios": ", ".join((d.get("scenarios") or {}).keys()), "others": others,
            "thresholds": {k: v if isinstance(v, list) else [v] for k, v in (d.get("thresholds") or {}).items()}}


def show_plan(p: dict) -> None:
    print(f"target:   {p['target']}\nprofile:  {p['scenarios']}\nusers:    up to {p['users']} at once")
    print(f"duration: up to {p['seconds'] / 60:.1f} min")
    if p["others"]:
        print(f"also contacts: {', '.join(p['others'])}")
    if not p["thresholds"]:
        print("warning: no limits (thresholds) are set, so the run cannot fail")


def cmd_plan(a) -> int:
    show_plan(plan(a.file, a.url))
    return 0


def cmd_run(a) -> int:
    p = plan(a.file, a.url)
    show_plan(p)
    if p["target"] == "unknown":
        die("the script has no BASE_URL: pass --url")
    if not a.yes:
        die("nothing was sent. Confirm this load with the owner of the environment, then add --yes")
    out = Path(a.out or f"qa-results/perf/{Path(a.file).stem}-{dt.datetime.now():%Y%m%d-%H%M%S}.json").resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "QA_PERF_OUT": str(out), "BASE_URL": p["target"], "K6_NO_USAGE_REPORT": "true"}
    missing = [n for n in a.env or [] if n not in os.environ]
    if missing:
        die(f"not set in your environment: {', '.join(missing)}")
    # k6 run reads the environment itself; "-e NAME" without a value would blank the variable
    r = subprocess.run([k6(), "run", "--quiet", "--address", "localhost:0", a.file], env=env)
    if not out.is_file():
        die(f"k6 stopped with code {r.returncode} and wrote no result")
    d = json.loads(out.read_text(encoding="utf-8"))
    d["qa"] = {"target": p["target"], "script": a.file, "at": dt.datetime.now().isoformat(timespec="seconds"),
               "users": p["users"], "scenario": p["scenarios"], "k6_exit": r.returncode}
    out.write_text(json.dumps(d, indent=1), encoding="utf-8")
    print(f"result: {out}\n")
    rc = report(d)
    if r.returncode not in (0, 99):  # 99 = a threshold was crossed
        print(f"warning: k6 ended with code {r.returncode}; the run may be incomplete")
        return 2
    return rc


def load_result(path: str) -> dict:
    p = Path(path)
    if not p.is_file():
        die(f"not found: {p}")
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    if "metrics" not in d:
        die(f"{p} is not a load test result")
    return d


def val(d: dict, metric: str, stat: str):
    return ((d["metrics"].get(metric) or {}).get("values") or {}).get(stat)


def groups(g: dict, trail: str = ""):
    for c in g.get("checks") or []:
        yield trail, c
    for s in g.get("groups") or []:
        yield from groups(s, f"{trail} > {s['name']}".lstrip(" >"))


def report(d: dict) -> int:
    over = []
    for name, m in sorted(d["metrics"].items()):
        for expr, t in (m.get("thresholds") or {}).items():
            if not t.get("ok"):
                over.append(f"{name} {expr}")
    reqs, rate = val(d, "http_reqs", "count") or 0, val(d, "http_reqs", "rate") or 0
    fail = val(d, "http_req_failed", "rate")
    if not reqs:
        print("FAIL: no requests were made")
        return 1
    q = d.get("qa") or {}
    print(f"{'OVER LIMIT' if over else 'WITHIN LIMITS'}" + (f" - {q['scenario']} against {q['target']}, {q['at']}" if q else ""))
    for x in over:
        print(f"  over: {x}")
    n = {k: val(d, "http_req_duration", k) for k in ("med", "p(95)", "p(99)", "max")}
    print("  response time: " + ", ".join(f"{k} {v:.0f} ms" for k, v in n.items() if v is not None))
    print(f"  requests: {reqs:.0f} ({rate:.1f}/s), failed: {100 * (fail or 0):.2f}%, users: up to {val(d, 'vus_max', 'value') or '?'}")
    for trail, c in groups(d.get("root_group") or {}):
        if c.get("fails"):
            print(f"  check failed {c['fails']} of {c['fails'] + c['passes']}: {trail} - {c['name']}")
    wait, conn = val(d, "http_req_waiting", "p(95)"), val(d, "http_req_blocked", "p(95)")
    if wait is not None and conn is not None:
        print(f"  p95 waiting for the server {wait:.0f} ms, getting a connection {conn:.0f} ms")
    if val(d, "dropped_iterations", "count"):
        print("  warning: k6 dropped iterations, so the planned load was not reached")
    return 1 if over else 0


def cmd_compare(a) -> int:
    o, n = load_result(a.old), load_result(a.new)
    qo, qn = o.get("qa") or {}, n.get("qa") or {}
    for k in ("target", "scenario", "users"):
        if qo.get(k) != qn.get(k):
            print(f"warning: {k} differs ({qo.get(k)} / {qn.get(k)}), so this is not a like-for-like comparison")
    worse = False
    for stat in ("med", "p(95)", "p(99)"):
        x, y = val(o, "http_req_duration", stat), val(n, "http_req_duration", stat)
        if x is None or y is None:
            continue
        pct = 100 * (y - x) / x if x else 0
        slow = stat == "p(95)" and pct > a.slower
        worse = worse or slow
        print(f"{stat}: {x:.0f} -> {y:.0f} ms ({pct:+.0f}%){'  SLOWER' if slow else ''}")
    x, y = val(o, "http_req_failed", "rate") or 0, val(n, "http_req_failed", "rate") or 0
    more = y > x + 0.001
    print(f"failed: {100 * x:.2f}% -> {100 * y:.2f}%{'  MORE ERRORS' if more else ''}")
    print("One run against one run is weak evidence: repeat both before calling it a regression.")
    return 1 if worse or more else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("page")
    p.add_argument("-s", "--session", default="qa")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--out")
    p.set_defaults(fn=cmd_page)
    p = sub.add_parser("new")
    p.add_argument("file")
    p.add_argument("--url", required=True)
    p.add_argument("--path", action="append")
    p.add_argument("--profile", choices=("smoke", "load", "stress", "spike", "soak"), default="smoke")
    p.add_argument("--vus", type=int)
    p.add_argument("--duration")
    p.add_argument("--p95", type=int, default=500, help="limit in ms")
    p.add_argument("--errors", type=float, default=0.01, help="allowed share of failed requests")
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("plan")
    p.add_argument("file")
    p.add_argument("--url")
    p.set_defaults(fn=cmd_plan)
    p = sub.add_parser("run")
    p.add_argument("file")
    p.add_argument("--url")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--env", action="append", metavar="NAME")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("report")
    p.add_argument("file")
    p.set_defaults(fn=lambda a: report(load_result(a.file)))
    p = sub.add_parser("compare")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--slower", type=float, default=10)
    p.set_defaults(fn=cmd_compare)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8", line_buffering=True)
    sys.exit(main())
