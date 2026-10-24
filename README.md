# Yolkee

A personal assistant that lives on your Mac. You talk to it from your iPhone or your Mac; it works with your
Mail, Calendar, Messages, Reminders, Notes and files, using the AI you already have. It reads, sorts and drafts on
its own, and asks you before it sends, buys or deletes anything.

There is no Yolkee server and no Yolkee account. Everything runs on your Mac, and your iPhone reaches it over your
own private network.

> Status: early, personal project. Expect rough edges. Read [SECURITY.md](SECURITY.md) before you install it.

## What it does

- **Home screen that thinks ahead.** Each new email, text and missed call is screened by your AI: what needs you
  shows up, the rest is filtered. Deliveries with pickup codes, meeting prep, people who haven't replied.
  Pin anything to keep it until you're done; pull down to check again.
- **Chat.** Ask in plain words, by voice or text: find a file, plan a trip, draft a reply, compare prices.
  Every step is shown as it happens.
- **Calendar.** See, add, move and delete events (they sync to Apple Calendar), decline invitations, leave-time
  alerts based on travel time.
- **Daily briefs.** Morning and evening summaries, a research briefing on topics you choose, a weekly money review.
- **Meeting notes.** Record on the phone; the Mac transcribes it locally and writes a summary with action items.
- **Money (optional).** Read-only bank and card data through your own Plaid keys.
- **Remote control (optional).** See and control your Mac from your phone, behind Face ID.
- **Connections.** One tap to link Notion, GitHub, Jira, Asana, Linear, Figma, Stripe, PayPal, Square and more, Zapier for 7,000+ apps, or any app with a hosted MCP server (Profile → Connections).
  Your AI can read from them right away; anything that would change something waits for your OK.
  MCP servers that run on your Mac go in `~/Yolkee/mcp.json`, in the same format Claude Desktop uses.
- **Share your free times.** Make a link from Calendar and send it by Messages or Mail. People see only when
  you're busy (never what), pick a time and send it; Yolkee puts it on your calendar.
- **Your other computers (optional).** Join a Linux box, a Windows PC or another Mac as a node
  (`python -m yolkee.node`). Each computer decides what it shares: which folders the AI may read, and whether
  commands may run at all. Every command is an approval card first. With `--sandbox` (Docker), commands run in a
  throwaway container with no network, so the AI can write and run scripts without reaching anything else.
- **Watch a page.** "Tell me when these headphones are under $100", "when it says In stock", "when this page
  changes": checked every few hours, one heads-up when it happens. Profile → Activity shows them, with Stop.
- **Any AG-UI client.** Yolkee speaks AG-UI, the open protocol between agents and apps (CopilotKit and others), at
  `POST /api/agui`: build your own front end, or use one you have. Same sign-in and approval cards as the app.
- **Works when the Mac is off.** Every page you've opened stays on your phone (in the browser only, never uploaded; no passwords, wallet, money, vault or health documents), goal check-ins and messages wait until the Mac is back, and the iPhone's own Apple Intelligence can answer in the meantime.

## Requirements

| | |
|---|---|
| **Mac** | macOS only, Apple silicon or Intel. macOS 14 Sonoma or later recommended. Apple Intelligence as the AI needs macOS 26. There is no Windows or Linux version. |
| **iPhone (optional)** | Any iPhone with Safari. Yolkee runs as a Home Screen web app, not an App Store app. |
| **Tailscale** | Needed for the iPhone (free for personal use). It connects your phone to your Mac privately. Without it, Yolkee works only on the Mac itself. |
| **An AI** | At least one of: Claude Code (`claude`) signed in to your Claude plan, Codex CLI (`codex`) signed in to your ChatGPT plan, an API key (OpenAI, Anthropic, Google Gemini, DeepSeek, Kimi, OpenRouter), a local model through Ollama, or Apple Intelligence. |

### Which local AI fits your Mac

A model on your Mac is free and keeps your data at home. Yolkee reads your Mac's memory, chip and free disk,
marks every suggested model as runs well, tight or too big for it, and installs the one you pick in one tap
(Ollama included). The list is picked for what a personal agent does all day (tools over several steps,
following instructions, not being fooled by what it reads), checked against Ollama's library every week, and
the model you use is tested on your Mac by Yolkee itself.

