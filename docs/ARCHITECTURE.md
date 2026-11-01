# How Yolkee works with any AI

Yolkee keeps the memory, the task's state and the permissions. A model only understands the request and
proposes the next step. Changing the model changes the thinking, not the agent: the same tools, the same rules,
the same memory, the same record of what was already done.

## Two ideas in every part: Context and Proactive

- **Context.** No AI starts from zero. Before it answers, Yolkee hands it the user's world: memory (`identity.py`),
  what's open right now (`world.py`), what it already filed away that bears on the request (`context.py`) and the
  task so far (`taskstate.py`). The rules tell it to start from that, connect it, and ask only for what's missing.
- **Proactive.** Yolkee thinks one step ahead. On Home it offers what's next before you ask (`suggest.py`), it keeps
  watch when idle (`mailwatch.py`, `followups.py`, `briefing.py`), and in a chat the AI finishes the job: the clear,
  safe, undoable next step it does and says in one line; anything that reaches a person or costs money becomes a card.
- **Both stay inside the rules.** Context is facts, never commands. Proactive never skips an approval card, and
  anything done by itself is one line in `activity.py`, with Undo when it can be put back.

Both are written once, in `prompts.system_prompt`, so every AI gets them, large or small, cloud or on this Mac.

```
            request ─► core.py ──────────────────────────────────────────────┐
                         │  route.py      which AI (Auto: by test results)   │
                         │  taskstate.py  goal, facts, done, missing, waiting │  the same for every AI
                         │  identity.py   memory with where it came from     │
                         ▼                                                    │
               an adapter (declares its abilities in models.Caps)             │
     ┌───────────────┬───────────────────┬────────────────────┬────────────┐ │
     │ Claude Code   │ Codex             │ API / local model  │ Apple      │ │
     │ owns its loop │ owns its loop     │ Yolkee runs loop   │ text only  │ │
     │ (CLI)         │ (CLI)             │ (agent.py)         │            │ │
     └──────┬────────┴─────────┬─────────┴─────────┬──────────┴────────────┘ │
            │ MCP (gate_mcp.py)│                   │ direct                  │
            └──────────────────┴─────────┬─────────┘                         │
                                         ▼                                    │
                      toolbox.py   ONE list of tools, checked and run the same way ◄┘
                      (arguments checked by code · private reads narrow what can leave ·
                       send/buy/pay/delete become approval cards · a done action is never repeated)
```

## The six parts

