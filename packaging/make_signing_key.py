#!/usr/bin/env python3
"""Create the Ed25519 key that signs Yolkee releases. Run once; keep the .pem private and offline.
  python3 packaging/make_signing_key.py ~/yolkee-release-key.pem
Then build releases with: YOLKEE_SIGNING_KEY=~/yolkee-release-key.pem YOLKEE_UPDATE_FEED=https://…/latest.json \
  YOLKEE_DOWNLOAD_URL=https://…/Yolkee-mac.zip YOLKEE_FRESH_START=0 python3 packaging/build_mac_app.py
"""
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

out = Path(sys.argv[1] if len(sys.argv) > 1 else "yolkee-release-key.pem").expanduser()
if out.exists():
    sys.exit(f"{out} already exists")
key = Ed25519PrivateKey.generate()
out.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
os.chmod(out, 0o600)
print("Saved", out)
