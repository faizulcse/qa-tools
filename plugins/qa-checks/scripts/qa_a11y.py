#!/usr/bin/env python3
"""qa_a11y.py - accessibility checks on the page open in playwright-cli.

    scan     [-s qa] [--out FILE]              names, labels, alt text, contrast, headings, language, ids
    keyboard [-s qa] [--max 60] [--out FILE]   press Tab through the page: order, visible focus, traps
    reflow   [-s qa] [--shoot PNG]             320 px wide (same as 400% zoom at 1280): sideways scrolling

Findings are "fail" (a rule is broken) or "review" (a person has to decide).
Automatic checks find only part of the problems: no findings does not mean the
page is accessible. Exit 1 when there is at least one "fail".
keyboard moves focus only; it never presses Enter or Space.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pw import pw, pw_eval, utf8_output  # noqa: E402

LIB = r"""
  const sel = el => { if (el.id) return '#' + CSS.escape(el.id);
    const parts = []; let e = el;
    while (e && e.nodeType === 1 && e !== document.body && parts.length < 4) {
      if (e.id) { parts.unshift('#' + CSS.escape(e.id)); break; }
      const same = e.parentElement ? [...e.parentElement.children].filter(c => c.tagName === e.tagName) : [];
      parts.unshift(e.tagName.toLowerCase() + (same.length > 1 ? ':nth-of-type(' + (same.indexOf(e) + 1) + ')' : ''));
      e = e.parentElement; }
    return parts.join(' > '); };
  const shown = el => { const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && !el.closest('[aria-hidden="true"], [inert]'); };
  const clean = t => (t || '').replace(/\s+/g, ' ').trim();
  const textOf = el => clean([...el.childNodes].map(n => n.nodeType === 3 ? n.nodeValue : n.nodeType !== 1 ? '' :
    n.getAttribute('aria-hidden') === 'true' ? '' : n.getAttribute('aria-label') || (n.tagName === 'IMG' ? n.alt :
    n.tagName === 'svg' ? (n.querySelector('title') || {}).textContent || '' : textOf(n))).join(' '));
  const nameOf = el => { const by = el.getAttribute('aria-labelledby');
    if (by) { const t = clean(by.split(/\s+/).map(i => (document.getElementById(i) || {}).textContent || '').join(' ')); if (t) return t; }
    if (clean(el.getAttribute('aria-label'))) return clean(el.getAttribute('aria-label'));
    if (el.labels && el.labels.length) { const t = clean([...el.labels].map(l => l.textContent).join(' ')); if (t) return t; }
    if (el.tagName === 'INPUT' && /^(submit|reset|button)$/.test(el.type)) return el.value || (el.type === 'button' ? '' : el.type);
    if (el.tagName === 'INPUT' && el.type === 'image') return el.alt;
    if (el.tagName === 'IMG') return el.alt;
    if (!/^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) { const t = textOf(el); if (t) return t; }
    return clean(el.getAttribute('title')); };
