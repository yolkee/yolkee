"""Yolkee: a little bubble who lives on your Mac and gets things done from your phone."""
import os as _os

# The bundled Python doesn't read the macOS Keychain's certificates. Use the certifi bundle so HTTPS works
# (cloud AI APIs, checking the Tailscale link, downloads).
try:
    import certifi as _certifi
    _os.environ.setdefault("SSL_CERT_FILE", _certifi.where())
except Exception:
    pass
