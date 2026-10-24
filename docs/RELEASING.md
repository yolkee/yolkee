# Releasing

1. Merge only through pull requests with all checks green.
2. On **your own Mac** (never in CI), from a clean checkout of `main`:
   ```bash
   python3 -m pytest -q
   python3 packaging/build_mac_app.py && python3 packaging/make_dmg.py
   ```
3. Sign the update with your offline key. Yolkee installs an update only if the signature matches the public key
   built into it, it came over HTTPS, and the checksum matches.
4. Use it yourself for a few days before publishing. Then publish the release notes and the signed files.
5. If something is wrong, pull the release; installed copies won't update to anything that isn't signed.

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
