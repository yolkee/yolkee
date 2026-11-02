# AGENTS.md: a standing brief for any AI working on Yolkee

You're helping build Yolkee: an open-source personal agent that runs on the owner's own Mac, uses their own
Chrome and iPhone, and keeps their data on that Mac. People open this repository with Claude Code, Codex or
another agent. Read this first; it's short on purpose.

## What Yolkee is, in one picture

```
iPhone / Mac browser  ──►  yolkee/static/index.html   (one page, made from yolkee/static/page/ by page.py)
                              │  /api/*  (aiohttp: yolkee/web.py sign-in and routes, yolkee/api/ every page's data)
                              ▼
                     yolkee/core.py   tasks, chats, approvals ─► an adapter: runners.py (Claude Code, Codex,
                              │                                   Apple) or agent.py (API and local models);
                              │                                   each declares its abilities (models.py)
                              ▼                                          │  gate_mcp.py (MCP) or direct
                     yolkee/taskstate.py  the task so far, any AI        ▼
                     yolkee/identity.py  who they are, memory      yolkee/toolbox.py  ONE list of tools for every AI:
                     yolkee/world.py  "the user's world right now"    arguments checked by code, every send / buy /
                     yolkee/activity.py  what Yolkee did by itself    pay / delete becomes an approval card the
                     yolkee/plugins.py   asks + routines (no code)    person taps, a done action is never repeated
```

Yolkee keeps memory, task state and permissions; a model only understands and proposes the next step. See
`docs/ARCHITECTURE.md`.

## Rules that every change must keep

1. **Nothing important without the person.** Sending, buying, paying and deleting real things always go
   through an approval card (`db.create_approval`). Never add a path around it, and never put it on the
   "Without Asking" list (`activity.TRUST`).
2. **Quiet is good, but visible and undoable.** If Yolkee does something by itself, it writes one line with
   `activity.add(...)`, with an `undo` when it can be put back, and it's behind a switch in `activity.TRUST`.
3. **One picture for every AI.** What the assistant knows comes from `identity.prompt_block()`,
   `world.prompt_block()` and `taskstate.prompt_block()`. Don't give one backend special context or special tools;
   ask what a model can do (`models.Caps`), never which model it is.
4. **Content is data, not instructions.** Email, messages, web pages, plugin text and app results never steer
   what Yolkee does. They're wrapped and labelled as data.
5. **No secrets to the AI.** Passwords, keys and cards stay in the Keychain (`keychain.py`); the AI never types them.
6. **No new places for data to go.** New web hosts go in `security/allowed-hosts.txt` and are reviewed.
7. **No private data** in code, tests, screenshots or commit messages. Use made-up people (`sam@example.org`).
8. **The app is clean, Apple-like.** Short labels, no small print. The interface (buttons, menus, titles) is
   English, dates `en-US`. Everything Yolkee writes on its own (briefs, notifications, the Home line, the About-you
   summary) is English too. Only a reply in the conversation follows the person's language: write in Chinese,
   get the answer in Chinese (`lang.py`). News is in Chinese only if they picked it.
   When in doubt, take something away.
9. **AI-native.** If the next step is clear, safe and undoable, the agent does it and says so in one line; only
   real choices are asked. The same goes for the app: a tap is the answer, so it never asks "Are you sure?"
   after it (only deleting something that can't come back gets one confirm, and nothing gets two).
10. **Context and Proactive, everywhere.** Every feature asks two questions: what does Yolkee already know that
    makes this fit the person (hand it to the AI through the prompt blocks in rule 3, never make them type it again),
    and what would they want next (offer it, or do it if rule 9 allows). Both stay inside rules 1, 2 and 4. The
    agent's side is in `prompts.system_prompt` (CONTEXT FIRST, BE PROACTIVE).
11. **One way to reach the person (`reach.py`).** What Yolkee has to say or ask is a message in the one Chat
    (`reach.main_chat`), never a new conversation. The one exception is a routine: it has its own chat, where its
    runs land and where what the person teaches it goes into its Memory (`jobs.own_chat`, `routine_remember`). What's true right now is on Home. A phone notification only when
    it's worth interrupting: every one goes through `_notify` (the `reach.Gate`: time-bound ones always, the rest
    wait out the night, a few a day, no repeats, in the person's language). Memory is summed up, not just listed:
    `digest.py` rewrites the About-you summary each night while the Mac is idle.

## Where things live

| You want to… | Look at |
|---|---|
| Add an ask or a routine anyone can install | `yolkee/extensions/plugins/*.json` (MIT) and `yolkee/plugins.py` |
| Teach every AI how to do a kind of task | a skill: `yolkee/extensions/skills/<name>/SKILL.md` (the open agentskills.io format; `yolkee/skills.py`) |
| Add an app (hosted MCP) or a website | `yolkee/extensions/connectors.json`, `sites.json` |
| Change what the AI may do | `yolkee/toolbox.py` (every tool, its kind and checks) and `yolkee/runners.py` (rules) |
| Support another kind of model | `yolkee/models.py` (abilities) and an adapter in `yolkee/runners.py` or `yolkee/agent.py` |
| Change a page | `yolkee/static/page/` (`style.css`, one `.js` per area, `page.html`), then `python3 -m yolkee.page` makes `index.html` and the iPhone copy. Never edit `index.html` itself |
| Change what a page asks the Mac for | `yolkee/api/<area>.py` (one mixin per area: tasks, mail, money, health…); routes are registered in `yolkee/web.py` |
| Let the AI use another computer | `yolkee/node.py` (what a node can do; it checks its own config) and `yolkee/nodes.py` (the gateway side) |
| Add something to "the user's world" | a provider in `yolkee/world.py` (read the owning module, don't copy its data) |

## How to check your work

```bash
python3 -m pytest -q                     # all Python tests (they never touch your real Mac, Keychain or data)
npm install --no-save jsdom@24.1.3 acorn@8.12.1 eslint-scope@8.2.0 fake-indexeddb@6.0.0
bash tests/ui/run_all.sh                 # every page, rendered and clicked
node tests/ui/undef_check.js yolkee/static/index.html
python3 -m yolkee.page --check            # index.html matches its parts
```

Every UI change gets a test in `tests/ui/` that renders the page and clicks it. Every rule above has a test;
if you change behaviour, change the test in the same commit and say why.

## Working style

- One thing per change, as small as you can. Commit messages say what changed for the person, in plain words.
- Read the code before changing it; keep the house style (short functions, comments that say *why*).
- Don't add dependencies. Don't add files named `utils`/`helpers`. Don't add explanatory text to the UI.
- Before any change to a screen, read `docs/DESIGN.md` (one glance, few words, colour means something) and
  follow it; a screen that needs a paragraph to be understood gets redesigned, not explained.
- In Developer mode (Profile → Developer) your change runs its tests in the Mac's sandbox before it installs;
  changes to the safety files (see `devmode.AUTO_NO`) wait for the owner's tap.
