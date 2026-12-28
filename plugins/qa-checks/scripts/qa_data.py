#!/usr/bin/env python3
"""qa_data.py - synthetic test data, edge values, upload files and masking.

    gen --fields name,email,phone [--count 10] [--seed 1] [--format json|csv] [--out FILE]
        fields: id uuid first last name email phone company street city postcode country
                date datetime int price bool text; rename with alias=field (login=email)
    edges TYPE [--min N] [--max N] [--json]
        TYPE: text number date email password file. Each value says why it is there.
    file PATH --size 5MB             an upload file of an exact size (png pdf txt csv json, or any other)
    mask IN OUT [--fields a,b] [--key KEY]
        replace emails, phone numbers, card numbers and tokens in a text, CSV or JSON file.
        The same value always becomes the same mask, so links between records survive.
        --fields masks whole JSON / CSV fields by name (names, addresses).

Generated people are invented: emails use example.com and phone numbers use the
555-01xx range reserved for fiction. The same --seed gives the same data.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import hmac
import io
import json
import os
import random
import re
import secrets
import struct
import sys
import uuid
import zlib
from pathlib import Path

FIRST = "Ana Ben Chloé Dmitri Elif Farah Grace Hiro Inés Jamal Kofi Lena Maya Noor Omar Priya Quinn Rosa Søren Tara".split()
LAST = "Adeyemi Bauer Castillo Dubois Eriksen Fernández Gupta Haddad Ito Jansen Kowalski Li Müller Nguyen O'Brien Petrov Quist Rahman Silva Tanaka".split()
CITY = [("Springfield", "12345"), ("Riverton", "23456"), ("Lakeside", "34567"), ("Hillview", "45678"), ("Fairmont", "56789")]
WORDS = "blue river quick stone paper garden window simple market evening travel copper silver planet orange".split()


def person(r: random.Random, i: int) -> dict:
    first, last, (city, code) = r.choice(FIRST), r.choice(LAST), r.choice(CITY)
    day = dt.datetime(2020, 1, 1) + dt.timedelta(minutes=r.randrange(5 * 365 * 1440))
    ascii_name = re.sub(r"[^a-z]", "", (first + last).lower().translate(str.maketrans("éáíóúüøñ", "eaiouuon")))
    return {"id": i + 1, "uuid": str(uuid.UUID(int=r.getrandbits(128), version=4)), "first": first, "last": last,
            "name": f"{first} {last}", "email": f"{ascii_name}.{i + 1}@example.com",
            "phone": f"+1{r.choice(['202', '312', '415', '646'])}55501{r.randrange(100):02d}",
            "company": f"{r.choice(WORDS).title()} {r.choice(WORDS).title()} Ltd",
            "street": f"{r.randrange(1, 999)} {r.choice(WORDS).title()} Street", "city": city, "postcode": code,
            "country": "US", "date": day.date().isoformat(), "datetime": day.isoformat() + "Z", "int": r.randrange(1, 1000),
            "price": round(r.uniform(0.01, 999.99), 2), "bool": r.random() < 0.5,
            "text": " ".join(r.choice(WORDS) for _ in range(8)).capitalize() + "."}


def write(text: str, out: str | None) -> None:
    if not out:
        print(text)
        return
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(text + ("" if text.endswith("\n") else "\n"), encoding="utf-8", newline="")
    print(f"wrote {out}")


def cmd_gen(a) -> int:
    pairs = [(f.split("=", 1) if "=" in f else (f, f)) for f in (x.strip() for x in a.fields.split(",")) if f]
    known = person(random.Random(0), 0)
    bad = [src for _, src in pairs if src not in known]
    if bad:
        sys.exit(f"ERROR: unknown field(s) {', '.join(bad)} (known: {' '.join(known)})")
    r = random.Random(a.seed)
    rows = [{k: p[src] for k, src in pairs} for p in (person(r, i) for i in range(a.count))]
    if a.format == "json":
        text = json.dumps(rows, indent=2, ensure_ascii=False)
    else:
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=[k for k, _ in pairs], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        text = buf.getvalue()
    write(text, a.out)
    return 0


def edges(kind: str, lo, hi) -> list[tuple[object, str]]:
    if kind == "text":
        lo, hi = int(lo if lo is not None else 1), int(hi if hi is not None else 255)
        out = [("", "empty"), ("   ", "only spaces"), (" padded ", "spaces around the value"),
               ("Zoë Müller-O'Brien", "accents, hyphen and apostrophe"), ("李小龙", "Chinese"), ("محمد", "right to left"),
               ("👩‍👩‍👧‍👦", "one emoji made of 7 code points"), ("e\u0301", "accent as a separate character"),
               ("line one\nline two", "line break"), ("a\u200bb", "invisible zero-width space"),
               ("<b>bold</b>", "HTML must be shown as text"), ("50% & \"quotes\"", "characters that need escaping"),
               ("=1+1", "read as a formula in a CSV export"), ("null", "the word null"), ("0", "a value treated as empty")]
        sizes = sorted({n for n in (lo - 1, lo, lo + 1, hi - 1, hi, hi + 1) if n > 0})
        return out + [("x" * n, f"{n} characters ({'valid' if lo <= n <= hi else 'outside the limit'})") for n in sizes]
    if kind == "number":
        lo, hi = (0 if lo is None else lo), (100 if hi is None else hi)
        out = [(n, "valid" if lo <= n <= hi else "outside the limit") for n in sorted({lo - 1, lo, lo + 1, hi - 1, hi, hi + 1, 0, -1})]
        return out + [("", "empty"), ("abc", "not a number"), (lo + 0.5, "a decimal"), ("1,000", "thousands separator"),
                      ("1e3", "scientific notation"), ("007", "leading zeros"), (2147483648, "over a 32-bit integer"),
                      (9007199254740993, "loses precision in JavaScript"), ("٣", "Arabic digit three")]
    if kind == "date":
        t = dt.date.today()
        return [(t.isoformat(), "today"), ((t - dt.timedelta(1)).isoformat(), "yesterday"), ((t + dt.timedelta(1)).isoformat(), "tomorrow"),
                ("2024-02-29", "leap day"), ("2025-02-29", "not a leap year: invalid"), ("2100-02-29", "2100 is not a leap year: invalid"),
                ("2025-04-31", "April has 30 days: invalid"), ("2025-12-31", "last day of the year"), ("2026-01-01", "first day of the year"),
                ("1970-01-01", "Unix epoch"), ("2038-01-20", "over a 32-bit timestamp"), ("1900-01-01", "far past"), ("9999-12-31", "far future"),
                ("03/04/2025", "3 April or March 4"), ("2025-03-30T02:30:00", "skipped by the clock change in much of Europe"),
                ("2025-01-01T23:30:00-05:00", "already the next day in UTC"), ("", "empty")]
    if kind == "email":
        return [("user@example.com", "valid"), ("user+tag@example.com", "valid: plus tag"), ("USER@Example.COM", "valid: same account as lower case?"),
                ("first.last@sub.example.com", "valid: subdomain"), ("o'brien@example.com", "valid: apostrophe"),
                ("a" * 64 + "@example.com", "valid: 64 characters before the @"), ("a" * 65 + "@example.com", "invalid: 65 before the @"),
                (" user@example.com ", "spaces around it: trimmed?"), ("user@example", "no top-level domain"), ("user@@example.com", "invalid: two @"),
                ("user.example.com", "invalid: no @"), ("@example.com", "invalid: nothing before the @"), ("us er@example.com", "invalid: space"),
                ("user@example..com", "invalid: two dots"), ("用户@example.com", "international address: allowed?"), ("", "empty")]
    if kind == "password":
        lo, hi = int(lo if lo is not None else 8), int(hi if hi is not None else 72)
        base = "Aa1!" * (hi // 4 + 2)
        return [(base[:max(n, 0)], f"{n} characters ({'valid length' if lo <= n <= hi else 'outside the limit'})") for n in (lo - 1, lo, hi, hi + 1)] + \
               [(" Aa1!Aa1! ", "leading and trailing space must be kept"), ("Pässwörd1!", "accents"), ("Aa1!😀Aa1!", "emoji"),
                ("a" * lo, "one repeated letter"), ("Aa1!'\";--", "quotes and dashes"), ("", "empty")]
    return [("report.pdf", "valid name"), ("REPORT.PDF", "upper-case extension"), ("report.pdf.exe", "double extension"), ("report", "no extension"),
            (".pdf", "only an extension"), ("résumé 履歴書.pdf", "accents and Chinese"), ("a b (1).pdf", "spaces and brackets"),
            ("x" * 251 + ".pdf", "255 characters: longest on most systems"), ("empty.pdf", "0 bytes (file PATH --size 0)"),
            ("text-renamed.png", "content does not match the extension"), ("limit.pdf", "exactly the size limit, then one byte more")]


def cmd_edges(a) -> int:
    rows = edges(a.type, a.min, a.max)
    if a.json:
        print(json.dumps([{"value": v, "why": w} for v, w in rows], indent=2, ensure_ascii=False))
        return 0
    for v, w in rows:
        s = json.dumps(v, ensure_ascii=False).replace("\u200b", "\\u200b")
        print(f"{s if len(s) <= 60 else s[:40] + f'... ({len(str(v))} characters)'}  - {w}")
    print("Long values are shortened here; use --json for the full values.")
    return 0


def cmd_file(a) -> int:
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(B|KB|MB|GB)?", a.size.strip(), re.I)
    if not m:
        sys.exit("ERROR: --size looks like 0, 500KB or 5MB (1 MB = 1,048,576 bytes)")
    size = int(float(m.group(1)) * {"B": 1, "KB": 1024, "MB": 1024 ** 2, "GB": 1024 ** 3}[(m.group(2) or "B").upper()])
    if size > 1024 ** 3:
        sys.exit("ERROR: files over 1 GB are not created")
    p = Path(a.path)
    if p.exists() and not a.force:
        sys.exit(f"ERROR: {p} exists (use --force to replace it)")
    ext, tail = p.suffix.lower(), b""
    if ext == ".png":
        def chunk(t: bytes, d: bytes) -> bytes:
            return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
        head = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) + \
            chunk(b"IDAT", zlib.compress((b"\0" + b"\x33\x66\xcc" * 64) * 64))
        tail = chunk(b"IEND", b"")
        room = size - len(head) - len(tail) - 12  # padding goes in a private chunk that readers skip
        if size and room >= 0:
            head += chunk(b"qaPd", bytes(room))
    elif ext == ".pdf":
        head = b"%PDF-1.4\n"
        at = []
        for i, o in enumerate((b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
                               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>"), 1):
            at.append(len(head))
            head += b"%d 0 obj%s endobj\n" % (i, o)

        def end(pad: int) -> bytes:
            return b"xref\n0 4\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % x for x in at) + \
                b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(head) + pad)
        pad = size - len(head) - len(end(0))
        for _ in range(3):  # the offset printed at the end can change the length
            pad = size - len(head) - len(end(max(pad, 0)))
        tail = end(max(pad, 0))
        if pad >= 2:
            head += b"%" + b" " * (pad - 2) + b"\n"
    elif ext == ".json":
        head, tail = b'{"pad": "', b'"}'
        head += b"x" * max(size - len(head) - len(tail), 0)
    elif ext == ".csv":
        row = b"1,user@example.com\n"
        head = b"id,email\n"
        head += row * (max(size - len(head), 0) // len(row))
        head += b"x" * max(size - len(head), 0)
    else:
        head = b""
    data = head + tail
    if size == 0:
        data = b""
    elif len(data) > size:
        sys.exit(f"ERROR: the smallest valid {ext} file is {len(data)} bytes")
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)
        left = size - len(data)
        while left > 0:
            n = min(left, 1024 ** 2)
            f.write(b"x" * n)
            left -= n
    print(f"wrote {p} ({p.stat().st_size} bytes)")
    return 0


def luhn(d: str) -> bool:
    t = 0
    for i, c in enumerate(reversed(d)):
        n = int(c) * (2 if i % 2 else 1)
        t += n - 9 if n > 9 else n
    return t % 10 == 0


class Masker:
    EMAIL = re.compile(r"[\w.%+'-]+@[\w-]+(?:\.[\w-]+)+")
    TOKEN = re.compile(r"\beyJ[\w-]{8,}\.[\w-]+\.[\w-]+|\b(?:sk|pk|rk|ghp|gho|xox[bpas])[-_][\w-]{12,}|(?<=Bearer )[\w.~+/=-]{12,}")
    CARD = re.compile(r"(?<![\w.-])\d(?:[ -]?\d){12,18}(?![\w-])")
    PHONE = re.compile(r"(?<![\w.:/-])(?:\+\d[\d ().-]{7,17}\d|\(\d{3}\) ?\d{3}[ -]\d{4}|\d{3}[ .-]\d{3}[ .-]\d{4})(?![\w-])")

    def __init__(self, key: bytes):
        self.key, self.n = key, {}

    def tag(self, kind: str, v: str, size: int = 8) -> str:
        self.n[kind] = self.n.get(kind, 0) + 1
        return hmac.new(self.key, f"{kind}:{v}".encode(), hashlib.sha256).hexdigest()[:size]

    def text(self, s: str) -> str:
        s = self.TOKEN.sub(lambda m: "token_" + self.tag("token", m[0]), s)
        s = self.EMAIL.sub(lambda m: f"user_{self.tag('email', m[0].lower())}@example.com", s)
        s = self.CARD.sub(lambda m: "card_" + self.tag("card", re.sub(r"\D", "", m[0])) if luhn(re.sub(r"\D", "", m[0])) else m[0], s)
        return self.PHONE.sub(lambda m: "phone_" + self.tag("phone", re.sub(r"\D", "", m[0])), s)

    def field(self, name: str, v):
        name = name.lower()
        return v if v in (None, "") else f"{name}_{self.tag(name, str(v))}"

    def tree(self, v, fields: set):
        if isinstance(v, dict):
            return {k: self.field(k, x) if k.lower() in fields and not isinstance(x, (dict, list)) else self.tree(x, fields)
                    for k, x in v.items()}
        if isinstance(v, list):
            return [self.tree(x, fields) for x in v]
        if isinstance(v, str):
            return self.text(v)
        if isinstance(v, int) and not isinstance(v, bool) and len(str(v)) >= 13:
            t = self.text(str(v))
            return t if t != str(v) else v
        return v


def cmd_mask(a) -> int:
    src, dst = Path(a.src), Path(a.dst)
    if dst.exists() and src.resolve() == dst.resolve():
        sys.exit("ERROR: write to a new file, not over the original")
    if dst.exists() and not a.force:
        sys.exit(f"ERROR: {dst} exists (use --force to replace it)")
    key = a.key or os.environ.get("QA_MASK_KEY") or secrets.token_hex(16)
    m, fields = Masker(key.encode()), {f.strip().lower() for f in (a.fields or "").split(",") if f.strip()}
    raw = src.read_text(encoding="utf-8-sig")
    found = set()
    if src.suffix.lower() == ".json":
        data = json.loads(raw)
        text = json.dumps(m.tree(data, fields), indent=2, ensure_ascii=False) + "\n"
        found = {f for f in fields if re.search(rf'"{re.escape(f)}"\s*:', raw, re.I)}
    elif src.suffix.lower() == ".csv":
        rows = list(csv.reader(io.StringIO(raw, newline="")))
        head = rows[0] if rows else []
        found = {h.lower() for h in head} & fields
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        for n, row in enumerate(rows):
            w.writerow(row if n == 0 else [m.field(head[i], c) if i < len(head) and head[i].lower() in fields else m.text(c)
                                           for i, c in enumerate(row)])
        text = buf.getvalue()
    else:
        if fields:
            sys.exit("ERROR: --fields works with .json and .csv files")
        text = m.text(raw)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8", newline="")
    print(f"wrote {dst}: " + (", ".join(f"{n} {k}" for k, n in m.n.items()) or "nothing was masked"))
    if fields - found:
        print(f"warning: field(s) not found: {', '.join(sorted(fields - found))}")
    print("Names, addresses and free text are only masked through --fields: read the output before sharing it.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen")
    g.add_argument("--fields", required=True)
    g.add_argument("--count", type=int, default=10)
    g.add_argument("--seed", type=int, default=1)
    g.add_argument("--format", choices=("json", "csv"), default="json")
    g.add_argument("--out")
    g.set_defaults(fn=cmd_gen)
    e = sub.add_parser("edges")
    e.add_argument("type", choices=("text", "number", "date", "email", "password", "file"))
    e.add_argument("--min", type=int)
    e.add_argument("--max", type=int)
    e.add_argument("--json", action="store_true")
    e.set_defaults(fn=cmd_edges)
    f = sub.add_parser("file")
    f.add_argument("path")
    f.add_argument("--size", required=True)
    f.add_argument("--force", action="store_true")
    f.set_defaults(fn=cmd_file)
    k = sub.add_parser("mask")
    k.add_argument("src")
    k.add_argument("dst")
    k.add_argument("--fields")
    k.add_argument("--key", help="keep the same masks across files (or QA_MASK_KEY)")
    k.add_argument("--force", action="store_true")
    k.set_defaults(fn=cmd_mask)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
