# Roadmap

Yolkee aims to be the open personal agent that lives on computers you already own: your Mac as the gateway, your
other computers as nodes, any AI you choose, and nothing important done without you. This page says what's done,
what's next, and how the bigger pieces are meant to fit, so contributors can pick one up.

## Done

| | What | Where |
|---|---|---|
| ✅ | One tool list for every AI, approval cards bound to a hash of their content, no repeats across models | `toolbox.py`, `db.py` |
| ✅ | Any model: Claude Code, Codex, API keys, Ollama, Apple Intelligence, chosen by test results | `runners.py`, `agent.py`, `route.py`, `evals.py` |
| ✅ | Memory as files with provenance, in two tiers (newest in the rules, older recalled by relevance) | `identity.py` |
| ✅ | Stand-ins for identifiers and your own details for cloud models | `masks.py`, `privacy.py` |
| ✅ | Skills in the open `SKILL.md` format (agentskills.io), bundled and your own, with a switch each in Profile | `skills.py`, `extensions/skills/` |
| ✅ | MCP: hosted servers (OAuth, tokens) and servers on your Mac over stdio (`~/Yolkee/mcp.json`) | `connectors.py` |
| ✅ | Requests survive a restart: waiting ones run afterwards, running ones can be continued | `db.py`, `core.py` |
| ✅ | Every AI hears how each card ended (done, turned down, failed and why) on the next turn | `taskstate.py` |
| ✅ | Your other computers as nodes: join with a one-time code, each decides what it shares and allows | `nodes.py`, `node.py` |
| ✅ | Helpers: independent parts of a request at the same time, read-only | `core.delegate`, `toolbox.delegate` |
| ✅ | Small files to work in: the web app's endpoints by area (`yolkee/api/`), the page in parts (`yolkee/static/page/`) | `web.py`, `page.py` |
| ✅ | Any AG-UI client can talk to Yolkee (`/api/agui`), events checked against the official models | `api/agui.py` |
| ✅ | A send that timed out is "Not Sure It Went", never retried by itself | `core.py` |
| ✅ | Sandboxed computers: commands in a throwaway container with no network | `node.py`, `packaging/sandbox/` |
| ✅ | Watch a page for a price, some words or any change | `watch.py` |
| ✅ | Five-minute links to one file, for the iPhone's own viewer | `api/tasks.py` |
| ✅ | Overnight memory tidying: repeats merge, nothing made up, Undo | `night.py` |
| ✅ | Learning without training: lessons from your approvals, local practice runs | `experience.py`, `practice.py` |

## Next (good places to help)

1. **Nodes, part two.** Screen and input on a node (computer use with the same Face ID and banner rules as Remote
   Control), a browser on a node, Apple apps on a second Mac (`apple_tools` behind a node capability), and a node
   that starts at login on each OS (launchd, systemd user unit, Windows Task Scheduler).
2. **Skills, part two.** Offer a skill made from a request that went well (the steps, never what they returned),
   shown to you as a draft you keep or discard; installing a skill from a link, with its text shown first.
3. **Windows and Linux as the gateway.** The core (`core.py`, `toolbox.py`, `runners.py`, `agent.py`) has few
   Mac-only parts; the Apple apps, Keychain, sandbox and packaging do. Each needs a counterpart behind the same
   function names (Secret Service / Credential Manager for keys, bubblewrap / AppContainer for the sandbox).

4. **Leases for requests.** When the gateway runs as more than one process (or on a server), a request is claimed
   with a lease that's renewed while it runs, so another process can pick up one whose process died, instead of
   waiting for the next start.

## Helpers (subagents)

Some requests are several independent jobs: compare flights and hotels, check three people's calendars, read five
pages. The AI calls `delegate(jobs)` (2 to 5 one-sentence jobs) and gets the answers back, written as data.

- **Read-only, enforced in code.** A helper is a task with source `helper`; `toolbox.call` refuses it every tool
  that isn't a read (sending, adding, buying, the browser, memory), whichever AI runs it. What a helper thinks should
  be done goes back to the request, which makes the one approval card.
- **Their own pool.** Helpers skip the queue (the request holds a lane while it waits), three at a time, four minutes
  each, and stop when the request is cancelled. A helper can't make helpers.
- **Same picture, less of it.** A helper gets its job, the request's goal and the user's memory under the same
  privacy rules and stand-ins; never the conversation, and never the request's own session. If it read private
  data, the request becomes careful too.
- **Next:** helpers on different AIs (a quick local one for lookups), a helper that may use the browser to read,
  and helpers shown under their request in the chat.

## Teams (design first, not built yet)

The idea: a company runs one main computer (the "central brain"). Everyone claims their own bot, which links to it,
and what one person's bot works out can help the others. Because this puts several people's work in one place, the
rules come before the code:

- **One person, one scoped token.** Every request is stamped with who it came from when it arrives; handlers read
  that stamp and never re-check. Removing a person revokes their devices at once.
- **Default-deny.** Each endpoint is listed as *own* (only your things), *filtered* (a view of shared things) or
  *scoped* (this one share). An endpoint that isn't listed is refused.
- **Nothing is shared by accident.** A bot may *propose* "how I solved this" as a skill (SKILL.md); the person
  approves it, with private details stripped, before it enters the shared pool. Memory and chats stay per person.
- **Say who asked.** When a teammate's request runs through a shared bot, what the bot writes says "asked by X".
- **Admin policy, read-only.** A policy file set by the admin (who may join, what bots may do), which fails closed
  if it is malformed.
- **Say what is enforced and what is only advice.** The docs list which limits the code enforces and which are just
  instructions to the AI, and we never describe the second kind as security.
- **Per-device revocable links** for phone and other computers, with a list and a Revoke button, expiring pairing
  links, and a refusal of public addresses by default (already: no Funnel).

These ideas come from studying Orca's team-sharing design (MIT); we use the ideas, not its code.

## Release and community (after the repository is public)

- GitHub Releases as the main download, with yolkee.dev as the mirror and update feed.
- A Homebrew cask (`brew install --cask yolkee`) bumped automatically after each release.
- A downloads badge in the README, and an opt-in nightly channel in the updater.
- Signed and notarized builds once there is an organization Apple account (today's builds are unsigned, so the
  first open needs System Settings → Privacy & Security → Open Anyway).

## How we decide

The rules in `AGENTS.md` come first: nothing important without the person, content is data, no secrets to the AI,
one picture for every AI. A feature that needs an exception to one of them gets redesigned. Small pull requests,
one thing each, with a test that shows the behaviour.
