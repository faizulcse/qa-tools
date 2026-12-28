#!/usr/bin/env python3
"""qa_mobile.py - drive an Android or iOS app through an Appium server.

    doctor                               what is installed, and what is missing
    start --platform android|ios --app PATH | --app-id ID [--device NAME] [--udid ID]
          [--activity NAME] [--cap key=value ...] [--reset]
    source [--out FILE]                  readable list of what is on the screen; saves the XML
    find  TARGET                         is it there? exit 1 when it is not
    tap | text TARGET                    text prints the element's text
    type TARGET VALUE | type TARGET --env NAME     --env keeps a password out of the log
    wait TARGET [--timeout 15] [--gone]
    swipe up|down|left|right             scroll the screen
    longpress TARGET
    back | hide-keyboard
    background [SECONDS]                 send the app away and bring it back
    rotate portrait|landscape
    permission NAME allow|deny           Android, e.g. android.permission.CAMERA
    network on|off                       Android 11+; turns Wi-Fi and data on or off
    screenshot FILE
    stop

TARGET: "id=login", "a11y=Sign in", "text=Sign in" (Android), "label=Sign in" (iOS)
or "xpath=//...". A bare word means a11y. Needs Appium 2 or newer.
APPIUM_URL (default http://127.0.0.1:4723) is the server. The current session is
kept in .qa-mobile/session.json. Exit codes: 0 ok, 1 not found, 2 error.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

STATE = Path(os.environ.get("QA_MOBILE_DIR", "./.qa-mobile")) / "session.json"
ELEMENT = "element-6066-11e4-a52e-4f735466cecf"  # fixed key in the WebDriver standard


class DriverError(RuntimeError):
    def __init__(self, code: str, msg: str):
        super().__init__(msg)
        self.code = code


def server() -> str:
    return os.environ.get("APPIUM_URL", "http://127.0.0.1:4723").rstrip("/")


def call(method: str, url: str, body: dict | None = None, timeout: int = 60):
    data = json.dumps(body or {}).encode() if method == "POST" else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}").get("value")
    except urllib.error.HTTPError as e:
        try:
            v = json.loads(e.read()).get("value") or {}
        except (ValueError, AttributeError):
            v = {}
        raise DriverError(v.get("error", str(e.code)), (v.get("message") or f"HTTP {e.code}").splitlines()[0][:400]) from None
    except OSError as e:
        raise DriverError("unreachable", f"no answer from Appium at {server()} ({e}). Start it with: appium") from None


def state() -> dict:
    if not STATE.is_file():
        raise DriverError("no session", "no session: run start first")
    return json.loads(STATE.read_text(encoding="utf-8"))


def s(method: str, path: str, body: dict | None = None, timeout: int = 60):
    st = state()
    return call(method, f"{st['server']}/session/{st['id']}{path}", body, timeout)


def locator(target: str) -> dict:
    kind, _, v = target.partition("=")
    if kind not in ("id", "a11y", "text", "label", "xpath") or not v:
        kind, v = "a11y", target
    ios = state()["platform"] == "ios"
    if kind == "text" and not ios:
        return {"using": "-android uiautomator", "value": f"new UiSelector().text({json.dumps(v, ensure_ascii=False)})"}
    if kind in ("text", "label"):
        q = v.replace("\\", "\\\\").replace("'", "\\'")
        return {"using": "-ios predicate string", "value": f"label == '{q}' OR value == '{q}'"} if ios else \
            {"using": "accessibility id", "value": v}
    return {"using": {"id": "id", "a11y": "accessibility id", "xpath": "xpath"}[kind], "value": v}


def find(target: str) -> str:
    return s("POST", "/element", locator(target))[ELEMENT]


def script(name: str, args: dict):
    return s("POST", "/execute/sync", {"script": f"mobile: {name}", "args": [args]})


def version_of(exe: str, *args: str) -> str | None:
    p = shutil.which(exe)
    if not p:
        return None
    try:
        r = subprocess.run([p, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "found, but it does not run"
    return ((r.stdout or r.stderr).strip().splitlines() or ["?"])[0]


def cmd_doctor(_a) -> int:
    ok = True

    def line(good, name, detail):
        nonlocal ok
        ok = ok and good
        print(f"{'ok     ' if good else 'MISSING'} {name}: {detail}")
    v = version_of("appium", "--version")
    new = bool(v and re.match(r"[2-9]\.|\d\d", v))
    line(new, "Appium", v if new else f"{v} is too old: npm install -g appium@latest" if v else "npm install -g appium")
    if new:
        r = subprocess.run([shutil.which("appium"), "driver", "list", "--installed", "--json"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=120)
        m = re.search(r"\{.*\}", r.stdout, re.S)
        drivers = sorted(json.loads(m[0])) if m else []
        line(bool(drivers), "Drivers", ", ".join(drivers) or "appium driver install uiautomator2 (Android) or xcuitest (iOS)")
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    line(bool(sdk and Path(sdk).is_dir()), "Android SDK", (sdk if Path(sdk).is_dir() else f"ANDROID_HOME points to {sdk}, which does not exist")
         if sdk else "set ANDROID_HOME (Android Studio installs the SDK)")
    adb = shutil.which("adb") or shutil.which("adb", path=str(Path(sdk) / "platform-tools") if sdk else "")
    if adb:
        r = subprocess.run([adb, "devices"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        dev = [x.split("\t")[0] for x in r.stdout.splitlines()[1:] if x.endswith("\tdevice")]
        line(bool(dev), "Android device", ", ".join(dev) or "none connected: start an emulator, or allow USB debugging")
    else:
        line(False, "adb", "comes with the Android SDK platform-tools")
    print("note    iOS: " + (version_of("xcodebuild", "-version") or "Xcode was not found") if sys.platform == "darwin"
          else "note    iOS testing needs a Mac with Xcode")
    try:
        call("GET", f"{server()}/status", timeout=5)
        print(f"ok      Server: running at {server()}")
    except DriverError:
        print(f"note    Server: not running at {server()} (start it with: appium)")
    return 0 if ok else 1


def cmd_start(a) -> int:
    if STATE.is_file():
        raise DriverError("session", f"a session is already open ({STATE}): run stop first")
    if bool(a.app) == bool(a.app_id):
        raise DriverError("usage", "give either --app or --app-id")
    ios = a.platform == "ios"
    caps = {"platformName": "iOS" if ios else "Android", "appium:automationName": "XCUITest" if ios else "UiAutomator2",
            "appium:newCommandTimeout": 600, "appium:noReset": not a.reset}
    if a.app:
        if "://" not in a.app and not Path(a.app).exists():
            raise DriverError("usage", f"app not found: {a.app}")
        caps["appium:app"] = a.app if "://" in a.app else str(Path(a.app).resolve())
    else:
        caps["appium:bundleId" if ios else "appium:appPackage"] = a.app_id
    if a.activity:
        caps["appium:appActivity"] = a.activity
    if a.device:
        caps["appium:deviceName"] = a.device
    if a.udid:
        caps["appium:udid"] = a.udid
    for c in a.cap or []:
        k, _, v = c.partition("=")
        try:
            v = json.loads(v)
        except ValueError:
            pass
        caps[k if ":" in k or k in ("platformName", "browserName") else f"appium:{k}"] = v
    r = call("POST", f"{server()}/session", {"capabilities": {"alwaysMatch": caps, "firstMatch": [{}]}}, timeout=300)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    got = r.get("capabilities") or {}
    STATE.write_text(json.dumps({"id": r["sessionId"], "server": server(), "platform": a.platform}), encoding="utf-8")
    ver = got.get("platformVersion") or got.get("appium:platformVersion") or "?"
    print(f"started: {a.platform} {ver} on {got.get('deviceName') or got.get('appium:deviceName') or a.device or 'the default device'}")
    return 0


def cmd_stop(_a) -> int:
    try:
        s("DELETE", "")
    except DriverError as e:
        if e.code not in ("invalid session id", "unreachable", "404"):
            raise
        print(f"note: the session had already ended ({e})")
    STATE.unlink(missing_ok=True)
    print("stopped")
    return 0


def cmd_source(a) -> int:
    xml = s("GET", "/source")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(xml, encoding="utf-8")
    n = 0
    for e in ET.fromstring(xml.encode("utf-8")).iter():
        g = e.attrib.get
        if g("visible") == "false" or g("displayed") == "false":
            continue
        rid, label = g("resource-id"), g("content-desc") or g("label") or g("name")
        text = g("text") or g("value")
        if g("password") == "true" or e.tag.endswith("SecureTextField"):
            text = "(hidden)" if text else None
        acts = [k for k in ("clickable", "checked", "selected", "focused") if g(k) == "true"] + (["disabled"] if g("enabled") == "false" else [])
        if not (rid or label or text or "clickable" in acts):
            continue
        n += 1
        bits = [f'"{text}"' if text else "", f"a11y={label}" if label else "", f"id={rid}" if rid else "", " ".join(acts)]
        if "clickable" in acts and not label and not text and not any((c.get("text") or c.get("content-desc")) for c in e.iter()):
            bits.append("NO NAME for screen readers")
        print(f"{(g('class') or e.tag).split('.')[-1].replace('XCUIElementType', '')}: " + "  ".join(b for b in bits if b))
    print(f"{n} element(s)" + (f", saved: {a.out}" if a.out else ""))
    return 0


def cmd_wait(a) -> int:
    end = time.time() + a.timeout
    while True:
        try:
            find(a.target)
            there = True
        except DriverError as e:
            if e.code != "no such element":
                raise
            there = False
        if there != a.gone:
            print(f"{'gone' if a.gone else 'found'}: {a.target}")
            return 0
        if time.time() >= end:
            print(f"after {a.timeout:g}s still {'there' if a.gone else 'missing'}: {a.target}")
            return 1
        time.sleep(0.5)


def pointer(steps: list) -> None:
    s("POST", "/actions", {"actions": [{"type": "pointer", "id": "finger", "parameters": {"pointerType": "touch"}, "actions": steps}]})


def move(x: float, y: float, ms: int = 0) -> dict:
    return {"type": "pointerMove", "duration": ms, "x": int(x), "y": int(y), "origin": "viewport"}


def cmd_swipe(a) -> int:
    r = s("GET", "/window/rect")
    w, h = r["width"], r["height"]
    x1, y1, x2, y2 = {"up": (.5, .75, .5, .25), "down": (.5, .25, .5, .75), "left": (.85, .5, .15, .5), "right": (.15, .5, .85, .5)}[a.direction]
    pointer([move(w * x1, h * y1), {"type": "pointerDown", "button": 0}, {"type": "pause", "duration": 100},
             move(w * x2, h * y2, 500), {"type": "pointerUp", "button": 0}])
    print(f"swiped {a.direction}")
    return 0


def cmd_simple(a) -> int:
    c = a.cmd
    if c == "find":
        find(a.target)
        print(f"found: {a.target}")
    elif c == "tap":
        s("POST", f"/element/{find(a.target)}/click")
        print(f"tapped: {a.target}")
    elif c == "text":
        print(s("GET", f"/element/{find(a.target)}/text"))
    elif c == "type":
        if (a.value is None) == (a.env is None):
            raise DriverError("usage", "give a VALUE or --env NAME")
        if a.env and a.env not in os.environ:
            raise DriverError("usage", f"{a.env} is not set")
        el = find(a.target)
        s("POST", f"/element/{el}/clear")
        s("POST", f"/element/{el}/value", {"text": os.environ[a.env] if a.env else a.value})
        print(f"typed into {a.target}: " + (f"the value of {a.env}" if a.env else repr(a.value)))
    elif c == "longpress":
        r = s("GET", f"/element/{find(a.target)}/rect")
        pointer([move(r["x"] + r["width"] / 2, r["y"] + r["height"] / 2), {"type": "pointerDown", "button": 0},
                 {"type": "pause", "duration": 1200}, {"type": "pointerUp", "button": 0}])
        print(f"long-pressed: {a.target}")
    elif c == "back":
        s("POST", "/back")
        print("went back")
    elif c == "hide-keyboard":
        script("hideKeyboard", {})
        print("keyboard hidden")
    elif c == "background":
        script("backgroundApp", {"seconds": a.seconds})
        print(f"app was in the background for {a.seconds}s")
    elif c == "rotate":
        s("POST", "/orientation", {"orientation": a.to.upper()})
        print(f"rotated to {a.to}")
    elif c == "permission":
        if state()["platform"] == "ios":
            raise DriverError("usage", "on iOS answer the system dialog: wait for it and tap its button")
        script("changePermissions", {"permissions": a.name, "action": "grant" if a.to == "allow" else "revoke"})
        print(f"{a.name}: {a.to}")
    elif c == "network":
        if state()["platform"] == "ios":
            raise DriverError("usage", "not possible on iOS through Appium: use a real device's settings, or Network Link Conditioner")
        on = a.to == "on"
        script("setConnectivity", {"wifi": on, "data": on})
        print(f"Wi-Fi and data: {a.to}" + ("" if on else " (turn them on again when you finish)"))
    elif c == "screenshot":
        Path(a.file).parent.mkdir(parents=True, exist_ok=True)
        Path(a.file).write_bytes(base64.b64decode(s("GET", "/screenshot")))
        print(f"saved: {a.file}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    p = sub.add_parser("start")
    p.add_argument("--platform", choices=("android", "ios"), required=True)
    p.add_argument("--app", help="path or URL of the .apk / .ipa / .app")
    p.add_argument("--app-id", help="package name or bundle id of an installed app")
    p.add_argument("--activity")
    p.add_argument("--device")
    p.add_argument("--udid")
    p.add_argument("--cap", action="append", metavar="KEY=VALUE")
    p.add_argument("--reset", action="store_true", help="clear the app's data first")
    p.set_defaults(fn=cmd_start)
    sub.add_parser("stop").set_defaults(fn=cmd_stop)
    p = sub.add_parser("source")
    p.add_argument("--out")
    p.set_defaults(fn=cmd_source)
    p = sub.add_parser("wait")
    p.add_argument("target")
    p.add_argument("--timeout", type=float, default=15)
    p.add_argument("--gone", action="store_true")
    p.set_defaults(fn=cmd_wait)
    p = sub.add_parser("swipe")
    p.add_argument("direction", choices=("up", "down", "left", "right"))
    p.set_defaults(fn=cmd_swipe)
    for name in ("find", "tap", "text", "type", "longpress", "back", "hide-keyboard", "background", "rotate", "permission", "network", "screenshot"):
        p = sub.add_parser(name)
        p.set_defaults(fn=cmd_simple)
        if name in ("find", "tap", "text", "type", "longpress"):
            p.add_argument("target")
        if name == "type":
            p.add_argument("value", nargs="?")
            p.add_argument("--env", metavar="NAME")
        if name == "background":
            p.add_argument("seconds", type=int, nargs="?", default=5)
        if name == "rotate":
            p.add_argument("to", choices=("portrait", "landscape"))
        if name == "permission":
            p.add_argument("name")
            p.add_argument("to", choices=("allow", "deny"))
        if name == "network":
            p.add_argument("to", choices=("on", "off"))
        if name == "screenshot":
            p.add_argument("file")
    a = ap.parse_args()
    try:
        return a.fn(a)
    except DriverError as e:
        print(f"{'not found' if e.code == 'no such element' else 'ERROR'}: "
              f"{a.target if e.code == 'no such element' else e}", file=sys.stderr)
        return 1 if e.code == "no such element" else 2


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows defaults to a legacy code page
        _s.reconfigure(encoding="utf-8")
    sys.exit(main())
