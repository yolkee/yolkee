"""A PDF's pages as pictures, drawn on this Mac (Quartz), so a PDF opens inside Yolkee on any device: a phone's
Home Screen app can't show a PDF by itself (the screen goes white with no way back)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

MAX_W = 1400                                               # sharp on a phone, small enough to travel


def count(path: str) -> int:
    import Quartz
    doc = _doc(path)
    return int(Quartz.CGPDFDocumentGetNumberOfPages(doc)) if doc else 0


def _doc(path: str):
    import Quartz
    from Foundation import NSURL
    return Quartz.CGPDFDocumentCreateWithURL(NSURL.fileURLWithPath_(str(path)))


@lru_cache(maxsize=24)
def page_png(path: str, n: int, mtime: float = 0.0) -> bytes:
    """Page n (1-based) as a PNG, white behind it. b"" when there's no such page."""
    import Quartz
    from Foundation import NSMutableData
    doc = _doc(path)
    if not doc or not 1 <= n <= Quartz.CGPDFDocumentGetNumberOfPages(doc):
        return b""
    page = Quartz.CGPDFDocumentGetPage(doc, n)
    box = Quartz.CGPDFPageGetBoxRect(page, Quartz.kCGPDFCropBox)
    k = min(3.0, MAX_W / max(box.size.width, 1))
    w, h = int(box.size.width * k), int(box.size.height * k)
    cs = Quartz.CGColorSpaceCreateDeviceRGB()
    ctx = Quartz.CGBitmapContextCreate(None, w, h, 8, 0, cs, Quartz.kCGImageAlphaPremultipliedLast)
    Quartz.CGContextSetRGBFillColor(ctx, 1, 1, 1, 1)
    Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(0, 0, w, h))
    Quartz.CGContextScaleCTM(ctx, k, k)
    Quartz.CGContextTranslateCTM(ctx, -box.origin.x, -box.origin.y)
    Quartz.CGContextDrawPDFPage(ctx, page)
    img = Quartz.CGBitmapContextCreateImage(ctx)
    data = NSMutableData.data()
    dest = Quartz.CGImageDestinationCreateWithData(data, "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(dest, img, None)
    Quartz.CGImageDestinationFinalize(dest)
    return bytes(data)


def is_pdf(path: str | Path) -> bool:
    return str(path).lower().endswith(".pdf")
