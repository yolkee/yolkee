"""The app icon in the colour you picked: on the iPhone Home Screen and on the Mac (Dock, Finder, Applications).

The icons ship in blue; they're recoloured here by turning the blue hues to your colour, so the plush look,
shading and texture stay the same.
"""
from __future__ import annotations

import colorsys
import io
import logging
import os
from functools import lru_cache
from pathlib import Path

STATIC = Path(__file__).parent / "static"
SHIPPED = "yellow"            # the colour the Mac app's own icon is built in
TARGET = {   # hue (0-1), saturation scale, brightness scale
    "blue": None,
    "purple": (0.72, 1.0, 1.0), "pink": (0.94, 0.9, 1.0), "orange": (0.075, 1.0, 1.0),
    "yellow": (0.125, 1.0, 1.04), "green": (0.37, 0.85, 0.92), "teal": (0.37, 0.85, 0.92), "gray": (0.6, 0.12, 0.92),
    "rainbow": "rainbow",   # soft pride stripes top to bottom, keeping the plush shading
}
log = logging.getLogger("yolkee.icons")


@lru_cache(maxsize=32)
def recolor(name: str, color: str) -> bytes:
    return recolor_bytes((STATIC / name).read_bytes(), color)


STRIPES = ("#ff6f8e", "#ffa45e", "#ffd54f", "#72d39a", "#5eaefc", "#a283ff")   # same as the app's Rainbow


def _stripe(t: float):
    """Pride stripes, softly blended, at 0 (top) .. 1 (bottom), as HSV."""
    t = max(0.0, min(1.0, (t - 0.08) / 0.84)) * (len(STRIPES) - 1)
    i = min(int(t), len(STRIPES) - 2)
    a, b = ([int(c[j:j + 2], 16) / 255 for j in (1, 3, 5)] for c in STRIPES[i:i + 2])
    f = t - i
    return colorsys.rgb_to_hsv(*(x + (y - x) * f for x, y in zip(a, b)))


def recolor_bytes(raw: bytes, color: str) -> bytes:
    t = TARGET.get(color)
    if not t:
        return raw
    from PIL import Image
    im = Image.open(io.BytesIO(raw)).convert("RGBA")
    rainbow = t == "rainbow"
    hue, s_k, v_k = (0, 1, 1) if rainbow else t
    y0, span, s_ref, v_ref = 0, 1, 0.6, 0.9
    if rainbow:                                   # the body's top and bottom, and its usual colour, so stripes keep the shading
        im0 = Image.open(io.BytesIO(raw)).convert("RGB").resize((64, 64))
        pts = [(x, y) for y in range(64) for x in range(64)
               if (lambda h, s_, v: s_ > 0.06 and 0.5 < h < 0.75)(*colorsys.rgb_to_hsv(*(c / 255 for c in im0.getpixel((x, y)))))]
        if pts:
            k = Image.open(io.BytesIO(raw)).size[0] / 64
            y0 = min(p[1] for p in pts) * k
            span = max(1, (max(p[1] for p in pts) - min(p[1] for p in pts)) * k)
            hsv = sorted(colorsys.rgb_to_hsv(*(c / 255 for c in im0.getpixel(p))) for p in pts)
            s_ref = sorted(x[1] for x in hsv)[len(hsv) // 2] or 0.6
            v_ref = sorted(x[2] for x in hsv)[len(hsv) // 2] or 0.9
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            hh, ss, vv = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if ss > 0.06 and 0.5 < hh < 0.75:                       # the blue parts only (eyes and shadows stay)
                if rainbow:
                    sh, sv_s, sv_v = _stripe((y - y0) / span)
                    nr, ng, nb = colorsys.hsv_to_rgb(sh, min(1.0, sv_s * (ss / s_ref) ** 0.8), min(1.0, sv_v * (vv / v_ref)))
                else:
                    nr, ng, nb = colorsys.hsv_to_rgb(hue, min(1.0, ss * s_k), min(1.0, vv * v_k))
                px[x, y] = (int(nr * 255), int(ng * 255), int(nb * 255), a)
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def apply_to_mac(color: str) -> bool:
    """Give the Mac app (and its helper in Privacy settings) the same colour, like pasting an icon in Get Info."""
    try:
        from AppKit import NSImage, NSWorkspace
        from Foundation import NSData
    except Exception:
        return False
    ok = False
    img = None                                    # the shipped colour: use the app's own icon
    if color != SHIPPED:
        data = recolor("yolkee-1024.png", color)
        img = NSImage.alloc().initWithData_(NSData.dataWithBytes_length_(data, len(data)))
    apps = [os.environ.get("YOLKEE_APP", "/Applications/Yolkee.app")]
    for app in apps:
        if app and os.path.isdir(app):
            try:
                ok = bool(NSWorkspace.sharedWorkspace().setIcon_forFile_options_(img, app, 0)) or ok
            except Exception as e:
                log.info("icon: %s", e)
    return ok