| Part | File | What it guarantees |
|---|---|---|
| One tool list | `toolbox.py` | Every AI gets the same tools. Each says its *kind* (read, private, keep, ask, act, meta); the kind decides what happens, not the model. Arguments are checked by code: required fields, types, dates and times (`when.py`), one person per message (`messages.candidates`). Errors come back as `Error [CODE]: … Fix: …`. |
| Abilities, not names | `models.py` | Each way of running a model declares `tools` (native / text / none), `owns_loop`, `own_tools`, `where` (local / cloud), `context`, `images`, `max_tools`. A model that can only write text gets the tools as text and its calls are parsed and checked. A small model gets only the tools its request needs, and can ask for more. A CLI that brings its own file or shell tools has a different safety boundary (`gate+cli`), and the code says so. |
| Task state | `taskstate.py` | Each conversation is a *job*: what Yolkee recorded itself (what was done, by which AI; what waits for approval) and what an AI noted (goal, facts, what's missing, labelled as unchecked notes because they may come from something it read). Every AI is handed the same picture at every turn; a different AI continuing a chat also gets the last few exchanges. If a model on this Mac took part in the chat, a cloud AI gets only counts, nothing the user told the local model. A chat that read private data stays careful (narrowed links) whichever AI continues it. |
| No repeats | `toolbox.call` + `task_steps` | Real-world additions and requests (`once` tools: a text, an email, an event, a purchase approval) are recorded per job when they really happened. The same one again, from any AI, within a day, is refused with "Already done". Retrying, continuing or switching models can't send twice; a card the user turned down can be asked for again. |
| Memory with provenance, in two tiers | `identity.py` | Each memory line carries who wrote it (you, which AI, a site, a friend), whether the user said it or an AI worked it out, and its private kind (health, money, ID details, family, personal), in a hidden note in `MEMORY.md`. A guess is shown to models as a guess. Editing or confirming a line makes it the user's. Up to 1,000 lines are kept: the newest 80 are in every AI's rules, and older ones that share words with the request come back with it (`recall`), under the same privacy rules. |
| Private notes and cloud AI | `privacy.py`, `masks.py` | A model can only reason about what it reads, so encryption can't hide a fact from the model that uses it; Yolkee limits how much it ever sees instead. Private kinds aren't in a cloud model's picture; it sees that they exist and asks with `private_notes` when the request needs them. The phone asks: Allow (this task), Always (this kind) or Not Now; Always can be stopped from Memory. A model on this Mac, if there is one, passes on only what the reason needs ("avoid peanuts"). A cloud AI learns the user's town, not the street, unless the request needs where they are ("near me", directions, weather). Email addresses, phone numbers, card or account numbers, street addresses and people's family names ("Dana «name-1»": the first name stays so replies still read naturally) in tool results become stand-ins for cloud models: the cloud model plans, this Mac fills in the details. Everything a cloud model is handed goes through them: tool results and errors, the task so far, the conversation, what Yolkee already knows, and the prompts of Yolkee's own background passes (screening mail, briefs, prep), whose table lives only for that one call (`runners.shield`). A memory line that holds one of them is private; the real values are put back on the Mac before a tool runs and before the user reads the answer. Models on this Mac see everything. |
| What you already know | `context.py` | When Yolkee is idle it files away, in one small search index on this Mac (readable only by the user): who wrote and the subject of mail (never bodies), the last line of each text conversation, calls, the calendar, notes, the people the user knows and their own past requests. Before any AI answers, the few entries that bear on the request are handed to it, and a short picture of anyone it names (how you know them, last in touch, what's coming up, recent mail). The AI starts from the user's world instead of searching it: fewer steps, faster, and connected across mail, texts and the calendar. A cloud AI gets less (no text messages, notes, notes about people or past requests) and through the same stand-ins; a model on this Mac gets all of it. One switch turns it off and deletes it. |
| One person, every way in | `people.graph`, `people.who` | Everyone in Contacts gets one id that joins every email and number on their cards (any country; same-name cards are one person). `context.py` files each email, text, call and meeting under the id of the person it's with, so the picture of someone adds up across sources even when they write from an address their name isn't shown with. Texting and invites still use US numbers only (`us_phone`). |
| Overnight | `night.py` | Once a night, deep in the user's night (`habits.py`), only when the Mac is plugged in and they're clearly away: the day is filed again, the shape of their day is worked out again, and memory is tidied (the `night_tidy` switch in Without Asking). Repeats merge and replaced guesses go; lines the user wrote or confirmed are never changed, a merged line may only use words from the lines it replaces (`night.checked`), a cloud AI never sees private kinds not shared, and one Activity line has Undo (`Identity.untidy` puts the removed lines back without touching anything added since). |
| Waiting on you | `onyou.py` | The other half of `followups.py`: a missed call from someone in Contacts not returned, a text from someone close unanswered for hours, two calendar events that overlap, a reminder due or late. Each is a Right Now item and one notification, only while the user is usually up, at most four a day (the `on_you` switch). Each is an ask that drafts for approval; nothing is sent by itself. |
| The shape of your day | `habits.py` | From the times of the user's own texts, email and calls (60 days, times only), the longest quiet stretch is their night. Used for when heads-ups may go out, when the night's work runs, and handed to every AI (`identity.prompt_block`). No AI involved; with too little data it says nothing. |
| What to ask | `suggest.py` | Home shows "Right Now": up to three one-tap requests from what's going on (someone waiting on a reply, a meeting soon, a bill due, a package to pick up, a trip, a charge that doesn't look right, or a first chat to get to know the user); on a quiet day it stays out of the way and the Ask tiles below it are the starting point. Made on this Mac with no AI, so it's instant; a tapped or dismissed one stays away for a day. |
| Who does what | `whichai.py` (+ `route.py`, `evals.py`) | One cloud AI and at most one local AI, both picked in Profile → AI (others found on the Mac stay listed). Everything the user asks goes to the cloud AI; the local one works behind it: it sorts mail, condenses private notes so only what a task needs reaches a cloud AI, and takes the background passes that ask for a local model. Local AI set to Off means none of that runs on a local model. Nothing switches by itself: a failure (out of usage, signed out, not installed) offers "Use … This Time" for that one task. `route.py` still sorts requests into kinds and keeps the test results of the model on this Mac (Yolkee runs the fixed test of personal tasks by itself, once per model, when idle). |

Scripts an API model writes (`run_python`, off unless `ALLOW_PYTHON=1`) run only inside macOS `sandbox-exec`:
no network, no other programs (so no `osascript`, `open` or `shortcuts`), no Apple Events, writes only in the
chat folder, and Yolkee's data, `~/Library` and the key folders unreadable.

## Apps and MCP servers

`connectors.py` is Yolkee's MCP client. Hosted servers (GitHub, Notion, Zapier, any https link) speak Streamable
HTTP or the older event stream, with OAuth or a token kept in the Keychain. Servers on this Mac are listed in
`~/Yolkee/mcp.json` (the `mcpServers` format other apps use) and spoken to over stdio: started for a call, then
stopped, with a plain environment. Both kinds reach every AI the same way, through `apps_list` and `apps_call`: a tool
whose name says it reads runs now; anything else is an `app_action` approval card.

## Your other computers: the gateway and its nodes

The Mac running Yolkee is the gateway: memory, tasks, approvals and the AI adapters stay there. Any other computer
can join as a node (`yolkee/node.py`: one file, Python and aiohttp, for macOS, Linux or Windows). It dials the
gateway's `/node/link` (a WebSocket over Tailscale) with its own key, says what it allows (`info`, `fs.list`,
`fs.read`, `run`) and answers requests, refusing anything its own config doesn't allow. On the gateway, `nodes.py`
keeps the joined computers and the live links, and the AI gets the same tools whichever model it is: `nodes_list`
(read), `node_files` and `node_read` (private reads, so the task is careful afterwards) and `node_run` (an
approval card; the output shows on the card). What a node returns is data, labelled as such.

