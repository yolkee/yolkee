"""The page must load. One typo in its JavaScript and nothing opens, on the phone or the Mac, so this check runs
everywhere the tests run: on a Mac with the JavaScript engine every Mac has (JavaScriptCore, called in-process, so it
works inside Developer mode's sandbox too), elsewhere with Node. It never skips on a Mac, so a change from Developer
mode can't install a page that won't open."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGES = [ROOT / "yolkee" / "static" / "index.html", ROOT / "ios" / "Yolkee" / "Web" / "index.html"]

def _jsc():
    """macOS's own JavaScript engine, through its C API: check syntax without running anything."""
    import ctypes
    lib = ctypes.CDLL("/System/Library/Frameworks/JavaScriptCore.framework/JavaScriptCore")
    P = ctypes.c_void_p
    lib.JSGlobalContextCreate.restype, lib.JSGlobalContextCreate.argtypes = P, [P]
    lib.JSStringCreateWithUTF8CString.restype, lib.JSStringCreateWithUTF8CString.argtypes = P, [ctypes.c_char_p]
    lib.JSCheckScriptSyntax.restype = ctypes.c_bool
    lib.JSCheckScriptSyntax.argtypes = [P, P, P, ctypes.c_int, ctypes.POINTER(P)]
    lib.JSValueToStringCopy.restype, lib.JSValueToStringCopy.argtypes = P, [P, P, P]
    lib.JSStringGetMaximumUTF8CStringSize.restype, lib.JSStringGetMaximumUTF8CStringSize.argtypes = ctypes.c_size_t, [P]
    lib.JSStringGetUTF8CString.restype = ctypes.c_size_t
    lib.JSStringGetUTF8CString.argtypes = [P, ctypes.c_char_p, ctypes.c_size_t]
    lib.JSStringRelease.argtypes = [P]
    lib.JSGlobalContextRelease.argtypes = [P]

    def check(code: str) -> str:
        ctx = lib.JSGlobalContextCreate(None)
        src = lib.JSStringCreateWithUTF8CString(code.encode("utf-8"))
        exc = P()
        try:
            if lib.JSCheckScriptSyntax(ctx, src, None, 1, ctypes.byref(exc)):
                return "ok"
            msg = "SyntaxError"
            if exc.value:
                s = lib.JSValueToStringCopy(ctx, exc, None)
                if s:
                    n = lib.JSStringGetMaximumUTF8CStringSize(s)
                    buf = ctypes.create_string_buffer(n)
                    lib.JSStringGetUTF8CString(s, buf, n)
                    lib.JSStringRelease(s)
                    msg = buf.value.decode("utf-8", "replace")
            return msg
        finally:
            lib.JSStringRelease(src)
            lib.JSGlobalContextRelease(ctx)
    return check


def _scripts(page: Path) -> list[str]:
    html = page.read_text(encoding="utf-8")
    return re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)


def _check(code: str) -> str:
    """"ok", or what's wrong with it."""
    if sys.platform == "darwin":
        try:
            return _jsc()(code)
        except OSError:
            pass
    node = shutil.which("node")
    if not node:
        pytest.skip("no JavaScript engine here (not a Mac, no Node)")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code)
        path = f.name
    try:
        r = subprocess.run([node, "--check", path], capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            return "ok"
        lines = r.stderr.strip().splitlines()
        return next((l for l in lines if "Error" in l), lines[0] if lines else "SyntaxError") + \
            next((f" (line {m.group(1)})" for l in lines for m in [re.search(r":(\d+)$", l)] if m), "")
    finally:
        Path(path).unlink(missing_ok=True)


@pytest.mark.parametrize("page", PAGES, ids=["page", "iphone-page"])
def test_the_page_s_javascript_parses(page):
    scripts = _scripts(page)
    assert scripts, "no scripts found in the page"
    for i, code in enumerate(scripts):
        got = _check(code)
        assert got == "ok", f"{page.relative_to(ROOT)} script {i + 1}: {got}"


def test_the_check_catches_a_broken_page():
    assert _check("const a={x:1,   // a comment that ate the rest y:2};") != "ok"
    assert _check("const a={x:1,\n y:2};") == "ok"
