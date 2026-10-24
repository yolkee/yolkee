# Yolkee for iPhone

The same app as the Home Screen version, as a real iPhone app, so it keeps working when your Mac is off.

## What it adds

| | Home Screen app | iPhone app |
|---|---|---|
| Pages with the Mac off | What this browser kept | Everything, kept by the app (main pages refreshed every time it opens) |
| AI with the Mac off | Shortcut + paste the answer | Apple Intelligence on the iPhone, answer in place |
| Goal reminders | Sent by the Mac | Scheduled on the iPhone: on time even with the Mac off |
| Home Screen icon | Fixed | Follows Yolkee's color |
| Links to Phone, Mail, Maps | Through Safari | Straight to the app |

What stays on the Mac: reading new mail and texts, sending, ordering, browsing for you. With the Mac off those wait.
Nothing is uploaded anywhere. What the app keeps lives in its own protected folder on the phone. It never keeps
passwords, wallet, money, the private-info vault, health documents or approvals.

## Run it on your iPhone

1. Install **Xcode** from the Mac App Store.
2. Open `ios/Yolkee.xcodeproj`.
3. Click **Yolkee** (blue icon, top left) → **Signing & Capabilities** → **Team**: pick your Apple Developer account.
4. Plug in your iPhone (or pick it from the device menu at the top) and press **Run** (▶).
   First time only: on the iPhone, **Settings → Privacy & Security → Developer Mode → On**, and trust the app if asked.
5. On the iPhone: tap **Scan the Code**. On the Mac: Yolkee → Profile → Devices → show the code for a new phone.

The iPhone needs Tailscale on (same as the Home Screen app).

## How it works

- `SchemeHandler.swift` — the web app runs at `yolkee://app/`. Its requests go to the Mac over the private link;
  answers for pages are kept on the phone and served when the Mac can't be reached (marked `X-Yolkee-Saved`, so
  the page says "Mac offline · showing what this phone saved …").
- `Shell.swift` — the web view and the bridge: live updates (the page's EventSource is kept by the app), on-device AI,
  links to other apps, the icon color.
- `OnDeviceAI.swift` — Apple's Foundation Models (iOS 26+). Never falls back to a paid service.
- `Reminders.swift` — goal reminders as local notifications, rebuilt whenever Goals loads.
- `Store.swift` — the kept pages (Application Support, iOS file protection).
- `PairView.swift` — first run: scan the Mac's code.
- `Web/` — a copy of the web app for the very first launch; after that the app uses the newest copy from your Mac.
  `tests/test_ios.py` checks the copy matches `yolkee/static/index.html`.

## Next

1. Health, Calendar and Reminders read on the iPhone itself (HealthKit, EventKit): today's numbers and schedule with the Mac off.
2. Notifications from the Mac through Apple's push service (new important mail, approvals), end-to-end encrypted.
3. iCloud (your private database, end-to-end encrypted) as the meeting point: the Mac leaves the latest of everything
   there, so a new phone or an iPad has it all without the Mac being on.
4. Face ID to open the app (the Mac's lock, done natively).
5. TestFlight, then the App Store.
