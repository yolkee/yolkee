"""Create a one-time sign-in code for the web app.

  .venv/bin/python -m yolkee.pair              print a code
  .venv/bin/python -m yolkee.pair --qr URL     print URL/login?code=... as a QR code to scan with a phone
  .venv/bin/python -m yolkee.pair --raw        print only the code (for scripts)
"""
import io
import secrets
import sys

from . import config as config_mod
from .db import DB


def new_code(ttl: int = 600) -> str:
    cfg = config_mod.load()
    code = secrets.token_urlsafe(9)
    DB(cfg.db_path).add_login_code(code, ttl=ttl)
    return code


def qr_svg(url: str) -> str:
    """A code the iPhone camera reads at a glance: as few, large squares as the link allows (low error
    correction is plenty on a screen), the full white margin cameras look for, and sharp edges."""
    import qrcode
    import qrcode.image.svg
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=4, box_size=10,
                      image_factory=qrcode.image.svg.SvgPathImage)
    q.add_data(url)
    q.make(fit=True)
    buf = io.BytesIO()
    q.make_image().save(buf)
    svg = buf.getvalue().decode("utf-8")
    return svg.replace("<svg ", '<svg shape-rendering="crispEdges" ', 1)


def print_qr(url: str) -> None:
    try:
        import qrcode
        qr = qrcode.QRCode(border=1)
        qr.add_data(url)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
    except Exception:
        pass
    print(url)


def main(argv: list[str]) -> None:
    if "--raw" in argv:
        print(new_code())
    elif "--qr" in argv:
        print_qr(f"{argv[argv.index('--qr') + 1].rstrip('/')}/login?code={new_code()}")
    else:
        code = new_code()
        print(f"Sign-in code (works once, for 10 minutes): {code}")
        cfg = config_mod.load()
        if cfg.web_url:
            print(f"Or open on your iPhone: {cfg.web_url}/login?code={code}")


if __name__ == "__main__":
    main(sys.argv[1:])
