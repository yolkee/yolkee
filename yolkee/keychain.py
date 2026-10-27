"""macOS Keychain, written by Yolkee's own app so that only Yolkee can read the items back without asking.

Items made with the `security` command can be read by anyone who runs that command (no prompt). Items made here,
through Apple's Security framework from the Yolkee app, are tied to the Yolkee app: any other program, including a
script, gets a macOS "allow access?" dialog instead. Older items are moved over the first time they're read.
New items carry a "[v2]" label so the two kinds can be told apart without touching the secret.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

TAG = "[v2] "


def _test_store() -> Path | None:
    """Developer-mode test runs never touch your real Keychain: they get a throwaway one in their own temp home."""
    if not os.environ.get("YOLKEE_DEV_INSIDE"):
        return None
    return Path(os.environ.get("YOLKEE_HOME") or "/tmp") / "test-keychain.json"


def _tload(f: Path) -> dict:
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return {}


def _sec():
    try:
        import Foundation
        import Security
        return Security, Foundation
    except Exception:
        return None, None


def _run_sec(args, **kw):
    """macOS's `security` tool; if it can't run, act as if nothing is stored (never crash a page over it)."""
    try:
        return subprocess.run(args, **kw)
    except subprocess.CalledProcessError:       # never carry the command line (it can hold a secret) into errors or logs
        raise RuntimeError("The Keychain refused to save.") from None
    except OSError:
        if kw.get("check"):                     # saving must fail loudly so callers can fall back
            raise RuntimeError("The Keychain isn't available.") from None
        return subprocess.CompletedProcess(args, 1, "", "")


def _cli_attrs(service: str, account: str) -> str:
    p = _run_sec(["security", "find-generic-password", "-s", service, "-a", account],
                       capture_output=True, text=True)
    return p.stdout + p.stderr if p.returncode == 0 else ""


def _cli_secret(service: str, account: str) -> str:
    p = _run_sec(["security", "find-generic-password", "-s", service, "-a", account, "-w"],
                       capture_output=True, text=True)
    return p.stdout.rstrip("\n") if p.returncode == 0 else ""


def _cli_delete(service: str, account: str) -> None:
    _run_sec(["security", "delete-generic-password", "-s", service, "-a", account], capture_output=True)


def _legacy(service: str, account: str) -> bool:
    attrs = _cli_attrs(service, account)
    return bool(attrs) and TAG.strip() not in attrs


def _add(S, F, service: str, account: str, value: str, label: str) -> int:
    raw = value.encode()
    attrs = {S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: service, S.kSecAttrAccount: account,
             S.kSecValueData: F.NSData.dataWithBytes_length_(raw, len(raw)), S.kSecAttrLabel: TAG + (label or service)}
    status = S.SecItemAdd(attrs, None)
    return status[0] if isinstance(status, tuple) else status


def set(service: str, account: str, value: str, label: str = "") -> None:  # noqa: A001
    if (f := _test_store()):
        d = _tload(f)
        d[f"{service}|{account}"] = value
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d))
        return
    S, F = _sec()
    if not S:
        _run_sec(["security", "add-generic-password", "-U", "-s", service, "-a", account,
                        "-l", label or service, "-w", value], check=True, capture_output=True)
        return
    base = {S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: service, S.kSecAttrAccount: account}
    if _legacy(service, account):
        _cli_delete(service, account)
    else:                                       # change it in place: if that fails, the old value is still there
        raw = value.encode()
        st = S.SecItemUpdate(base, {S.kSecValueData: F.NSData.dataWithBytes_length_(raw, len(raw))})
        st = st[0] if isinstance(st, tuple) else st
        if st == 0:
            return
    status = _add(S, F, service, account, value, label)
    if status != 0:
        raise RuntimeError(f"Keychain refused to save ({status}).")


def get(service: str, account: str) -> str:
    if (f := _test_store()):
        return _tload(f).get(f"{service}|{account}", "")
    v = _get(service, account)
    if not v and service.startswith("yolkee-"):      # Yolkee used to be called Ollie: bring old items over once
        old = "ollie-" + service[len("yolkee-"):]
        v = _get(old, account)
        if v:
            try:
                set(service, account, v, service)
                delete(old, account)
            except Exception:
                pass
    return v


def _get(service: str, account: str) -> str:
    S, F = _sec()
    if not S:
        return _cli_secret(service, account)
    if _legacy(service, account):                    # made by an older version: move it into the protected form
        old = _cli_secret(service, account)
        if old:
            _cli_delete(service, account)
            if _add(S, F, service, account, old, service) != 0:
                _run_sec(["security", "add-generic-password", "-U", "-s", service, "-a", account, "-w", old],
                               capture_output=True)   # put it back rather than lose it
        return old
    q = {S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: service, S.kSecAttrAccount: account,
         S.kSecReturnData: True, S.kSecMatchLimit: S.kSecMatchLimitOne}
    res = S.SecItemCopyMatching(q, None)
    status, data = (res if isinstance(res, tuple) else (res, None))
    return bytes(data).decode() if status == 0 and data is not None else ""


def delete(service: str, account: str) -> None:
    if (f := _test_store()):
        d = _tload(f)
        d.pop(f"{service}|{account}", None)
        if f.parent.exists():
            f.write_text(json.dumps(d))
        return
    S, _ = _sec()
    if S:
        S.SecItemDelete({S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: service,
                         S.kSecAttrAccount: account})
    _cli_delete(service, account)


def delete_service(service: str) -> int:
    """Remove every item of one service (Start Over). Returns how many were removed."""
    if (f := _test_store()):
        d = _tload(f)
        keys = [k for k in d if k.startswith(service + "|")]
        for k in keys:
            d.pop(k)
        if f.parent.exists():
            f.write_text(json.dumps(d))
        return len(keys)
    n = 0
    for _ in range(500):                         # one at a time: macOS's own tool removes the first match it finds
        p = _run_sec(["security", "delete-generic-password", "-s", service], capture_output=True)
        if p.returncode != 0:
            break
        n += 1
    S, _ = _sec()
    if S:
        for _ in range(500):
            st = S.SecItemDelete({S.kSecClass: S.kSecClassGenericPassword, S.kSecAttrService: service})
            if (st[0] if isinstance(st, tuple) else st) != 0:
                break
            n += 1
    return n
