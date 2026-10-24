#!/usr/bin/env python3
"""Draw Yolkee (one soft, glowing yellow bubble with two eyes) as app icons.

  python3 packaging/make_icons.py      → yolkee/static/{apple-touch-icon,icon-192,icon-512,yolkee-1024}.png
The Mac .icns is built from the same drawing by build_mac_app.py.
"""
from __future__ import annotations

import io
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

TILE_TOP, TILE_BOTTOM = (255, 255, 255), (234, 241, 255)
FUR_IN, FUR_MID, FUR_OUT = (159, 208, 255), (76, 148, 255), (34, 88, 224)
KNIT, KNIT_CUFF, KNIT_RIB, POM = (252, 247, 236), (234, 223, 200), (214, 200, 172), (251, 245, 232)
EYE = (14, 20, 36)


def _bez(p0, p1, p2, p3, n=60):
    return [((1-t)**3*p0[0]+3*(1-t)**2*t*p1[0]+3*(1-t)*t**2*p2[0]+t**3*p3[0],
             (1-t)**3*p0[1]+3*(1-t)**2*t*p1[1]+3*(1-t)*t**2*p2[1]+t**3*p3[1]) for t in (i/n for i in range(n+1))]


def body_outline():
    pts = _bez((60, 20), (89, 20), (107, 43), (107, 69))
    pts += _bez((107, 69), (107, 93), (87, 105), (60, 105))
    pts += _bez((60, 105), (33, 105), (13, 93), (13, 69))
    pts += _bez((13, 69), (13, 43), (31, 20), (60, 20))
    return pts


def _vgrad(w, h, a, b):
    g = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(g)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a[i]*(1-t)+b[i]*t) for i in range(3)) + (255,))
    return g


def _radial(w, h, cx, cy, r):
    g = Image.new("RGBA", (w, h)); px = g.load()
    for y in range(h):
        for x in range(w):
            t = min(1.0, math.hypot(x-cx, y-cy) / r)
            c = [FUR_IN[i]+(FUR_MID[i]-FUR_IN[i])*(t/.55) if t < .55 else FUR_MID[i]+(FUR_OUT[i]-FUR_MID[i])*((t-.55)/.45) for i in range(3)]
            px[x, y] = (int(c[0]), int(c[1]), int(c[2]), 255)
    return g


def draw_yolkee(size: int = 1024, background: str = "full", scale: float = 1.0) -> Image.Image:
    rng = random.Random(7)
    S = 3; N = size * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    if background == "full":
        img.paste(_vgrad(N, N, TILE_TOP, TILE_BOTTOM), (0, 0))
    elif background == "mac":
        pad = N * .098
        mask = Image.new("L", (N, N), 0)
        ImageDraw.Draw(mask).rounded_rectangle([pad, pad, N-pad, N-pad], radius=int(N*.185), fill=255)
        sh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([pad, pad+N*.01, N-pad, N-pad+N*.01], radius=int(N*.185), fill=(20, 50, 110, 55))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(N*.012)))
        img.paste(_vgrad(N, N, TILE_TOP, TILE_BOTTOM), (0, 0), mask)

    u = N / 120 * scale * .78
    ox, oy = N/2 - 60*u, N/2 - 63*u
    P = lambda x, y: (ox + x*u, oy + y*u)

    # shadow
    sh = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    a, b = P(26, 105); c, d_ = P(94, 112)
    ImageDraw.Draw(sh).ellipse([a, b, c, d_], fill=(20, 40, 120, 50))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3*u)))

    # fuzzy silhouette: jitter the outline, then add stray fibres along the edge
    mask = Image.new("L", (N, N), 0); md = ImageDraw.Draw(mask)
    md.polygon([P(x + rng.uniform(-.5, .5), y + rng.uniform(-.5, .5)) for x, y in body_outline()], fill=255)
    outline = body_outline()
    for _ in range(1400):
        x, y = outline[rng.randrange(len(outline))]
        ang = math.atan2(y - 70, x - 60) + rng.uniform(-.6, .6)
        L = rng.uniform(.4, 1.6)
        x0, y0 = P(x - math.cos(ang)*1.5, y - math.sin(ang)*1.5); x1, y1 = P(x + math.cos(ang)*L, y + math.sin(ang)*L)
        md.line([x0, y0, x1, y1], fill=255, width=max(1, int(.45*u)))
    # gradient fur colour
    box = (int(P(10, 16)[0]), int(P(10, 16)[1]), int(P(110, 110)[0]), int(P(110, 110)[1]))
    w, h = box[2]-box[0], box[3]-box[1]
    small = _radial(160, 144, 160*.36, 144*.28, 160*.9).resize((w, h), Image.BICUBIC)
    fur = Image.new("RGBA", (N, N), (0, 0, 0, 0)); fur.paste(small, box[:2])
    # fleece grain: light and dark specks
    grain = Image.new("RGBA", (N, N), (0, 0, 0, 0)); gd = ImageDraw.Draw(grain)
    for _ in range(int(9000 * (N/3072)**2) + 4000):
        x = rng.uniform(box[0], box[2]); y = rng.uniform(box[1], box[3]); r = rng.uniform(.25, .7) * u
        col = (255, 255, 255, rng.randint(10, 26)) if rng.random() < .6 else (10, 30, 120, rng.randint(8, 22))
        gd.ellipse([x-r, y-r, x+r, y+r], fill=col)
    fur.alpha_composite(grain.filter(ImageFilter.GaussianBlur(.25*u)))
    img.paste(fur, (0, 0), mask.filter(ImageFilter.GaussianBlur(.3*u)))
    d = ImageDraw.Draw(img)

    # eyes
    for ex in (48.5, 71.5):
        a0 = P(ex - 4.6, 62 - 7.2); a1 = P(ex + 4.6, 62 + 7.2)
        d.ellipse([a0[0], a0[1], a1[0], a1[1]], fill=EYE)

    return img.resize((size, size), Image.LANCZOS)


def png_bytes(img: Image.Image, opaque: bool = False) -> bytes:
    if opaque:
        bg = Image.new("RGB", img.size, TILE_TOP); bg.paste(img, (0, 0), img); img = bg
    buf = io.BytesIO(); img.save(buf, "PNG"); return buf.getvalue()


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "yolkee" / "static"
    out.mkdir(parents=True, exist_ok=True)
    (out / "apple-touch-icon.png").write_bytes(png_bytes(draw_yolkee(180, "full", 1.22), opaque=True))
    (out / "icon-192.png").write_bytes(png_bytes(draw_yolkee(192, "full", 1.22), opaque=True))
    (out / "icon-512.png").write_bytes(png_bytes(draw_yolkee(512, "full", .98), opaque=True))
    (out / "yolkee-1024.png").write_bytes(png_bytes(draw_yolkee(1024, "none", 1.25)))
    print("icons written to", out)


if __name__ == "__main__":
    main()
