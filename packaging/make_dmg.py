"""Build dist/Yolkee.dmg: open it, drag Yolkee onto Applications.

    python3 packaging/make_dmg.py        (after build_mac_app.py)

On a Mac it uses hdiutil. On Linux it needs newfs_hfs (hfsprogs), `hfsplus` and `dmg`
(libdmg-hfsplus) on PATH, or their paths in YOLKEE_NEWFS / YOLKEE_HFSPLUS / YOLKEE_DMG.
"""
from __future__ import annotations

import datetime
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
VOL = "Yolkee"
W, H = 640, 400                  # window content size (points)
APP_AT, APPS_AT = (170, 190), (470, 190)
ICON = 120
# a new name each build: if an older Yolkee disk is still open, Finder would otherwise show that one's picture
BG = f"background-{int(__import__('time').time())}.tiff"


def background(dest: Path) -> None:
    """The install window's picture, drawn at Retina resolution (2x, marked 144 dpi so Finder shows it at 640×400
    points, sharp). Quiet gradient, a light dotted arrow, one clean line of text."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
    s = 2
    big = 4                                              # draw at 4x, scale to 2x: smooth dots and type
    img = Image.new("RGB", (W * big, H * big), (255, 255, 255))
    top, bottom = (250, 251, 255), (238, 243, 252)
    d = ImageDraw.Draw(img)
    for y in range(H * big):
        t = y / (H * big)
        d.line([(0, y), (W * big, y)], fill=tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    glow = Image.new("L", img.size, 0)                   # one soft light behind the icons
    ImageDraw.Draw(glow).ellipse([120 * big, 40 * big, 520 * big, 340 * big], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(70 * big))
    img = Image.composite(Image.new("RGB", img.size, (255, 255, 255)), img, glow)
    d = ImageDraw.Draw(img)
    # a light dotted line with a small chevron, from the app to Applications
    y = APP_AT[1] * big
    x0, x1 = (APP_AT[0] + 80) * big, (APPS_AT[0] - 80) * big
    dot = (150, 170, 205)
    x = x0
    while x < x1 - 22 * big:
        d.ellipse([x - 2.6 * big, y - 2.6 * big, x + 2.6 * big, y + 2.6 * big], fill=dot)
        x += 13 * big
    d.line([(x1 - 11 * big, y - 10 * big), (x1, y), (x1 - 11 * big, y + 10 * big)], fill=dot,   # chevron ›
           width=int(2.6 * big), joint="curve")

    def font(px):
        for f in ("/System/Library/Fonts/SFNS.ttf", "/Library/Fonts/SF-Pro-Display-Semibold.otf",
                  "/usr/share/fonts/truetype/lato/Lato-Semibold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if os.path.exists(f):
                try:
                    ft = ImageFont.truetype(f, px)
                    if f.endswith("SFNS.ttf"):
                        try:
                            ft.set_variation_by_name("Semibold")
                        except Exception:
                            pass
                    return ft
                except OSError:
                    continue
        return ImageFont.load_default()
    msg = "Drag Yolkee into Applications"
    f = font(17 * big)
    try:                                                 # plain letters (no "ti" ligature)
        kw = {"features": ["-liga", "-dlig"]}
        tw = d.textlength(msg, font=f, **kw)
    except Exception:
        kw = {}
        tw = d.textlength(msg, font=f)
    d.text(((W * big - tw) / 2, 318 * big), msg, font=f, fill=(58, 64, 82), **kw)
    hidpi_tiff(dest, img.resize((W, H), Image.LANCZOS), img.resize((W * s, H * s), Image.LANCZOS))


def hidpi_tiff(dest: Path, one, two) -> None:
    """A TIFF holding the 1x picture (72 dpi) and the Retina one (144 dpi), like macOS's `tiffutil -cathidpicheck`:
    Finder picks the sharp one on a Retina screen and still lays the window out at 640×400 points."""
    import struct
    frames = [(one.convert("RGB"), 72), (two.convert("RGB"), 144)]
    out = bytearray(b"II*\0" + struct.pack("<I", 0))
    first_ptr = 4                                        # where the offset of the first IFD goes
    prev_next = first_ptr
    for im, dpi in frames:
        w, h = im.size
        data = im.tobytes()
        if len(out) % 2:
            out += b"\0"
        data_off = len(out)
        out += data
        if len(out) % 2:
            out += b"\0"
        bps_off = len(out)
        out += struct.pack("<HHH", 8, 8, 8)
        res_off = len(out)
        out += struct.pack("<IIII", dpi, 1, dpi, 1)
        tags = [(256, 4, 1, w), (257, 4, 1, h), (258, 3, 3, bps_off), (259, 3, 1, 1), (262, 3, 1, 2),
                (273, 4, 1, data_off), (277, 3, 1, 3), (278, 4, 1, h), (279, 4, 1, len(data)),
                (282, 5, 1, res_off), (283, 5, 1, res_off + 8), (284, 3, 1, 1), (296, 3, 1, 2)]
        ifd_off = len(out)
        struct.pack_into("<I", out, prev_next, ifd_off)
        out += struct.pack("<H", len(tags))
        for tag, typ, count, val in tags:
            if typ == 3 and count == 1:
                out += struct.pack("<HHIHH", tag, typ, count, val, 0)
            else:
                out += struct.pack("<HHII", tag, typ, count, val)
        prev_next = len(out)
        out += struct.pack("<I", 0)
    Path(dest).write_bytes(bytes(out))


def ds_store(dest: Path) -> None:
    from ds_store import DSStore
    from mac_alias import Alias, TargetInfo, VolumeInfo
    now = datetime.datetime.now(datetime.timezone.utc)
    vol = VolumeInfo(VOL, now, b"H+", 5, 0, b"\0\0", posix_path="/Volumes/" + VOL)
    tgt = TargetInfo(0, BG, 0, 0, now, b"\0\0\0\0", b"\0\0\0\0",
                     folder_name=".background", carbon_path=f"{VOL}:.background:\0{BG}",
                     posix_path=f"/.background/{BG}")
    alias = Alias(volume=vol, target=tgt).to_bytes()
    with DSStore.open(str(dest), "w+") as d:
        d["."]["bwsp"] = {"ShowStatusBar": False, "WindowBounds": f"{{{{200, 140}}, {{{W}, {H + 28}}}}}",
                          "ContainerShowSidebar": False, "ShowToolbar": False, "ShowTabView": False,
                          "ShowPathbar": False, "ShowSidebar": False, "SidebarWidth": 0, "PreviewPaneVisibility": False}
        d["."]["icvp"] = {"viewOptionsVersion": 1, "backgroundType": 2, "backgroundImageAlias": alias,
                          "backgroundColorRed": 1.0, "backgroundColorGreen": 1.0, "backgroundColorBlue": 1.0,
                          "iconSize": float(ICON), "textSize": 13.0, "gridSpacing": 100.0, "gridOffsetX": 0.0,
                          "gridOffsetY": 0.0, "labelOnBottom": True, "showIconPreview": True,
                          "showItemInfo": False, "arrangeBy": "none", "scrollPositionX": 0.0, "scrollPositionY": 0.0}
        d["."]["vSrn"] = ("long", 1)
        d["Yolkee.app"]["Iloc"] = APP_AT
        d["Applications"]["Iloc"] = APPS_AT


def stage(tmp: Path) -> Path:
    src = tmp / "src"
    src.mkdir()
    if sys.platform == "darwin":                         # ditto keeps the signatures (a script's lives in its attributes)
        subprocess.run(["/usr/bin/ditto", str(DIST / "Yolkee.app"), str(src / "Yolkee.app")], check=True)
    else:
        shutil.copytree(DIST / "Yolkee.app", src / "Yolkee.app", symlinks=True)
    os.symlink("/Applications", src / "Applications")
    (src / ".background").mkdir()
    background(src / ".background" / BG)
    ds_store(src / ".DS_Store")
    return src


def tool(env: str, name: str) -> str:
    p = os.environ.get(env) or shutil.which(name)
    if not p:
        sys.exit(f"{name} not found (set {env})")
    return p


def build() -> Path:
    try:                                                 # one disk image per colour picked on the website
        color = (DIST / "Yolkee.app" / "Contents" / "Resources" / "color").read_text().strip() or "rainbow"
    except OSError:
        color = "rainbow"
    out = DIST / ("Yolkee.dmg" if color == "rainbow" else f"Yolkee-{color}.dmg")
    out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        src = stage(tmp)
        if sys.platform == "darwin":
            subprocess.run(["hdiutil", "create", "-volname", VOL, "-srcfolder", str(src), "-fs", "HFS+",
                            "-format", "UDZO", "-imagekey", "zlib-level=9", "-ov", str(out)], check=True)
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import notarize                              # with a Developer ID: signed, notarized, stapled
            notarize.notarize_dmg(out)
            return out
        newfs, hfs, dmg = tool("YOLKEE_NEWFS", "newfs_hfs"), tool("YOLKEE_HFSPLUS", "hfsplus"), tool("YOLKEE_DMG", "dmg")
        size = sum(f.stat().st_size for f in src.rglob("*") if f.is_file() and not f.is_symlink())
        img = tmp / "raw.img"
        with open(img, "wb") as f:
            f.truncate(max(size * 2, 8 << 20))
        subprocess.run([newfs, "-v", VOL, str(img)], check=True, capture_output=True)
        subprocess.run([hfs, str(img), "addall", str(src), "-s", "clone_link"], check=True, capture_output=True)
        # folders and executables as 755 (addall keeps the build machine's modes)
        for f in src.rglob("*"):
            if f.is_dir() or (f.is_file() and not f.is_symlink() and os.access(f, os.X_OK)):
                rel = "/" + str(f.relative_to(src))
                subprocess.run([hfs, str(img), "chmod", "755", rel], check=True, capture_output=True)
        subprocess.run([dmg, str(img), str(out)], check=True, capture_output=True)
    return out


if __name__ == "__main__":
    p = build()
    print(f"done: {p} ({p.stat().st_size / 1e6:.1f} MB)")