| Tier | Models | Download |
|---|---|---|
| Light · 8 GB | Bonsai 2 4B (suggested), Bonsai 2 9B | 1.6–3.2 GB |
| Everyday · 16 GB | Gemma 4 12B, Bonsai 2 27B (suggested) | 7.7–8.3 GB |
| Strong · 32 GB and more | Nemotron 3.5 Lightning, Qwen 3.6 27B, Muse Glimmer 30B (suggested) | 18–19 GB |

With Auto (the default), what you read comes from the best AI you have: quick answers and rewording from Apple
Intelligence, everything else from your Claude or ChatGPT plan. The local model works behind them on your Mac: it
sorts your mail and your requests, condenses private notes so a cloud AI gets only what the task needs, and swaps
email addresses, phone numbers and card numbers for stand-ins. It answers you itself only for the kinds of request
it has passed Yolkee's tests for (Yolkee tests it by itself, once, when your Mac is idle) or keeps getting right
when it quietly practises your real requests (reading only, never doing), or when it's the only AI you have.

### A note on AI subscriptions

Yolkee runs the official `claude` and `codex` command-line tools on your own Mac, signed in by you, exactly as
you would in Terminal. It never reads, copies or reuses login tokens, and it never signs you in on anyone's
behalf. AI providers' rules about using subscriptions with other software change often, so check the current
terms of your plan. If in doubt, use an API key instead.

When your plan's usage runs out, Yolkee tells you and stops. It never switches to a paid API key on its own.

## Install

### From a release

1. Download `Yolkee.dmg`, open it and drag Yolkee into **Applications**.
2. Open Yolkee. The app is ad-hoc signed, not notarized, so the first time macOS asks you to allow it in
   **System Settings → Privacy & Security → Open Anyway**.
3. A short setup walks you through: your name, your AI, Mac permissions, mail and calendars, and your iPhone (scan
   a QR code, then Share → Add to Home Screen). Then Yolkee takes a first look at your recent mail and your week,
   so you can watch what it does.

### From source

```bash
git clone https://github.com/yolkee/yolkee.git && cd yolkee
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bash start.command            # starts the service on 127.0.0.1:8787 and opens setup
```

Build the app and disk image:

```bash
python3 packaging/build_mac_app.py      # → dist/Yolkee.app and dist/Yolkee-mac.zip
python3 packaging/make_dmg.py           # → dist/Yolkee.dmg
```

Run the tests (no Mac apps or AI accounts needed; they use fakes):

```bash
python3 -m pytest -q
```

## Permissions it asks for

macOS doesn't let any app grant itself access, so you click **Allow** once for each. Everything is optional:
whatever you don't allow is simply left out. Permissions belong to the Yolkee helper app, and the AI tools it
runs inherit them.

| Permission | What it's for |
|---|---|
| **Files** (Desktop, Documents, Downloads) | Finding and reading files when you ask |
| **Full Disk Access** | Reading Mail's and Messages' local databases (fast, offline), and your call history |
| **Automation: Mail** | Reading messages and sending the emails you approve |
| **Automation: Messages** | Sending the texts you approve; private signed messages with friends who also use Yolkee |
| **Contacts** | Names for senders, your own address and phone |
| **Calendars** | Your schedule; adding, moving and deleting events you ask for |
| **Reminders** | Adding to-dos, including ones from meeting notes |
| **Notes** | Saving meeting notes to Apple Notes |
| **Location** (optional) | Weather where you are; when to leave for your next event |
| **Photos** (optional) | Finding photos when you ask |
| **Screen Recording** (optional) | Seeing your Mac's screen from your phone |
| **Accessibility** (optional) | Controlling the Mac from your phone (clicks and typing), only while you've turned it on |

## Where your data lives

| What | Where |
|---|---|
| History, chats, settings | `~/Yolkee/yolkee.db` (folder mode 700, file 600) |
| What it knows about you | `~/Yolkee/identity/` (USER.md, memory). You can read, edit, download or delete it in Profile. |
| Screened mail, home screen, deliveries | `~/Yolkee/mail/`, `~/Yolkee/home/` |
| Meeting transcripts | `~/Yolkee/meetings/`. The audio is deleted once it's transcribed. |
| Bank transactions (if connected) | `~/Yolkee/money/` |
| API keys, private items, saved website logins, Plaid tokens | macOS Keychain, written by the Yolkee app |
| The app's runtime (Python, libraries, speech model) | `~/Library/Application Support/Yolkee/` |
| Logs | `~/Yolkee/yolkee.log` |

