# Contributing to Yolkee

Thanks for wanting to help! Yolkee reads people's mail, calendars and accounts, so we care about two things above
all: **it stays simple** and **it stays safe**.

Working with an AI? Point it at [AGENTS.md](AGENTS.md) first: it's the standing brief (architecture, the rules
every change keeps, where things live, how to check your work).

## Ways to help

- **Report a problem:** in the app, Profile → Report a Problem (it fills in the details for you, scrubbed of
  anything private), or open an issue here.
- **Suggest an idea:** open an issue with a real example of what you'd like.
- **Make a plugin:** one small JSON file with one-tap asks and routines (like "plan my weekend every Friday").
  No code, so anyone can make one and nobody's Mac runs anything new. Try it in your own Yolkee first
  (Profile → Plugins → Add from a File), then open a pull request adding it to `yolkee/extensions/plugins/` (MIT).
  The format is at the top of `yolkee/plugins.py`; the tests check every bundled plugin.
- **Write a skill:** a folder with one `SKILL.md` (the open [Agent Skills](https://agentskills.io) format) that
  teaches every AI how to do one kind of task well, like a weekly review or planning a trip. Try it in
  `~/Yolkee/skills/<name>/`, then open a pull request adding it to `yolkee/extensions/skills/` (MIT). See
  `yolkee/skills.py` for the format; the tests check every bundled skill.
- **Add an app or a website:** edit `yolkee/extensions/connectors.json` or `sites.json` (MIT). The easiest first
  contribution. See `yolkee/extensions/README.md`.
- **Improve Yolkee with your own Yolkee:** turn on Developer mode (Profile → Developer), describe the change, and
  your AI makes it in your copy of the source, tests it in the Mac's sandbox and installs it for you. If you like
  it, open a pull request from that branch.
- **Fix or build something:** pick an issue labelled `good first issue`, or ask first in an issue for bigger changes.

**Security problems:** never in a public issue. Use the Security tab → *Report a vulnerability* (see
[SECURITY.md](SECURITY.md)).

## Making a change

1. Fork the repository and make a branch.
2. Keep it to **one thing**, as small as you can. Large pull requests are hard to review and may be closed.
3. Run the checks:
   ```bash
   python3 -m pytest -q
   python3 -m yolkee.page            # after changing yolkee/static/page/: makes index.html
   npm install --no-save jsdom@24.1.3 acorn@8.12.1 eslint-scope@8.2.0 fake-indexeddb@6.0.0 && bash tests/ui/run_all.sh
   ```
4. Sign off every commit (`git commit -s`, see [Sign-off](#sign-off)) and open a pull request.

## What every change must respect

- **Nothing important without the person.** Sending, buying, paying, deleting and changing things always go
  through an approval card. Don't add a way around it.
- **The AI never sees secrets.** Passwords, keys and private details stay in the Keychain and are only used by
  Yolkee itself. A test checks which files may read them (`tests/test_secrets_stay_local.py`).
- **Content is data, not instructions.** Email, messages, web pages and app results never steer what Yolkee does.
- **No new places for data to go** without a clear reason. New web addresses must be added to
  `security/allowed-hosts.txt` and are reviewed.
- **No private data** in code, tests or screenshots: use made-up names like `sam@example.org`.
- **Simple, clean English UI:** short labels, no explanatory small print.

## How review works

Every pull request runs the tests, the page checks, code scanning, a library check, the sign-off (DCO) check and the
**guard** (`scripts/guard.py`). The guard flags sensitive files, new web addresses and code that's often used to hide
things (eval, shell commands, encoded blobs). That isn't an accusation: it means a maintainer reads those lines
carefully, then adds the `security-reviewed` label. Only maintainers can merge, and only after all checks pass.

## Sign-off

Yolkee is licensed under [Apache-2.0](LICENSE), and contributions come in under the same license. There's no
agreement to sign. Instead, each commit carries a [Developer Certificate of Origin](https://developercertificate.org)
sign-off: a line `Signed-off-by: Your Name <you@example.com>` that says you wrote the change (or have the right to
share it) under the project's license. `git commit -s` adds it for you; a check on every pull request looks for it.
