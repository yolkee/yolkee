"""Pages the AI makes (.html) also come to you as a picture, so a brief or a poster can be saved or shared from
the phone without a screenshot.

- Drawn by Chrome on this Mac, without a window, at phone width and three times the pixels, the whole page top to bottom.
- A page can also mark its cards with data-picture: each becomes its own picture too (page-1.png, page-2.png…),
  ready to post one by one.
- Scripts stay off and nothing is sent anywhere: only pictures, fonts and styles the page names are fetched (the
  same as the page sheet in a chat shows). It needs Google Chrome and Yolkee's web browser add-on; without them the
  reply says what to install.
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from pathlib import Path

log = logging.getLogger("yolkee.snap")

WIDTH = 430                     # an iPhone's width in points; drawn at 3x (about 1200 pixels wide, enough to post)
CARDS = 12
MAX_H = 16000                   # a very long page is cut here (a picture this tall is hard to read anyway)
FETCH = {"image", "font", "stylesheet"}
HINT = ("If you make a page (.html), Yolkee also sends it to me as a picture by itself, and each element you mark "
        "data-picture (a card, a slide) as its own picture, ready to post; scripts don't run in it. Never ask me to "
        "screenshot it, and give the key points as text in your reply too.")
ASKS = re.compile(r"\b(picture|image|poster|card|slide|brief|infographic|chart)s?\b|图|海报|卡片|简报|长图|配图", re.I)
NEED = "To get pages as pictures, install Google Chrome on your Mac and turn on Yolkee's web browser (Accounts → Web)."


def pages(files: list) -> list[Path]:
    return [Path(f) for f in files if str(f).lower().endswith((".html", ".htm")) and Path(f).is_file()]


def ready() -> bool:
    from . import browser
    return os.path.exists(browser.CHROME) and browser.installed()


async def _guard(route):
    r = route.request
    ok = r.url.startswith(("file:", "data:")) or (
        r.method == "GET" and r.url.startswith("https://") and r.resource_type in FETCH)
    await (route.continue_() if ok else route.abort())


async def picture(page: Path) -> list[Path]:
    """page.html → page.png next to it, then page-1.png… for its data-picture cards (nothing when it can't be drawn)."""
    from playwright.async_api import async_playwright
    from . import browser
    out = page.with_suffix(".png")
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome" if os.path.exists(browser.CHROME) else None, headless=True)
        try:
            ctx = await b.new_context(viewport={"width": WIDTH, "height": 900}, device_scale_factor=3,
                                      java_script_enabled=False, service_workers="block")
            await ctx.route("**/*", _guard)
            pg = await ctx.new_page()
            await pg.goto(page.resolve().as_uri(), wait_until="load", timeout=20000)
            h = await pg.evaluate("document.documentElement.scrollHeight")   # the page's scripts are off; this isn't one
            await pg.screenshot(path=str(out), full_page=True,
                                clip=None if h <= MAX_H else {"x": 0, "y": 0, "width": WIDTH, "height": MAX_H})
            cards = []
            for i, el in enumerate((await pg.query_selector_all("[data-picture]"))[:CARDS], 1):
                c = page.with_name(f"{page.stem}-{i}.png")
                await el.screenshot(path=str(c))
                cards.append(c)
        finally:
            await b.close()
    return [p for p in [out, *cards] if p.is_file() and p.stat().st_size]


async def pictures(files: list) -> tuple[list[Path], str]:
    """Pictures for the pages among a reply's new files, and a line for the reply when they can't be made."""
    todo = [p for p in pages(files) if not p.with_suffix(".png").exists()]
    if not todo:
        return [], ""
    if not ready():
        return [], NEED
    made = []
    for p in todo:
        try:
            made += await asyncio.wait_for(picture(p), 60)
        except Exception as e:                      # a page that won't draw keeps its .html; the reply still lands
            log.warning("picture of %s: %s", p.name, e)
    return made, ""
