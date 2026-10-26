<h1 align="center">
  <a href="https://yolkee.dev"><img src="yolkee/static/icon-192.png" alt="Yolkee" width="64" valign="middle" /></a> Yolkee
</h1>

<p align="center">
  <a href="https://github.com/yolkee/yolkee"><img src="https://img.shields.io/github/stars/yolkee/yolkee?style=flat&amp;label=%E2%98%85&amp;color=F5A623" alt="GitHub stars" /></a>
  <a href="https://github.com/yolkee/yolkee/releases"><img src="https://img.shields.io/github/v/release/yolkee/yolkee?style=flat&amp;color=F5A623&amp;label=release" alt="Latest release" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-F5A623?style=flat" alt="License: Apache-2.0" /></a>
  <img src="https://img.shields.io/badge/macOS%20%C2%B7%20iPhone-4493F8?style=flat" alt="Runs on macOS, answers on iPhone" />
  <img src="https://img.shields.io/badge/telemetry-none-2EA44F?style=flat" alt="No telemetry" />
</p>

<p align="center">
  <sub>English · <a href="docs/readme/README.zh-CN.md">中文</a></sub>
</p>

<p align="center">
  <strong>The AI agent that runs on your Mac.</strong><br/>
  It works in your own Chrome, with your mail, calendar and files, using the AI you already have.<br/>
  Ask from your iPhone. Your data stays home.
</p>

<h3 align="center"><a href="https://github.com/yolkee/yolkee/releases/latest/download/Yolkee.dmg"><ins>Download for Mac</ins></a> · <a href="https://yolkee.dev">yolkee.dev</a></h3>

<p align="center">
  <img src="docs/assets/readme/hero.jpg" alt="Yolkee on iPhone: the Home screen, a chat with an approval card, and today's health" width="960" />
</p>

## Not another cloud agent

Yolkee works where your logins, files and AI already live.

| | **Yolkee** | Cloud agents |
|---|---|---|
| Runs on | Your Mac | Their servers |
| Browser | Your own Chrome, signed in | A fresh one, signed out |
| Your data | Stays on your Mac | Uploaded to them |
| The AI | The one you already have, or a free one on your Mac | A new subscription |
| Code | Open source | Closed |

## Features

<table>
<tr>
<td width="50%" valign="middle">

### It knows your day before you ask

Each new email, text and missed call is screened by your AI. What needs you shows up on Home with the next step
ready: a draft reply, a pickup code, the Zoom link. The rest is sorted away.

</td>
<td width="50%"><img src="docs/assets/readme/home.jpg" alt="Yolkee Home screen" width="100%" /></td>
</tr>
<tr>
<td width="50%" valign="middle">

### It does the work. You make the final call.

Ask in plain words, by voice or text: plan a dinner, compare prices, reply to a thread. Every step shows as it
happens, in your own signed-in Chrome. Nothing is sent, bought, paid or deleted until you tap OK.

</td>
<td width="50%"><img src="docs/assets/readme/chat.jpg" alt="A chat with an approval card for sending an email" width="100%" /></td>
</tr>
<tr>
<td width="50%" valign="middle">

### A morning letter, and a show to listen to

When you wake up: how you slept, what today holds, the news worth knowing, written warmly. A two-host news
podcast made overnight, as long as you like, in natural voices that run on your Mac.

</td>
<td width="50%"><img src="docs/assets/readme/news.jpg" alt="Morning Show player and news briefing" width="100%" /></td>
</tr>
<tr>
<td width="50%" valign="middle">

### Calendar with the links pulled out

Add, move and decline events (they sync to Apple Calendar). Join links, dial-ins, addresses and tracking numbers
are found in invites and emails, so every one is a single tap. Leave-by alerts from live traffic.

</td>
<td width="50%"><img src="docs/assets/readme/calendar.jpg" alt="Calendar with a Join button on a meeting" width="100%" /></td>
</tr>
<tr>
<td width="50%" valign="middle">

### Health from your ring, live

Connect Oura or WHOOP in one tap, or import Apple Health. Today's readiness, sleep and heart rate as charts that
keep themselves up to date, advice for the day in the morning and a wind-down before bed.

</td>
<td width="50%"><img src="docs/assets/readme/health.jpg" alt="Health Today with readiness, sleep and heart rate" width="100%" /></td>
</tr>
<tr>
<td width="50%" valign="middle">

### Deliveries, tracked for you

Orders and packages from your mail in one list. Swipe to say it arrived, or that it didn't, and Yolkee writes to
the store for you.

</td>
<td width="50%"><img src="docs/assets/readme/shopping.jpg" alt="Shopping with a package out for delivery" width="100%" /></td>
</tr>
<tr>
<td width="50%" valign="middle">

### Tasks that keep going

"Check this page every morning", "tell me when it's under $100". Repeating tasks run on your Mac and only speak
up when there's something new.

</td>
<td width="50%"><img src="docs/assets/readme/tasks.jpg" alt="Tasks: working now and keeps going" width="100%" /></td>
</tr>
</table>

**Also in the box:**

- **Meeting notes.** Record on the phone; the Mac transcribes it locally and writes a summary with to-dos.
- **Money (optional).** Read-only bank and card data through your own Plaid keys. It never moves money.
- **An Agent Card.** Give Yolkee its own card with a per-purchase and monthly limit, for the shopping you let it do.
- **Take Over.** Watch the agent's Chrome from your phone and take the wheel when a site needs you.
- **Connections.** Notion, GitHub, Linear, Stripe and more in one tap, Zapier for 7,000+ apps, any MCP server.
- **Share your free times.** A link that shows when you're busy (never what); people pick a time.
- **Your other computers.** Join a Linux box, a Windows PC or another Mac as a node, with a Docker sandbox.
- **Works when the Mac is off.** Pages you opened stay on your phone; messages wait until the Mac is back.
- **AG-UI.** Bring your own front end at `POST /api/agui`, with the same sign-in and approval cards.

