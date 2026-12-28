#!/usr/bin/env python3
"""qa_visual.py - compare screenshots with an approved baseline, and check layouts.

    approve NAME PNG                 save PNG as the baseline (only after a person looked at it)
    compare NAME PNG [--max-diff 0.1] [--tolerance 24] [--ignore X,Y,W,H ...] [--out PNG]
        exit 0 same, 1 different, 2 no baseline or error. Writes a picture of the
        differences (changed pixels red, changed areas boxed).
    images A.png B.png [same options]  compare two files, e.g. staging and production
    widths [-s qa] [--widths 320,768,1024,1440] [--out DIR]
        for the open page: a screenshot per width, plus sideways overflow
    list

--max-diff is the percentage of pixels that may differ. --tolerance is how much a
colour channel (0-255) may differ before a pixel counts, which absorbs text
smoothing. Baselines live in QA_BASELINE_DIR (default ./qa-baselines). Take both
screenshots with the same browser, window size, zoom and operating system.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pw import pw, pw_eval, utf8_output  # noqa: E402

BASE = Path(os.environ.get("QA_BASELINE_DIR", "./qa-baselines"))
SESSION = f"qa-visual-{os.getpid()}"  # own session, so parallel runs and the test session are not touched

PAGE = """<!doctype html><meta charset="utf-8"><body style="margin:0"><canvas id="c" style="display:block"></canvas><script>
const opt = /*OPT*/;
const load = s => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = s; });
const px = (i, W, H) => { const c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d', {willReadFrequently: true}); x.drawImage(i, 0, 0); return x.getImageData(0, 0, W, H); };
(async () => {
  const [a, b] = await Promise.all([load('a.png'), load('b.png')]);
  const W = Math.max(a.width, b.width), H = Math.max(a.height, b.height), A = px(a, W, H), B = px(b, W, H);
  const c = document.getElementById('c'); c.width = W; c.height = H; const x = c.getContext('2d');
  const out = x.createImageData(W, H), CELL = 16, gw = Math.ceil(W / CELL), gh = Math.ceil(H / CELL), grid = new Uint32Array(gw * gh);
  let diff = 0, total = 0;
  for (let y = 0; y < H; y++) for (let X = 0; X < W; X++) { const k = (y * W + X) * 4;
    const skip = opt.ignore.some(([ix, iy, iw, ih]) => X >= ix && X < ix + iw && y >= iy && y < iy + ih);
    let d = 0; if (!skip) { total++; for (let j = 0; j < 4; j++) d = Math.max(d, Math.abs(A.data[k + j] - B.data[k + j])); }
    const g = 255 - (255 - (B.data[k] * .3 + B.data[k + 1] * .59 + B.data[k + 2] * .11)) * .35 * (B.data[k + 3] / 255);
    if (d > opt.tolerance) { diff++; grid[((y / CELL) | 0) * gw + ((X / CELL) | 0)]++; out.data.set([220, 38, 38, 255], k); }
    else out.data.set(skip ? [200, 215, 240, 255] : [g, g, g, 255], k); }
  x.putImageData(out, 0, 0);
  const areas = [], seen = new Uint8Array(gw * gh);   // group neighbouring changed cells into areas
  for (let s = 0; s < grid.length; s++) { if (!grid[s] || seen[s]) continue;
    const q = [s]; seen[s] = 1; let x0 = gw, y0 = gh, x1 = 0, y1 = 0, n = 0;
    while (q.length) { const p = q.pop(), cx = p % gw, cy = (p / gw) | 0; n += grid[p];
      x0 = Math.min(x0, cx); x1 = Math.max(x1, cx); y0 = Math.min(y0, cy); y1 = Math.max(y1, cy);
      for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) { const nx = cx + dx, ny = cy + dy, t = ny * gw + nx;
        if (nx >= 0 && ny >= 0 && nx < gw && ny < gh && grid[t] && !seen[t]) { seen[t] = 1; q.push(t); } } }
    areas.push({x: x0 * CELL, y: y0 * CELL, w: Math.min((x1 + 1) * CELL, W) - x0 * CELL, h: Math.min((y1 + 1) * CELL, H) - y0 * CELL, pixels: n}); }
  areas.sort((p, q) => q.pixels - p.pixels); x.strokeStyle = '#1d4ed8'; x.lineWidth = 2;
  for (const r of areas.slice(0, 10)) x.strokeRect(r.x - 3, r.y - 3, r.w + 6, r.h + 6);
  window.result = {a: [a.width, a.height], b: [b.width, b.height], diff, total, areas: areas.slice(0, 10), areaCount: areas.length};
})().catch(e => { window.result = {error: String(e)}; });
</script>"""


def png_size(p: Path) -> tuple[int, int]:
    if not p.is_file():
        sys.exit(f"ERROR: not found: {p}")
    with open(p, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        sys.exit(f"ERROR: {p} is not a PNG")
    return struct.unpack(">II", head[16:24])


def base_path(name: str) -> Path:
    if not re.fullmatch(r"[\w.-]+", name):
        sys.exit("ERROR: use letters, digits, dot, dash or underscore in the name")
    return BASE / f"{name}.png"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def compare(old: Path, new: Path, out: Path, a) -> int:
    (_, _), (w, _) = png_size(old), png_size(new)
    ignore = []
    for s in a.ignore or []:
        v = s.split(",")
        if len(v) != 4 or not all(re.fullmatch(r"\d+", x.strip()) for x in v):
            sys.exit("ERROR: --ignore takes X,Y,W,H in image pixels")
        ignore.append([int(x) for x in v])
    tmp = Path(tempfile.mkdtemp(prefix="qa-visual-"))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(tmp)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        shutil.copyfile(old, tmp / "a.png")
        shutil.copyfile(new, tmp / "b.png")
        opt = json.dumps({"tolerance": a.tolerance, "ignore": ignore})
        (tmp / "index.html").write_text(PAGE.replace("/*OPT*/", opt), encoding="utf-8")
        pw(SESSION, "open", f"http://127.0.0.1:{httpd.server_address[1]}/index.html", cwd=str(tmp))
        r = pw_eval(SESSION, "async () => { for (let i = 0; i < 300 && !window.result; i++) await new Promise(r => setTimeout(r, 100)); "
                             "return JSON.stringify(window.result || {error: 'timed out'}); }")
        if r.get("error"):
            raise RuntimeError(r["error"])
        pct = 100 * r["diff"] / max(r["total"], 1)
        size_changed = r["a"] != r["b"]
        same = pct <= a.max_diff and not size_changed
        if r["diff"] or size_changed:
            pw(SESSION, "resize", str(max(w, r["a"][0])), "100", cwd=str(tmp))
            out.parent.mkdir(parents=True, exist_ok=True)
            pw(SESSION, "screenshot", "--full-page", f"--filename={out.resolve()}", cwd=str(tmp))
    finally:
        try:
            pw(SESSION, "close", cwd=str(tmp))
        except RuntimeError:
            pass
        httpd.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{'SAME' if same else 'DIFFERENT'}: {pct:.3f}% of pixels differ ({r['diff']}), limit {a.max_diff}%")
    if size_changed:
        print(f"size changed: {r['a'][0]}x{r['a'][1]} -> {r['b'][0]}x{r['b'][1]}")
    for i, x in enumerate(r["areas"], 1):
        print(f"  area {i}: {x['x']},{x['y']} {x['w']}x{x['h']} ({x['pixels']} pixels)")
    if r["areaCount"] > len(r["areas"]):
        print(f"  and {r['areaCount'] - len(r['areas'])} smaller area(s)")
    if r["diff"] or size_changed:
        print(f"differences: {out}")
    return 0 if same else 1


def cmd_approve(a) -> int:
    src, dst = Path(a.png), base_path(a.name)
    w, h = png_size(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    replaced = dst.exists()
    shutil.copyfile(src, dst)
    print(f"baseline {'replaced' if replaced else 'saved'}: {dst} ({w}x{h})")
    return 0


def cmd_compare(a) -> int:
    base = base_path(a.name)
    if not base.is_file():
        print(f"no baseline '{a.name}'. Look at {a.png}, and if it is right: approve {a.name} {a.png}")
        return 2
    new = Path(a.png)
    return compare(base, new, Path(a.out) if a.out else new.with_name(new.stem + ".diff.png"), a)


def cmd_images(a) -> int:
    new = Path(a.b)
    return compare(Path(a.a), new, Path(a.out) if a.out else new.with_name(new.stem + ".diff.png"), a)


def cmd_widths(a) -> int:
    widths = [int(x) for x in a.widths.split(",")]
    was = pw_eval(a.session, "() => JSON.stringify([innerWidth, innerHeight])")
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bad = 0
    try:
        for w in widths:
            pw(a.session, "resize", str(w), "900")
            r = pw_eval(a.session, """() => { const W = document.documentElement.clientWidth, bad = [];
              for (const e of document.body.querySelectorAll('*')) { const b = e.getBoundingClientRect();
                if (b.width && b.height && b.right + scrollX > W + 1 && !bad.some(x => x.e.contains(e))) bad.push({e, right: Math.round(b.right + scrollX)}); }
              return JSON.stringify({over: document.documentElement.scrollWidth - W, bad: bad.slice(0, 5).map(x => ({
                t: x.e.tagName.toLowerCase() + (x.e.id ? '#' + x.e.id : '') + (typeof x.e.className === 'string' && x.e.className ? '.' + x.e.className.trim().split(/\\s+/)[0] : ''), right: x.right}))}); }""")
            shot = out / f"{w}.png"
            pw(a.session, "screenshot", "--full-page", f"--filename={shot}")
            if r["over"] > 1:
                bad += 1
                print(f"{w}px: OVERFLOW by {r['over']}px: " + ", ".join(f"{b['t']} (to {b['right']}px)" for b in r["bad"]))
            else:
                print(f"{w}px: no sideways overflow")
            print(f"  {shot}")
    finally:
        pw(a.session, "resize", str(was[0]), str(was[1]))
    print("Look at each screenshot too: overlap, cut-off text and hidden controls are not detected.")
    return 1 if bad else 0


def cmd_list(_a) -> int:
    files = sorted(BASE.glob("*.png"))
    for f in files:
        print(f"{f.stem}  {'x'.join(map(str, png_size(f)))}")
    if not files:
        print(f"no baselines in {BASE}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("approve")
    p.add_argument("name")
    p.add_argument("png")
    p.set_defaults(fn=cmd_approve)
    for name, args, fn in (("compare", ("name", "png"), cmd_compare), ("images", ("a", "b"), cmd_images)):
        p = sub.add_parser(name)
        for x in args:
            p.add_argument(x)
        p.add_argument("--max-diff", type=float, default=0.1, help="percent of pixels allowed to differ")
        p.add_argument("--tolerance", type=int, default=24)
        p.add_argument("--ignore", action="append", metavar="X,Y,W,H")
        p.add_argument("--out")
        p.set_defaults(fn=fn)
    p = sub.add_parser("widths")
    p.add_argument("-s", "--session", default="qa")
    p.add_argument("--widths", default="320,768,1024,1440")
    p.add_argument("--out", default="qa-results/widths")
    p.set_defaults(fn=cmd_widths)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    a = ap.parse_args()
    try:
        return a.fn(a)
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    utf8_output()
    sys.exit(main())