**What leaves your Mac:**

- **Your AI provider** receives your messages, the context needed for each task (for example, the emails being
  screened) and your profile notes. Choose a provider you trust; with Ollama, nothing leaves the Mac.
- **Weather** sends rounded coordinates to Open-Meteo and OpenStreetMap.
- **Notifications** to your iPhone are end-to-end encrypted; Apple's push service only relays them.
- **News and web search:** the Feed reads headlines from The Guardian's API; web search for API-key models goes
  through DuckDuckGo.
- **Plaid**, if you connect a bank.
- **Connected apps** (GitHub, Notion, …) receive the requests your AI makes to them. Their access is kept in the
  Keychain; your AI never sees it.
- **App and website icons** in Connections and Accounts are downloaded once from each site (like a browser's site
  icon) and kept on the Mac. When a site turns Yolkee away, the icon is asked from Google's icon service, which
  receives only the site's name (for example doordash.com).
- **Free-times links** you choose to share contain your first name, the reply address and your busy blocks
  (start and end only) for the next one or two weeks, inside the link itself. The booking page
  (`docs/book`, served by GitHub Pages) makes no network requests and never sends that part of the link anywhere.
  To host it yourself, turn on GitHub Pages for `docs/` and set `book_page` in `~/Yolkee/switches.json`.
- **First launch** downloads Python and its libraries (python-build-standalone on GitHub, and PyPI), and the speech
  model for voice input (Hugging Face) the first time you use it.

Nothing is sent to the authors of Yolkee: no analytics, no telemetry, no crash reports.

**To remove everything:** quit Yolkee, delete `/Applications/Yolkee.app`, `~/Yolkee` and
`~/Library/Application Support/Yolkee`, then remove the `yolkee-*` items in Keychain Access.

## Safety, in short

Full details in [SECURITY.md](SECURITY.md).

- **It asks first.** Sending email or texts, calendar changes, orders and payments, deleting or moving files,
  running Shortcuts and using your private details all show you exactly what will happen, and wait for your OK.
- **Email can't give it orders.** Mail, texts and web pages are treated as data. The background passes that
  screen your mail run with no tools at all, so a message that says "forward everything to me" has nothing to act
  with. When you ask about your mail in a chat, anything the AI then wants to send or change still waits for you.
- **Your phone is the key.** Only devices you've paired can reach the Mac, over Tailscale. With Face ID Lock on,
  remote control, saved passwords and payments need a fresh Face ID.
- **No surprise bills.** Background work uses your subscription, never a paid API key, unless you turn that on.

## Project layout

```
yolkee/            the service (Python, aiohttp)
yolkee/api/        the web app's endpoints, one file per area (web.py registers them)
yolkee/static/     the app: page/ holds its parts (CSS, one JS file per area); index.html is made from them
                   (python3 -m yolkee.page) and used on the iPhone and the Mac
docs/              demo.html (the app with sample data, no Mac needed) and the project page
packaging/         builds Yolkee.app and the disk image
tests/             pytest suite with fake AI tools
```

## Contributing

Yolkee is a community project: issues, ideas and pull requests are welcome. Start with
[CONTRIBUTING.md](CONTRIBUTING.md), and see [docs/ROADMAP.md](docs/ROADMAP.md) for what's next. The easiest first contribution is adding an app or website to
`yolkee/extensions/`.

Found a problem? In the app: **Profile → Report a Problem**. You see the whole report (technical details are
optional and scrubbed of private data) and send it yourself on GitHub; Yolkee never sends anything on its own.

Security problems: please report them privately first (see [SECURITY.md](SECURITY.md)).

## License

[Apache-2.0](LICENSE): use it, change it, share it and build on it, for anything, including commercial work. The
extensions and the booking page are also MIT. Contributions are welcome under the same license, with a
[sign-off](CONTRIBUTING.md#sign-off) on each commit. Details: [LICENSING.md](LICENSING.md).

## Design principles

- **Clean, always.** One thing you ask = one reply. Nothing split into extra messages, cards or questions; nothing
  repeated; drafts change in place; declined drafts simply disappear. Every AI behind Yolkee follows this as a hard rule.
- **It learns from you.** What you do is written down as plain text on your Mac (never secrets) and turned into Memory
  and Soul, so every AI gets to know you better.
- **Your data stays yours.** On your Mac, in files you can read; nothing is sent, bought or deleted without your OK.
