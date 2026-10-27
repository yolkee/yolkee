# Releasing

1. Merge only through pull requests with all checks green.
2. On **your own Mac** (never in CI), from a clean checkout of `main`:
   ```bash
   python3 -m pytest -q
   python3 packaging/build_mac_app.py && python3 packaging/make_dmg.py
   ```
   For a release, `python3 packaging/release_colors.py` builds one of each colour instead (the website hands out the
   colour you picked: `Yolkee-pink.dmg`, …; Rainbow is `Yolkee.dmg`), each with its own update feed `latest-<colour>.json`
   so a pink Yolkee updates to a pink one. Upload everything in `dist/`.
   With a Developer ID set up (below), this also signs the app, has Apple notarize the disk image and staples the
   ticket, so a download opens with one click. Without it you get an ad-hoc signed build (fine for testing).
3. Sign the update with your offline key. Yolkee installs an update only if the signature matches the public key
   built into it, it came over HTTPS, and the checksum matches.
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