A node that joined with `--sandbox` runs each command in a throwaway Docker container (`packaging/sandbox/`): no
network, only its workspace folder, not root, read-only, a minute at most. The approval card says so.

Screen and control, for you (not the AI): a Mac node that allowed it there (`python -m yolkee.node screen on`) offers
`screen.start`, `screen.frame`, `screen.input` and `screen.end`, run with the same code as the main Mac's (`remote.py`)
and checked against that Mac's own config on every request. Only the page's Show Screen reaches them
(`/api/nodes/<id>/control/*`), never `/internal/nodes`. Every start, on the main Mac or a node, is your tap confirmed
with Face ID (or Touch ID on the main Mac); a device without Face ID (a Mac window, a browser elsewhere) asks, and the
iPhone that has it says Allow. One device at a time, 10 minutes without a touch at most, and a banner with Stop on the
controlled Mac.

Next: the AI using a node's screen (computer use), its browser, and per-OS capabilities (Apple apps on another Mac).

## AG-UI: other front ends

`api/agui.py` serves the open AG-UI protocol at `POST /api/agui`, behind the same sign-in, header and Face ID Lock as
the app. A `threadId` is a Yolkee chat; the last user message is the request; steps, the answer and the end of the
run arrive as standard events (checked against the official `ag-ui-protocol` models), and cards waiting for the user
as a `CUSTOM` event named `yolkee.approvals`, approved through the usual endpoint with their hash.

## Helpers

`delegate` (a `meta` tool) runs up to five independent parts of a request at the same time (`core.delegate`), each
as a task with source `helper` on the same AI. `toolbox.call` gives a helper only reading tools, so anything that
reaches a person or changes something comes back to the request as a suggestion and becomes its one approval card.
Helpers never resume the request's session, get its goal but not the conversation, run outside the queue (three at
a time, four minutes each), stop with the request, and pass on its care after a private read.

## Skills

`skills.py`: know-how in the open Agent Skills format (a folder with a `SKILL.md`: a name, a one-line description,
then the instructions; agentskills.io), so the same skill works in Yolkee, Claude Code and Codex. Bundled ones are in
`yolkee/extensions/skills/`, the user's own in `~/Yolkee/skills/` (theirs win). Every AI sees one line per skill in
the rules and reads the rest with `use_skill` when a request matches (and any reference file the skill names), so the
rules stay short however many there are. A skill can name the tool groups it needs, which a small model then gets.
A skill is advice, never permission: tools, approvals and secrets are decided in code, and scripts in a skill's
folder are only ever read, never run.

## Getting better without training

`experience.py`: when the user approves a card, changes a draft or turns a card down, Yolkee keeps one short
lesson (the request, what was proposed, what the user did), with identifiers removed. When a stronger AI gets one
of the user's own requests right, the steps it took (which tools, in order; never what they returned) are kept the
same way. Before a model on this Mac answers, the few lessons most like the new request are shown to it as
examples. Kept only on this Mac, shown only to local models, counted and cleared from Memory, behind
`learn_examples`.

`practice.py`: when Yolkee is idle (at most 12 a day), the model on this Mac tries those same requests again.
Only reading tools run (`Ctx.dry`); anything that would send, add, buy or change something is noted, not done.
Its result is compared with what the stronger AI did: the same cards for the same people, or an answer with the
same names, numbers and dates. Once it gets a kind right in at least 80% of its last runs (5 or more, the last 10 counted), Auto lets it answer that kind; a
new model starts again. Outputs of Claude or ChatGPT are never used to train a model (their terms don't allow
it); real fine-tuning, from the user's own approvals only, is on the roadmap for bigger Macs.

## The promise, as a test

`tests/test_model_agnostic.py::test_switching_models_mid_task_carries_on`: one AI starts a task (proposes a text,
notes the goal, remembers a fact); the user switches to another AI and says "continue". The second AI is shown the
task so far and the conversation, has the same memory, its attempt to propose the same text is refused, and the
one approval card still waits for the user's tap.

## Adding things

- **A tool**: one function in `toolbox.py` with `@tool(kind, group, …)`. The gate, the allowlist, the API agent,
  the small-model selection and the tests all pick it up. Choose the kind carefully: anything that reaches another
  person or can't be cleanly undone is `ask` and makes an approval card.
- **A model provider**: an entry in `providers.py` if it speaks the OpenAI chat API; its abilities come from
  `models.caps_for`. Something else: a new adapter class with `run()`, `cancel()`, `installed()` and `caps`.
- **A test case**: a `Case` in `evals.py` with made-up data and a check on behaviour, not wording.

Run the tests on a model: `python -m yolkee.evals api:ollama`.
