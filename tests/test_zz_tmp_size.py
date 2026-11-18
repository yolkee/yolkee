from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "yolkee" / "static" / "index.html"


def test_a_call_has_its_own_screen():
    """Tapping the phone button opens a call screen (Yolkee, Listening/Thinking/Speaking, a red End), not voice notes."""
    page = PAGE.read_text()
    assert 'v.id="callView"' in page and 'id="cvEnd"' in page
    for word in ("Listening…", "Thinking…", "Speaking…"):
        assert word in page
    assert "#callView{position:fixed" in page
    assert '$("#mic").onclick=()=>toDev()?devSay():callStart()' in page   # the voice button calls (in a developer chat it dictates into the field)


def test_developer_mic_dictates_into_the_field_instead_of_sending():
    """Like Orca: the mic types what you say into the field; you check it, then Send."""
    page = PAGE.read_text()
    seg = page[page.index("async function devSay"):page.index('$("#mic").onclick')]
    assert "input.value=" in seg and "submit(" not in seg


def test_a_missed_call_row_on_home_calls_back_when_you_tap_it():
    """The red-dot call row used to do nothing unless you hit the tiny phone icon."""
    page = PAGE.read_text()
    assert '<a class="txt ny-open" href="${esc(telOf(m.handle||""))}" data-nycall=' in page
