# Privacy: permissions and your data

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
  (start and end only) for the time the link covers (a week up to a year), inside the link itself. The booking page
  (`docs/book`, served by GitHub Pages) makes no network requests and never sends that part of the link anywhere.
  To host it yourself, turn on GitHub Pages for `docs/` and set `book_page` in `~/Yolkee/switches.json`.
- **First launch** downloads Python and its libraries (python-build-standalone on GitHub, and PyPI), and the speech
  model for voice input (Hugging Face) the first time you use it.

Nothing is sent to the authors of Yolkee: no analytics, no telemetry, no crash reports.

**To start over on this Mac:** Settings → your Mac → **Start Over on This Mac** (at the Mac, with Touch ID).
It removes Yolkee's Keychain items, moves `~/Yolkee` to the Trash, resets the macOS permissions given to Yolkee and
restarts into setup. The app and its runtime stay.

**To remove everything:** stop the background service (`launchctl bootout gui/$(id -u)/com.yolkee.agent`, then
delete `~/Library/LaunchAgents/com.yolkee.agent.plist`; Quit in the menu closes only the window), delete `/Applications/Yolkee.app`, `~/Yolkee` and
`~/Library/Application Support/Yolkee`, then remove the `yolkee-*` items in Keychain Access.