"""

SCAN_JS = "() => {" + LIB + r"""
  const out = [], add = (level, rule, wcag, el, detail) => out.push({level, rule, wcag, target: el ? sel(el) : 'page', detail});
  const all = q => [...document.querySelectorAll(q)];
  if (!clean(document.documentElement.lang)) add('fail', 'page-language', '3.1.1', null, 'the <html> element has no lang');
  if (!clean(document.title)) add('fail', 'page-title', '2.4.2', null, 'the page has no title');
  const vp = document.querySelector('meta[name=viewport]');
  if (vp && /user-scalable\s*=\s*(no|0)|maximum-scale\s*=\s*1(\.0*)?\s*(,|$)/i.test(vp.content)) add('fail', 'zoom-disabled', '1.4.4', null, vp.content);
  for (const i of all('img')) if (shown(i) && !i.hasAttribute('alt') && !i.getAttribute('aria-label') && !i.getAttribute('aria-labelledby') && !/^(presentation|none)$/.test(i.getAttribute('role') || ''))
    add('fail', 'image-alt', '1.1.1', i, 'no alt attribute: ' + (i.getAttribute('src') || '').slice(0, 80));
  for (const c of all('button, a[href], [role=button], [role=link], [role=tab], [role=menuitem], [role=checkbox], [role=switch], summary'))
    if (shown(c) && !nameOf(c)) add('fail', 'control-name', '4.1.2', c, 'no accessible name');
  for (const f of all('input:not([type=hidden]):not([type=submit]):not([type=reset]):not([type=button]):not([type=image]), select, textarea')) {
    if (!shown(f)) continue;
    if (!nameOf(f)) add('fail', 'field-label', '3.3.2, 4.1.2', f, f.placeholder ? 'only a placeholder: "' + f.placeholder + '"' : 'no label'); }
  const native = 'a[href], button, input, select, textarea, summary, label, [tabindex], [contenteditable=true]';
  for (const e of all('[onclick]')) if (shown(e) && !e.matches(native) && !e.closest('a[href], button')) add('fail', 'click-not-keyboard', '2.1.1', e, 'has a click handler but cannot be focused: "' + clean(e.textContent).slice(0, 50) + '"');
  for (const e of all('[role=button], [role=link], [role=tab], [role=checkbox], [role=switch]')) if (shown(e) && !e.matches(native)) add('review', 'role-not-focusable', '2.1.1', e, 'role=' + e.getAttribute('role') + ' is not focusable (fine if its parent manages focus)');
  for (const e of all('[tabindex]')) if (e.tabIndex > 0) add('review', 'positive-tabindex', '2.4.3', e, 'tabindex=' + e.tabIndex + ' changes the natural focus order');
  let last = 0; const heads = all('h1,h2,h3,h4,h5,h6,[role=heading]').filter(shown);
  if (!heads.length) add('review', 'headings', '1.3.1', null, 'no headings');
  for (const h of heads) { const n = +(h.getAttribute('aria-level') || h.tagName[1] || 2);
    if (last && n > last + 1) add('review', 'heading-order', '1.3.1', h, 'h' + last + ' is followed by h' + n); last = n; }
  if (!document.querySelector('main, [role=main]')) add('review', 'landmark-main', '1.3.1', null, 'no main landmark');
  const refs = new Set(all('[aria-labelledby],[aria-describedby],[aria-controls],label[for]').flatMap(e => ['aria-labelledby', 'aria-describedby', 'aria-controls', 'for'].flatMap(a => (e.getAttribute(a) || '').split(/\s+/)).filter(Boolean)));
  for (const id of refs) if (document.querySelectorAll('#' + CSS.escape(id)).length > 1) add('fail', 'duplicate-id', '4.1.2', document.getElementById(id), 'id "' + id + '" is used by a label or ARIA reference and is not unique');
  for (const m of all('video')) if (shown(m) && !m.querySelector('track[kind=captions], track[kind=subtitles]')) add('review', 'video-captions', '1.2.2', m, 'no caption track found');
  // contrast: only where the background is a plain colour
  const cv = document.createElement('canvas'); cv.width = cv.height = 1; const cx = cv.getContext('2d', {willReadFrequently: true});
  const rgba = c => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const over = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3])).concat(1);
  const lum = c => { const v = c.slice(0, 3).map(x => { x /= 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const seen = new Set(), unsure = new Set(); let checked = 0;
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
  while ((n = tw.nextNode())) { const el = n.parentElement;
    if (!clean(n.nodeValue) || !el || seen.has(el) || /^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(el.tagName) || !shown(el)) continue;
    seen.add(el); if (el.closest(':disabled, [aria-disabled=true]')) continue;
    const st = getComputedStyle(el), layers = []; let e = el, ok = true, op = 1;
    for (; e; e = e.parentElement) { const s = getComputedStyle(e); op *= +s.opacity;
      if (s.backgroundImage !== 'none') { ok = false; break; }
      const b = rgba(s.backgroundColor); if (b[3] > 0) layers.push(b); if (b[3] === 1) break; }
    if (!ok || op < 1 || st.mixBlendMode !== 'normal') { unsure.add(el); continue; }
    const bg = layers.reverse().reduce((acc, l) => over(l, acc), [255, 255, 255, 1]);
    const r = ratio(over(rgba(st.color), bg), bg), px = parseFloat(st.fontSize), large = px >= 24 || (px >= 18.66 && +st.fontWeight >= 700);
    checked++;
    if (r < (large ? 3 : 4.5)) add('fail', 'text-contrast', '1.4.3', el, r.toFixed(2) + ':1, needs ' + (large ? 3 : 4.5) + ':1 - "' + clean(n.nodeValue).slice(0, 40) + '"'); }
  if (unsure.size) add('review', 'text-contrast', '1.4.3', [...unsure][0], unsure.size + ' text element(s) on an image, gradient or with opacity: check the contrast by eye');
  const frames = all('iframe').filter(shown);
  for (const f of frames) { if (!clean(f.title) && !f.getAttribute('aria-label')) add('fail', 'frame-title', '4.1.2', f, 'iframe has no title'); }
  if (frames.length) add('review', 'frames', '', null, frames.length + ' iframe(s) were not scanned inside');
  const shadow = all('*').filter(e => e.shadowRoot).length;
  if (shadow) add('review', 'shadow-dom', '', null, shadow + ' web component(s) with shadow DOM were not scanned inside');
  return JSON.stringify({url: location.href, title: document.title, contrastChecked: checked, findings: out}); }"""

FOCUS_JS = "() => {" + LIB + r"""
  let el = document.activeElement; while (el && el.shadowRoot && el.shadowRoot.activeElement) el = el.shadowRoot.activeElement;
  if (!el || el === document.body || el === document.documentElement) return JSON.stringify({body: true});
  window.__qaIds = window.__qaIds || new WeakMap(); window.__qaN = window.__qaN || 0;
  if (!window.__qaIds.has(el)) window.__qaIds.set(el, ++window.__qaN);
  const look = e => { const s = getComputedStyle(e); return [s.outlineStyle === 'none' || s.outlineWidth === '0px' ? '' : s.outlineStyle + s.outlineWidth + s.outlineColor,
    s.boxShadow, s.borderColor, s.borderWidth, s.backgroundColor, s.color, s.textDecorationLine].join('|'); };
  const holder = el.parentElement, r = el.getBoundingClientRect();
  const kill = document.createElement('style'); kill.textContent = '*{transition:none!important;animation:none!important}'; document.head.append(kill);
  const on = look(el) + (holder ? look(holder) : '');
  const mx = r.x + r.width / 2, my = r.y + r.height / 2, hit = document.elementFromPoint(mx, my);
  const covered = !!hit && r.width > 0 && !el.contains(hit) && !hit.contains(el) && !(el.labels && [...el.labels].some(l => l.contains(hit)));
  el.blur(); const off = look(el) + (holder ? look(holder) : ''); el.focus({preventScroll: true, focusVisible: true}); kill.remove();
  return JSON.stringify({id: window.__qaIds.get(el), target: sel(el), tag: el.tagName.toLowerCase(), role: el.getAttribute('role'), name: nameOf(el).slice(0, 60),
    x: Math.round(r.x + scrollX), y: Math.round(r.y + scrollY), size: r.width * r.height, changed: on !== off, covered, frame: el.tagName === 'IFRAME'}); }"""


def save(path: str | None, data: dict) -> None:
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"saved: {path}")


def show(findings: list[dict]) -> int:
    fails = [f for f in findings if f["level"] == "fail"]
    for f in fails + [f for f in findings if f["level"] != "fail"]:
        wcag = f" (WCAG {f['wcag']})" if f["wcag"] else ""
        print(f"{f['level']:<6} {f['rule']}{wcag} {f['target']}: {f['detail']}")
    print(f"{len(fails)} fail, {len(findings) - len(fails)} to review")
    return 1 if fails else 0


def cmd_scan(a) -> int:
    r = pw_eval(a.session, SCAN_JS)
    print(f"{r['title']} - {r['url']} ({r['contrastChecked']} text elements checked for contrast)")
    save(a.out, r)
    return show(r["findings"])


def cmd_keyboard(a) -> int:
    pw_eval(a.session, "() => { document.activeElement && document.activeElement.blur(); window.getSelection().removeAllRanges(); "
                       "window.scrollTo(0, 0); window.__qaIds = new WeakMap(); window.__qaN = 0; return JSON.stringify(1); }")
    # the whole walk runs in one call: a process per key press would take minutes
    r = pw_eval(a.session, "async page => { const stops = []; let ended = 'limit'; const look = " + FOCUS_JS + "; "
                f"for (let i = 0; i < {int(a.max)}; i++) {{ await page.keyboard.press('Tab'); "
                "const f = JSON.parse(await page.evaluate(look)); if (f.body) { ended = 'end'; break; } "
                "const at = stops.findIndex(s => s.id === f.id); "
                "if (at >= 0) { ended = at === 0 ? 'loop' : 'trap'; break; } stops.push(f); } "
                "return JSON.stringify({stops, ended}); }", "run-code")
    stops, ended, findings = r["stops"], r["ended"], []
    for i, f in enumerate(stops, 1):
        print(f"{i:>3}. {f['role'] or f['tag']} \"{f['name']}\" at {f['x']},{f['y']}  {f['target']}")

        def add(level, rule, wcag, detail, f=f):
            findings.append({"level": level, "rule": rule, "wcag": wcag, "target": f["target"], "detail": detail})
        if not f["changed"] and not f["frame"]:
            add("review", "focus-visible", "2.4.7", "no style change on focus: look at a screenshot to confirm")
        if f["size"] < 1:
            add("review", "focus-hidden", "2.4.3", "focus is on an element with no size (fine for skip links)")
        elif f["covered"]:
            add("review", "focus-obscured", "2.4.11", "another element covers the focused one")
    for p, q in zip(stops, stops[1:]):
        if q["y"] < p["y"] - 200:
            findings.append({"level": "review", "rule": "focus-order", "wcag": "2.4.3", "target": q["target"],
                             "detail": f"focus jumps up {p['y'] - q['y']} px from {p['target']}"})
    if ended == "trap":
        findings.append({"level": "review", "rule": "keyboard-trap", "wcag": "2.1.2", "target": stops[-1]["target"],
                         "detail": "Tab cycles inside part of the page (correct in an open dialog, a trap elsewhere)"})
    if ended == "limit":
        print(f"stopped after {a.max} stops; raise --max to cover the whole page")
    if not stops:
        findings.append({"level": "review", "rule": "no-focus-stops", "wcag": "2.1.1", "target": "page",
                         "detail": "Tab reached nothing"})
    save(a.out, {"stops": stops, "ended": ended, "findings": findings})
    return show(findings)


def cmd_reflow(a) -> int:
    was = pw_eval(a.session, "() => JSON.stringify([innerWidth, innerHeight])")
    pw(a.session, "resize", "320", "800")
    try:
        r = pw_eval(a.session, "() => {" + LIB + r"""
          const W = document.documentElement.clientWidth, wide = [];
          for (const e of document.body.querySelectorAll('*')) { const b = e.getBoundingClientRect();
            if (shown(e) && b.right + scrollX > W + 1 && !wide.some(w => w.el.contains(e))) wide.push({el: e, right: Math.round(b.right + scrollX)}); }
          return JSON.stringify({width: W, scroll: document.documentElement.scrollWidth, wide: wide.slice(0, 10).map(w => ({target: sel(w.el), right: w.right, tag: w.el.tagName}))}); }""")
        if a.shoot:
            Path(a.shoot).resolve().parent.mkdir(parents=True, exist_ok=True)
            pw(a.session, "screenshot", "--full-page", f"--filename={Path(a.shoot).resolve()}")
    finally:
        pw(a.session, "resize", str(was[0]), str(was[1]))
    if r["scroll"] <= r["width"] + 1:
        print("reflow: no sideways scrolling at 320 px. Check by eye that no content or control disappeared.")
        return 0
    return show([{"level": "fail", "rule": "reflow", "wcag": "1.4.10", "target": w["target"],
                  "detail": f"reaches {w['right']} px on a {r['width']} px page (data tables, maps and code are exempt)"}
                 for w in r["wide"]] or [{"level": "fail", "rule": "reflow", "wcag": "1.4.10", "target": "page",
                                          "detail": f"page is {r['scroll']} px wide"}])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("scan", cmd_scan), ("keyboard", cmd_keyboard), ("reflow", cmd_reflow)):
        p = sub.add_parser(name)
        p.add_argument("-s", "--session", default="qa")
        if name == "reflow":
            p.add_argument("--shoot", help="save a full-page screenshot at 320 px")
        else:
            p.add_argument("--out", help="save the result as JSON")
        if name == "keyboard":
            p.add_argument("--max", type=int, default=60)
        p.set_defaults(fn=fn)
    a = ap.parse_args()
    try:
        return a.fn(a)
    except RuntimeError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    utf8_output()
    sys.exit(main())
