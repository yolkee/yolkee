# Releasing

1. Merge only through pull requests with all checks green.
2. On **your own Mac** (never in CI), from a clean checkout of `main`:
   ```bash
   python3 -m pytest -q
   python3 packaging/build_mac_app.py && python3 packaging/make_dmg.py
   ```
   For a release, `python3 packaging/release_colors.py` builds one of each colour instead (the website hands out the
   colour you picked: `Yolkee-pink.dmg`, …; Rainbow is `Yolkee.dmg`), each with its own update feed `latest-<colour>.json`
   so a pink Yolkee updates to a pink one. Upload everything in `dist-release/` (each colour's build clears `dist/`).
   With a Developer ID and `YOLKEE_NOTARY_PROFILE` (and `YOLKEE_NOTARY_KEYCHAIN` when the profile lives in its own keychain
   file, e.g. for a session without a screen), the same command signs, notarizes and staples every disk image.
   Without a Developer ID, set `YOLKEE_SIGN_ID=-`: every program and the app are sealed with an ad-hoc signature (no
   name or Team ID inside), and the first open needs System Settings → Privacy & Security → Open Anyway. Don't use
   `--unsigned`: it leaves the app with no seal, and the updater's code-signature check would refuse every update.
   With a Developer ID set up (below), this also signs the app, has Apple notarize the disk image and staples the
   ticket, so a download opens with one click. Without it you get an ad-hoc signed build (fine for testing).
3. Sign the update with your offline key. Yolkee installs an update only if the signature matches the public key
   built into it, it came over HTTPS, and the checksum matches.
   Build with `YOLKEE_SIGNING_KEY` (an Ed25519 key kept outside every repository; a build with an update feed but no
   key stops), `YOLKEE_UPDATE_FEED` and `YOLKEE_DOWNLOAD_URL`. Each feed also carries, all inside the signature:
   `released` (the time of the build), `min_macos` (a Mac older than this keeps its current version) and `channel`.
   Set `YOLKEE_MIN_VERSION` to make older builds update (a security fix): it skips every waiting period.

How installed copies behave (Settings → Updates; `yolkee/updater.py`):

- **Ask me** (default): Yolkee looks for a new version every few hours, even with no window open, and a dot on the
  tab tells you. **Automatic** installs it when nothing is running or waiting for you, then restarts; if it is busy it
  tries again in half an hour. **Off** never looks on its own.
- A release can wait `update_delay_days` (0–30, default 0) after `released` before it is offered, so a bad release
  can be pulled first. Tapping Update Now yourself, or a `min_version` update, skips the wait.
- Before replacing the app it checks the HTTPS download, the SHA-256, the signature on the feed, the new app's code
  signature, and that the version is newer (no rollback).

4. Use it yourself for a few days before publishing. Then publish the release notes and the signed files.
5. If something is wrong, pull the release; installed copies won't update to anything that isn't signed.

## Signing and notarizing for Mac (once per Mac that builds releases)

1. Join the Apple Developer Program (developer.apple.com/programs, US$99 a year). Enrolled as an individual, the
   certificate shows your own name; as an organization (needs a D-U-N-S number), the organization's.
2. Make the certificate: in Xcode, Settings → Accounts → your team → Manage Certificates → + → **Developer ID
   Application**. (Or create it at developer.apple.com → Certificates and open the downloaded file.) Check it:
   ```bash
   security find-identity -v -p codesigning      # "Developer ID Application: Your Name (TEAMID)"
   ```
3. Make an app-specific password at account.apple.com → Sign-In and Security, then save it in your keychain once:
   ```bash
   xcrun notarytool store-credentials yolkee-notary --apple-id you@example.com --team-id TEAMID
   ```
4. Before each release build:
   ```bash
   export YOLKEE_SIGN_ID="Developer ID Application: Your Name (TEAMID)"
   export YOLKEE_NOTARY_PROFILE=yolkee-notary
   python3 packaging/build_mac_app.py && python3 packaging/make_dmg.py
   ```
   Notarizing takes a few minutes. The last line says "notarized and stapled". If Apple rejects it,
   `xcrun notarytool log <submission id> --keychain-profile yolkee-notary` says why.

Nothing secret goes in the repository: the certificate stays in your keychain, the password in notarytool's profile.
`YOLKEE_SIGN_ID=-` does a dry run (ad-hoc, every step but Apple's). See `packaging/notarize.py`.

To update the pinned libraries: edit `requirements.txt`, run
`uv pip compile requirements.txt --universal --python-version 3.12 --generate-hashes -o requirements.lock`, and
review the diff (the `locked-libraries` check confirms they install on Apple silicon and Intel Macs).

## The first public release: a fresh history

The development history stays private (old test data, large copies of the page). The public repository starts from
one clean, signed-off commit made from exactly what's committed (never the working folder, so nothing unsaved or
ignored slips in):

```bash
git archive --format=tar main | (mkdir ../yolkee-public && tar -x -C ../yolkee-public)
cd ../yolkee-public
git init -b main && git add -A
git -c user.name="Your Name" -c user.email="you@users.noreply.github.com" commit -s -m "Yolkee 0.1"
python3 -m pytest -q                          # still green in the clean copy
git remote add origin https://github.com/OWNER/NAME.git && git push -u origin main
```
