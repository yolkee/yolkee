"""Confirming it's you on the Mac itself: Touch ID (or your Mac password), the same prompt macOS uses."""
from __future__ import annotations

import threading


def confirm(reason: str) -> bool | None:
    """True/False for the answer; None when this Mac can't ask (then the Mac's own login is the protection)."""
    try:
        from LocalAuthentication import LAContext
    except Exception:
        return None
    ctx = LAContext.alloc().init()
    policy = 2                       # device owner: Touch ID, Apple Watch or the Mac password
    try:
        ok = ctx.canEvaluatePolicy_error_(policy, None)
        if isinstance(ok, tuple):
            ok = ok[0]
        if not ok:
            return None
    except Exception:
        return None
    done, out = threading.Event(), {}

    def reply(success, error):
        out["ok"] = bool(success)
        done.set()
    ctx.evaluatePolicy_localizedReason_reply_(policy, reason, reply)
    done.wait(120)
    return out.get("ok", False)
