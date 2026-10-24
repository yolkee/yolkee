# Maintainer checklist (do this before making the repository public)

Most protection is already in the repository (CI, guard, CODEOWNERS, lockfile, signed updates). These switches
only exist on GitHub's website, so they must be turned on by hand.

## Your account (the most important part)
- [ ] Sign in to GitHub with a **passkey or a hardware security key**, and turn on two-factor authentication.
- [ ] Don't give anyone else admin rights. Add maintainers with **Write** access only, later, when you trust them.

## Fill in the placeholders
- [ ] `python3 scripts/set_repo.py OWNER/NAME [CODE-OWNER]` (in an organization, pass your username as CODE-OWNER): CODEOWNERS (from `security/sensitive-paths.txt`), the issue
      template, the README's clone line and Report a Problem.
- [ ] `NOTICE`: "The Yolkee authors" → your name or company, if you want it there.

## Publish a fresh history
- [ ] Publish one clean first commit (signed off), not the private development history: see `docs/RELEASING.md`.

## Settings → Rules → Rulesets → New branch ruleset (target: `main`)
- [ ] Restrict deletions; block force pushes.
- [ ] Require a pull request before merging; **1 approval**; dismiss stale approvals when new commits are pushed;
      **require review from Code Owners**; require approval of the most recent push.
- [ ] Require status checks to pass: `tests`, `pages`, `locked-libraries`, `guard`, `dco`, `analyze (python)`,
      `analyze (javascript-typescript)`, `review`. Require branches to be up to date.
- [ ] Require signed commits (optional but good).
- [ ] No bypass list (not even you), so a stolen session can't skip the rules.

## Settings → Actions → General
- [ ] Require approval for **all outside collaborators** before workflows run.
- [ ] Workflow permissions: **Read repository contents** (the default); don't allow Actions to approve pull requests.

## Settings → Code security
- [ ] Private vulnerability reporting: **on**.
- [ ] Dependabot alerts and security updates: **on**.
- [ ] Secret scanning and **push protection**: **on**.
- [ ] Code scanning: uses `.github/workflows/codeql.yml`.

## Labels
- [ ] Create a label named `security-reviewed` (only people with write access can add labels). It counts only on
      the run that adding it starts: after a new push, remove it and add it back once you've read the new commits.
- [ ] Create `good first issue`, `bug`, `idea`.

## Never in the repository
- The update **signing key** (`packaging/make_signing_key.py` makes it): keep it offline, backed up.
- Apple or Plaid keys, tokens, real user data, screenshots with personal information.
