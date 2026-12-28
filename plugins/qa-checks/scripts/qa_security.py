#!/usr/bin/env python3
"""qa_security.py - passive checks of a page's security headers and cookies.

    headers URL --authorized [--header "Cookie: name=$VALUE"] [--out FILE]

Sends at most three ordinary GET requests: the page, the page with a foreign
Origin header, and the http:// address of an https site. Checks HTTPS, HSTS,
Content-Security-Policy, framing, MIME sniffing, referrer policy, cookie flags,
cross-origin access and version disclosure. No attack payloads are sent.

--authorized states that you own the application or have permission to test it.
Exit 1 when there is at least one "fail". Cookie and header values are not printed.
"""
from __future__ import annotations

import argparse
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

FOREIGN = "https://qa-origin-check.example"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):
        return None


def get(url: str, headers: dict, follow: bool = True):
    handlers = [] if follow else [NoRedirect()]
    req = urllib.request.Request(url, headers={"User-Agent": "qa-security-check", **headers})
    try:
        with urllib.request.build_opener(*handlers).open(req, timeout=20) as r:
            return r.status, r.headers, r.url
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.url or url


def check(url: str, extra: dict) -> tuple[list[dict], str, int]:
    out = []

    def add(level, rule, detail):
        out.append({"level": level, "rule": rule, "detail": detail})

    status, h, final = get(url, extra)
    u = urllib.parse.urlparse(final)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if urllib.parse.urlparse(url).netloc != u.netloc:
        add("info", "redirect", f"redirected to {u.scheme}://{u.netloc}{u.path}: the checks are for that page")
    if u.scheme != "https":
        add("info" if local else "fail", "https", "the page is served over plain HTTP")
    else:
        m = re.search(r"max-age=(\d+)", h.get("Strict-Transport-Security", ""), re.I)
        if not m:
            add("fail", "hsts", "no Strict-Transport-Security header")
        elif int(m.group(1)) < 15552000:
            add("review", "hsts", f"max-age is {m.group(1)}s, under 180 days")
        if not local and u.port in (None, 443):
            try:
                s, rh, _ = get(f"http://{u.hostname}{u.path or '/'}", {}, follow=False)
                if not (300 <= s < 400 and rh.get("Location", "").lower().startswith("https://")):
                    add("fail", "http-redirect", f"http:// answers {s} without redirecting to https://")
            except OSError:
                pass  # port 80 is closed, which is fine
    csp = h.get("Content-Security-Policy", "")
    if not csp:
        add("fail", "csp", "report-only policy, not enforced" if h.get("Content-Security-Policy-Report-Only")
            else "no Content-Security-Policy header")
    else:
        d = {p.split()[0].lower(): p.split()[1:] for p in csp.split(";") if p.split()}
        src = d.get("script-src", d.get("default-src"))
        if src is None:
            add("review", "csp", "no script-src or default-src: scripts are not restricted")
        else:
            if "'unsafe-inline'" in src and not any(x.startswith(("'nonce-", "'sha")) for x in src):
                add("review", "csp", "script-src allows 'unsafe-inline'")
            if "'unsafe-eval'" in src:
                add("review", "csp", "script-src allows 'unsafe-eval'")
            if "*" in src or "https:" in src:
                add("review", "csp", "script-src allows scripts from any site")
    if "frame-ancestors" not in csp.lower() and not h.get("X-Frame-Options"):
        add("fail", "framing", "no frame-ancestors or X-Frame-Options: other sites can frame the page")
    if h.get("X-Content-Type-Options", "").strip().lower() != "nosniff":
        add("fail", "mime-sniffing", "no X-Content-Type-Options: nosniff")
    if not h.get("Referrer-Policy"):
        add("info", "referrer-policy", "not set (browsers default to strict-origin-when-cross-origin)")
    elif "unsafe-url" in h["Referrer-Policy"]:
        add("review", "referrer-policy", "unsafe-url sends full addresses to other sites")
    for name in ("Server", "X-Powered-By", "X-AspNet-Version"):
        if re.search(r"\d", h.get(name, "")):
            add("review", "version-disclosure", f"{name}: {h[name]}")
    for c in h.get_all("Set-Cookie") or []:
        name = c.split("=", 1)[0].strip()
        flags = {p.strip().split("=")[0].lower(): p.strip().partition("=")[2].lower() for p in c.split(";")[1:]}
        session = re.search(r"sess|auth|token|sid|jwt", name, re.I) and not re.search(r"csrf|xsrf", name, re.I)
        level = "fail" if session else "review"
        if "httponly" not in flags:
            add(level, "cookie-httponly", f"cookie {name} can be read by scripts")
        if "secure" not in flags:
            add("info" if local else level, "cookie-secure", f"cookie {name} can be sent over plain HTTP")
        if "samesite" not in flags:
            add("review", "cookie-samesite", f"cookie {name} has no SameSite")
        elif flags["samesite"] == "none" and "secure" not in flags:
            add("fail", "cookie-samesite", f"cookie {name} is SameSite=None without Secure")
    _, ch, _ = get(url, {**extra, "Origin": FOREIGN})
    allow, cred = ch.get("Access-Control-Allow-Origin", ""), ch.get("Access-Control-Allow-Credentials", "").lower()
    if allow == FOREIGN:
        add("fail" if cred == "true" else "review", "cors",
            "any website is allowed to read responses" + (" with the user's cookies" if cred == "true" else ""))
    elif allow == "*":
        add("review", "cors", "Access-Control-Allow-Origin is * (fine only for public data)")
    return out, final, status


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("headers")
    p.add_argument("url")
    p.add_argument("--authorized", action="store_true")
    p.add_argument("--header", action="append", default=[], metavar="NAME: VALUE")
    p.add_argument("--out")
    a = ap.parse_args()
    if not a.authorized:
        sys.exit("ERROR: confirm that you own this application or may test it, then add --authorized")
    if not re.match(r"https?://", a.url):
        sys.exit("ERROR: the URL must start with http:// or https://")
    extra = {k.strip(): v.strip() for k, _, v in (x.partition(":") for x in a.header)}
    try:
        rows, final, status = check(a.url, extra)
    except (OSError, ssl.SSLError) as e:
        print(f"ERROR: could not reach {a.url}: {e}", file=sys.stderr)
        return 2
    shown = final.split("?")[0]
    print(f"{shown} answered {status}")
    if status >= 400:
        print("warning: this is an error page, so the headers may differ from the real page")
    order = {"fail": 0, "review": 1, "info": 2}
    for r in sorted(rows, key=lambda r: order[r["level"]]):
        print(f"{r['level']:<6} {r['rule']}: {r['detail']}")
    n = [sum(1 for r in rows if r["level"] == x) for x in order]
    print(f"{n[0]} fail, {n[1]} to review, {n[2]} info")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps({"url": shown, "status": status, "findings": rows}, indent=2,
                                          ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"saved: {a.out}")
    return 1 if n[0] else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