### Friends: your Yolkee works it out with theirs

Plans, gifts and favours between friends happen over iMessage, Yolkee to Yolkee. You just say yes.

- Only friends you add, checked by their key
- Shares when you're free, never what you're doing
- Nothing is booked until you both say yes
- No server in between

---

## Works with the AI you already have

<p>
  <kbd><img src="https://www.google.com/s2/favicons?domain=claude.ai&sz=64" alt="" width="16" valign="middle" /> Claude Code</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=openai.com&sz=64" alt="" width="16" valign="middle" /> Codex</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=apple.com&sz=64" alt="" width="16" valign="middle" /> Apple Intelligence</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=ollama.com&sz=64" alt="" width="16" valign="middle" /> Ollama</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=anthropic.com&sz=64" alt="" width="16" valign="middle" /> Anthropic API</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=openai.com&sz=64" alt="" width="16" valign="middle" /> OpenAI API</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=gemini.google.com&sz=64" alt="" width="16" valign="middle" /> Gemini</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=deepseek.com&sz=64" alt="" width="16" valign="middle" /> DeepSeek</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=moonshot.cn&sz=64" alt="" width="16" valign="middle" /> Kimi</kbd> &nbsp;
  <kbd><img src="https://www.google.com/s2/favicons?domain=openrouter.ai&sz=64" alt="" width="16" valign="middle" /> OpenRouter</kbd>
</p>

Your Claude or ChatGPT plan, an API key, or a free model on your Mac. Yolkee checks what your Mac can run and
installs a local model in one tap. A local model also works behind the cloud AI, swapping your email addresses,
phone numbers and card numbers for stand-ins before anything leaves the Mac. More in [docs/AI.md](docs/AI.md).

---

## Hatch your own

**Mac:** macOS 14 or later, Apple silicon or Intel, with Google Chrome. **iPhone (optional):** Safari, and
[Tailscale](https://tailscale.com) (free) so the phone reaches your Mac privately.

1. **[Download Yolkee.dmg](https://github.com/yolkee/yolkee/releases/latest/download/Yolkee.dmg)**, open it and drag
   Yolkee into **Applications**.
2. Open Yolkee. Until releases are notarized, macOS asks the first time: **System Settings → Privacy & Security →
   Open Anyway**.
3. A short setup: your name, your AI, Mac permissions, mail and calendars. To add your iPhone, scan the QR code,
   then Share → Add to Home Screen.

**From source:**

```bash
git clone https://github.com/yolkee/yolkee.git && cd yolkee
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bash start.command            # the service on 127.0.0.1:8787, and setup
```

---

## Your data stays on your Mac

- **No Yolkee server, no account.** Everything runs on your Mac. Your iPhone reaches it over your own private
  network, encrypted end to end.
- **No analytics, no telemetry, no crash reports.** Nothing is sent to the authors.
- **It asks first.** Sending, buying, paying and deleting each show you exactly what will happen and wait for you.
- **Email can't give it orders.** Mail, texts and web pages are data, never instructions. The passes that screen your
  mail run with no tools at all.
- **Your phone is the key.** Only paired devices reach the Mac. Payments and remote control can need Face ID.

What each permission is for, where every file lives and exactly what leaves your Mac: [docs/PRIVACY.md](docs/PRIVACY.md).
How it's protected: [SECURITY.md](SECURITY.md).

---

## Roadmap

| Now | Next | Later |
|---|---|---|
| **First public release:** Mac, iPhone and Chrome | **More skills:** add-ons made by the community | **All your computers:** Windows and Linux, too |

The details are in [docs/ROADMAP.md](docs/ROADMAP.md). Ideas are welcome in [issues](https://github.com/yolkee/yolkee/issues).

## Community & support

- **Ideas and bugs:** [open an issue](https://github.com/yolkee/yolkee/issues), or in the app: **Profile → Report a
  Problem** (you see the whole report and send it yourself).
- **Security problems:** please report them privately first, see [SECURITY.md](SECURITY.md).
- **Show support:** star this repo to follow along.

## Developing

Want to contribute? Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](docs/ROADMAP.md). The easiest
first contribution is an app or website in `yolkee/extensions/`.

```
yolkee/            the service (Python, aiohttp)
yolkee/api/        the app's endpoints, one file per area
yolkee/static/     the app: page/ holds its parts; index.html is built from them (python3 -m yolkee.page)
packaging/         builds Yolkee.app and the disk image
tests/             pytest with fake AI tools: python3 -m pytest -q
```

<a href="https://github.com/yolkee/yolkee/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=yolkee/yolkee" alt="Yolkee contributors" />
</a>

<p align="center">
  <a href="https://star-history.com/#yolkee/yolkee&Date"><img src="https://api.star-history.com/svg?repos=yolkee/yolkee&type=Date" alt="Star history for yolkee/yolkee" width="720" /></a>
</p>

## License

Free and open source under [Apache-2.0](LICENSE): use it, change it, share it and build on it, including
commercially. The extensions and the booking page are also MIT. Contributions come in under the same license with a
[sign-off](CONTRIBUTING.md#sign-off). Details: [LICENSING.md](LICENSING.md).

<sub>Yolkee is an independent open-source project, not affiliated with Apple, Anthropic, OpenAI or Google. Product
names are trademarks of their owners.</sub>
