"""Chrome's Yolkee icon takes your colour (yellow until you pick one), with no square behind it."""
import io

from PIL import Image

from yolkee import chrome
from yolkee.identity import Identity


def _hue(png: bytes) -> tuple:
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    assert im.getpixel((0, 0))[3] == 0                          # a corner is see-through: no tile behind the yolk
    r, g, b, _a = im.getpixel((im.width // 3, im.height // 2))
    return r, g, b


def test_the_extension_icon_follows_your_colour(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    out = chrome.make_folder(8787)
    r, g, b = _hue((out / "icon.png").read_bytes())
    assert r > 200 and g > 150 and b < g - 60                    # yellow by default
    Identity(tmp_path).set_fields(color="pink")
    chrome.make_folder(8787)
    r, g, b = _hue((out / "icon.png").read_bytes())
    assert r > 200 and b > g                                      # pink now
    assert chrome.GROUP_COLOR["pink"] == "pink" and chrome.GROUP_COLOR["rainbow"] == "yellow"
