---
name: qa-mobile
description: >
  This skill should be used when the user wants a native or hybrid Android or
  iOS app tested - "test the Android app", "run this on the emulator", "test
  the APK", "check the iOS build", "deny the camera permission", "what happens
  when the app goes offline". Drives the app through Appium and records
  evidence. For a website at phone width use qa-visual or qa-test-ui.
metadata:
  version: "0.1.0"
---

# Mobile app test

Script: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/qa_mobile.py"` (`$MB`; `--help`
lists every command). It needs Appium 2 or newer and a device or emulator. iOS
needs a Mac with Xcode.

## 1. Set up

Run `$MB doctor` and go through what is missing with the user. Ask before
installing anything: the Android SDK is several gigabytes. Start `appium` in the
background, then:

```bash
$MB start --platform android --app builds/app-staging.apk --device emulator-5554
$MB start --platform ios --app-id com.example.app --udid <id>
```

Use a test device. `--reset` clears the app's data, so ask first when the device
is someone's own phone. Never use a production account.

## 2. Look, act, look again

```bash
OUT=qa-results/m-tc-01
$MB source --out $OUT/01.xml           # what is on the screen, with ids and labels
$MB type id=com.example:id/email "qa@example.com"
$MB type id=com.example:id/password --env QA_PASSWORD
$MB tap "a11y=Sign in"
$MB wait "text=Orders" --timeout 20
$MB screenshot $OUT/02-orders.png
```

- Choose targets in this order: `a11y`, `id`, `text` / `label`, `xpath` last.
- Wait for a condition, never for a fixed time.
- Record steps and checks with qa-agent's `qa_record.py`, as in **qa-test-ui**.
  Put the device in the title or `--browser` ("Pixel 7, Android 15"), pass the
  screenshot, and pass the saved `.xml` as `--snapshot`.

## 3. What is special about mobile

After the normal path works, test the ones that fit the feature:

| Area | Try |
| --- | --- |
| Permissions | Deny, allow, "only this time", take it away in settings, then use the feature |
| Network | `network off` in the middle of saving, then on. Is anything lost or sent twice? |
| Interruptions | `background 30` during a form, a call or alarm, screen lock, low battery |
| Lifecycle | Swipe the app away and reopen, open from a notification, open a deep link |
| Screen | `rotate`, small phone, tablet, largest text size, dark mode, keyboard over a field |
| Gestures | `swipe`, `longpress`, pull to refresh, double tap, the Back button on every screen |
| Install | Fresh install, update over the previous version with data in it |
| Screen readers | `source` prints "NO NAME" for controls TalkBack cannot announce |

An emulator is not enough for the camera, push messages, biometrics, battery or
real speed. List those as not tested unless a real device was used.

## 4. Finish

Turn the network and permissions back to how they were, run `$MB stop`, and stop
the Appium server if you started it. Report the device, OS version, app build,
results and what was not tested. Offer **qa-bug** for each defect; a mobile bug
needs the device, OS and build.
