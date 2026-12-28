# qa-mobile

Tests native and hybrid Android and iOS apps through Appium. For a website at
phone width use `qa-visual` or `qa-test-ui`.

> **New:** the client was tested against a mock Appium server, not yet on a real
> device or emulator. Please report anything that behaves differently.

## Install

```
/plugin install qa-mobile@qa-tools
```

Restart Claude Code so the skills load.

## Skills

| Skill | Say | Produces |
| --- | --- | --- |
| `qa-mobile` | "test the Android app", "deny the camera permission", "what happens offline?" | Recorded steps and checks with screenshots and screen contents |

## Requirements

- **qa-agent**, for recording. Python 3.8+.
- Appium 2 or newer with the `uiautomator2` (Android) or `xcuitest` (iOS) driver.
- Android SDK and an emulator or device; for iOS, a Mac with Xcode.

`qa_mobile.py doctor` lists what is missing.

## Files

| File | Purpose |
| --- | --- |
| `scripts/qa_mobile.py` | Appium client; `--help` lists every command |

Add `.qa-mobile/` to `.gitignore`.

## Safety

- Passwords are typed with `--env NAME`, so they do not appear in the log.
- App data is cleared only with `--reset`, and only after asking on a personal
  device.
- Network and permissions are put back at the end.
